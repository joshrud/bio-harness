"""eLabFTW (open source ELN, self-hosted or eLabFTW cloud). REST API v2, read with an API key.

Docs: https://doc.elabftw.net/api.html and the OpenAPI spec in the eLabFTW repo (apidoc/v2/openapi.yaml).
A read-only key is enough: User panel > API keys > "Read only".
"""

from __future__ import annotations

import json

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, pivot_fields, strip_html

PAGE = 100


def _metadata(v) -> dict:
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return {}
    return v if isinstance(v, dict) else {}


@register("elabftw")
class ElabFTWConnector(ElnConnector):
    label = "eLabFTW"
    secrets = ("api_key",)
    setup = {"url": "https://eln.example.org", "api_key": "env:ELABFTW_API_KEY"}
    note = ("Custom fields (eLabFTW 'extra fields') are columns named field_<name> in the main tables and rows "
            "in the *_fields tables. body_text is the entry text without HTML.")
    column_notes = {
        "experiments": {"status": "Experiment status set in eLabFTW", "category": "Experiment category",
                        "body_text": "Main text of the entry, HTML removed (first 4000 characters)"},
        "experiments_fields": {"field": "Custom (extra) field name", "value": "Value as entered",
                               "unit": "Unit, if the field has one"},
        "items_fields": {"field": "Custom (extra) field name", "value": "Value as entered"},
    }

    def fetch(self):
        key = self.secret("api_key")
        c = self.client(headers={"Authorization": key})
        kinds = self.opts.get("tables", ["experiments", "items"])
        tables, notes = {}, []
        for kind in kinds:
            rows, fields = [], []
            offset = 0
            while len(rows) < self.max_records:
                params = {"limit": PAGE, "offset": offset, "scope": self.opts.get("scope")}
                page = c.get_json(f"/api/v2/{kind}", params)
                if not page:
                    break
                for e in page:
                    meta = _metadata(e.get("metadata"))
                    for fname, f in (meta.get("extra_fields") or {}).items():
                        f = f if isinstance(f, dict) else {"value": f}
                        val = f.get("value")
                        fields.append({"id": e.get("id"), "field": fname,
                                       "value": "|".join(map(str, val)) if isinstance(val, list) else val,
                                       "unit": f.get("unit"), "type": f.get("type")})
                    tags = e.get("tags")
                    rows.append({
                        "id": e.get("id"), "elabid": e.get("elabid"), "title": e.get("title"),
                        "date": e.get("date"), "created_at": e.get("created_at"), "modified_at": e.get("modified_at"),
                        "category": e.get("category_title"), "status": e.get("status_title"),
                        "owner": e.get("fullname"), "team": e.get("team"),
                        "tags": tags.replace("|", ", ") if isinstance(tags, str) else tags,
                        "locked": e.get("locked"), "rating": e.get("rating"),
                        "body_text": strip_html(e.get("body")),
                        "url": f"{self.base_url}/{'experiments' if kind == 'experiments' else 'database'}.php?mode=view&id={e.get('id')}",
                    })
                offset += len(page)
                if len(page) < PAGE:
                    break
            if len(rows) >= self.max_records:
                notes.append(f"{kind}: stopped at max_records={self.max_records}")
            wide = pivot_fields(fields, "id")
            tables[kind] = frame([{**r, **wide.get(r["id"], {})} for r in rows[: self.max_records]])
            tables[f"{kind}_fields"] = frame(fields, ["id", "field", "value", "unit", "type"]).rename(
                columns={"id": "experiment_id" if kind == "experiments" else "item_id"})
        return tables, notes

    def mock_handler(self):
        exps = []
        for e in M.EXPERIMENTS:
            extra = {"Compound": {"type": "text", "value": e["compound"]},
                     "Cell line": {"type": "select", "value": e["cell_line"]}}
            if e["ic50_nM"] is not None:
                extra["IC50"] = {"type": "number", "value": str(e["ic50_nM"]), "unit": "nM"}
                extra["Max inhibition"] = {"type": "number", "value": str(e["max_inhibition_pct"]), "unit": "%"}
            exps.append({"id": e["id"], "elabid": f"20261002-{e['id']:x}", "title": e["title"], "date": e["date"],
                         "created_at": M.ts(e["date"]), "modified_at": M.ts(e["date"]),
                         "category_title": e["category"], "status_title": e["status"],
                         "fullname": f"{M.OWNER['first']} {M.OWNER['last']}", "team": 1,
                         "tags": "|".join(e["tags"]), "locked": 0, "rating": 0, "body": e["body"],
                         "metadata": json.dumps({"extra_fields": extra})})
        items = [{"id": s["id"], "elabid": f"item-{s['id']}", "title": s["name"], "date": s["created"],
                  "created_at": M.ts(s["created"]), "modified_at": M.ts(s["created"]),
                  "category_title": s["kind"], "status_title": "Available", "fullname": "Ada Okafor",
                  "team": 1, "tags": None, "locked": 0, "rating": 0, "body": None,
                  "metadata": {"extra_fields": {"Location": {"type": "text", "value": s["location"]},
                                                "Volume": {"type": "number", "value": s["volume_uL"], "unit": "uL"}}}}
                 for s in M.SAMPLES]
        data = {"/api/v2/experiments": exps, "/api/v2/items": items}

        def handler(method, path, q, headers, body):
            if headers.get("authorization") in (None, ""):
                return 401, {"code": 401, "description": "No API key"}
            if method != "GET" or path not in data:
                return 404, {"description": "Not found"}
            off, lim = int(q.get("offset", 0)), int(q.get("limit", 15))
            return 200, data[path][off: off + lim]

        return handler

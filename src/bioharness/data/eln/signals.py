"""Revvity Signals Notebook. REST API at ``/api/rest/v1.0``, ``x-api-key`` header.

Your Signals admin creates the key (System Configuration > System Settings > API Key); the key reads with
that user's permissions. The full endpoint list is in your tenant's Swagger UI at
``https://<your tenant host>/docs/extapi/swagger/index.html``. Revvity also offers a hosted "Signals AI"
MCP connector; this source is the self-hosted, read-only alternative.
"""

from __future__ import annotations

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, slug, strip_html

PAGE = 100


def _field_value(f):
    if isinstance(f, dict):
        for k in ("value", "display", "values"):
            if k in f:
                v = f[k]
                return ", ".join(map(str, v)) if isinstance(v, list) else v
    return f


@register("signals")
class SignalsNotebookConnector(ElnConnector):
    label = "Revvity Signals Notebook"
    secrets = ("api_key",)
    setup = {"url": "https://yourcompany.signalsnotebook.com", "api_key": "env:SIGNALS_API_KEY",
             "types": ["experiment", "sample", "request"]}
    note = ("One table per entity type in `types` (experiment, sample, request, task, ...), named entities_<type>. "
            "Template fields are columns field_<name>.")

    def fetch(self):
        c = self.client(headers={"x-api-key": self.secret("api_key")})
        tables, notes = {}, []
        for typ in self.opts.get("types", ["experiment", "sample"]):
            rows, offset = [], 0
            users = {}
            while len(rows) < self.max_records:
                r = c.get_json("/api/rest/v1.0/entities",
                               {"includeTypes": typ, "page[offset]": offset, "page[limit]": PAGE})
                data = r.get("data") or []
                for inc in r.get("included") or []:
                    if inc.get("type") == "user":
                        a = inc.get("attributes") or {}
                        users[inc["id"]] = " ".join(x for x in (a.get("firstName"), a.get("lastName")) if x) or a.get("userName")
                for d in data:
                    a = d.get("attributes") or {}
                    rel = (d.get("relationships") or {})
                    owner = ((rel.get("owner") or {}).get("data") or {}).get("id")
                    row = {"eid": a.get("eid") or d.get("id"), "name": a.get("name"), "type": a.get("type", typ),
                           "description": strip_html(a.get("description")), "state": a.get("state"),
                           "created_at": a.get("createdAt"), "edited_at": a.get("editedAt"),
                           "digest": a.get("digest"), "owner_id": owner, "owner": users.get(owner),
                           "tags": a.get("tags")}
                    for fname, f in (a.get("fields") or {}).items():
                        row[f"field_{slug(fname)}"] = _field_value(f)
                    rows.append(row)
                offset += len(data)
                if len(data) < PAGE or not (r.get("links") or {}).get("next"):
                    break
            if len(rows) >= self.max_records:
                notes.append(f"{typ}: stopped at max_records={self.max_records}")
            tables[f"entities_{slug(typ)}"] = frame(rows[: self.max_records])
        return tables, notes

    def mock_handler(self):
        users = [{"type": "user", "id": "100", "attributes": {"firstName": M.OWNER["first"], "lastName": M.OWNER["last"]}}]
        ents = {"experiment": [], "sample": []}
        for e in M.EXPERIMENTS:
            fields = {"Compound": {"value": e["compound"]}, "Cell line": {"value": e["cell_line"]}}
            if e["ic50_nM"] is not None:
                fields["IC50 (nM)"] = {"value": e["ic50_nM"]}
            ents["experiment"].append({
                "type": "entity", "id": f"experiment:{e['id']:08x}-0000-4000-8000-000000000000",
                "attributes": {"eid": f"experiment:{e['id']:08x}-0000-4000-8000-000000000000", "name": e["title"],
                               "type": "experiment", "description": e["body"], "createdAt": M.ts(e["date"]),
                               "editedAt": M.ts(e["date"]), "state": "open" if e["status"] == "Running" else "closed",
                               "digest": str(e["id"] * 7919), "fields": fields, "tags": e["tags"]},
                "relationships": {"owner": {"data": {"type": "user", "id": "100"}}}})
        for s in M.SAMPLES:
            ents["sample"].append({
                "type": "entity", "id": f"sample:{s['id']}",
                "attributes": {"eid": f"sample:{s['id']}", "name": s["name"], "type": "sample",
                               "createdAt": M.ts(s["created"]), "editedAt": M.ts(s["created"]),
                               "fields": {"Kind": {"value": s["kind"]}, "Amount (uL)": {"value": s["volume_uL"]},
                                          "Location": {"value": s["location"]}}},
                "relationships": {"owner": {"data": {"type": "user", "id": "100"}}}})

        def handler(method, path, q, headers, body):
            if not headers.get("x-api-key"):
                return 401, {"errors": [{"status": "401", "title": "Unauthorized",
                                         "detail": "No x-api-key is found in request header"}]}
            if method != "GET" or path != "/api/rest/v1.0/entities":
                return 404, {"errors": [{"status": "404", "title": "Not Found"}]}
            data = ents.get(q.get("includeTypes"), [])
            off, lim = int(q.get("page[offset]", 0)), int(q.get("page[limit]", 20))
            chunk = data[off: off + lim]
            nxt = f"{path}?page[offset]={off + lim}" if off + lim < len(data) else None
            return 200, {"links": {"self": path, "next": nxt}, "data": chunk, "included": users}

        return handler

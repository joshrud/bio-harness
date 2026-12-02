"""RSpace (open source ELN + inventory, Research Space). REST API v1, ``apiKey`` header.

Docs: https://documentation.researchspace.com/article/v0dxtfvj7u-rspace-api-introduction, the official
Python client (github.com/rspace-os/rspace-client-python) and ``<your server>/public/apiDocs``.
Key: My RSpace > My Profile > Manage API key.
"""

from __future__ import annotations

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, pivot_fields, slug, strip_html
from .http import ElnApiError

PAGE = 100


@register("rspace")
class RSpaceConnector(ElnConnector):
    label = "RSpace"
    secrets = ("api_key",)
    setup = {"url": "https://rspace.example.org", "api_key": "env:RSPACE_API_KEY"}
    note = ("Structured-form fields are columns field_<name> on documents (one row per document) and rows in "
            "document_fields. Inventory samples include their custom fields the same way.")
    column_notes = {
        "documents": {"form": "Form (template) the document was created from"},
        "document_fields": {"field": "Field name on the document's form", "content": "Field text, HTML removed"},
        "samples": {"quantity": "Amount in stock", "quantity_unit": "Unit id of the quantity (RSpace unit code)"},
    }

    def fetch(self):
        c = self.client(headers={"apiKey": self.secret("api_key")})
        want = self.opts.get("tables", ["documents", "samples"])
        tables, notes = {}, []
        if "documents" in want:
            docs = self._pages(c, "/api/v1/documents", "documents")
            if len(docs) >= self.max_records:
                notes.append(f"documents: stopped at max_records={self.max_records}")
            fields = []
            read_fields = self.opts.get("fields", True)
            for d in docs if read_fields else []:
                full = c.get_json(f"/api/v1/documents/{d['id']}")
                for f in full.get("fields") or []:
                    fields.append({"document_id": d["id"], "field": f.get("name"), "type": f.get("type"),
                                   "content": strip_html(f.get("content")), "last_modified": f.get("lastModified")})
            wide = pivot_fields([{"document_id": f["document_id"], "field": f["field"], "value": f["content"]}
                                 for f in fields], "document_id")
            rows = [{"id": d.get("id"), "global_id": d.get("globalId"), "name": d.get("name"),
                     "created": d.get("created"), "last_modified": d.get("lastModified"),
                     "form": (d.get("form") or {}).get("name"), "owner": (d.get("owner") or {}).get("username"),
                     "tags": d.get("tags"), "signed": d.get("signed"), **wide.get(d.get("id"), {})} for d in docs]
            tables["documents"] = frame(rows)
            tables["document_fields"] = frame(fields, ["document_id", "field", "type", "content", "last_modified"])
        if "samples" in want:
            try:
                samples = self._pages(c, "/api/inventory/v1/samples", "samples")
            except ElnApiError as e:
                notes.append(f"samples: inventory not available ({str(e)[:120]})")
                samples = []
            rows = []
            for s in samples:
                q = s.get("quantity") or {}
                extra = {f"field_{slug(f.get('name'))}": f.get("content")
                         for f in (s.get("extraFields") or []) + (s.get("fields") or [])}
                rows.append({"id": s.get("id"), "global_id": s.get("globalId"), "name": s.get("name"),
                             "created": s.get("created"), "last_modified": s.get("lastModified"),
                             "owner": (s.get("owner") or {}).get("username"), "tags": s.get("tags"),
                             "quantity": q.get("numericValue"), "quantity_unit": q.get("unitId"),
                             "description": s.get("description"), **extra})
            if samples or "documents" not in want:
                tables["samples"] = frame(rows)
        return tables, notes

    def _pages(self, c, path: str, key: str) -> list[dict]:
        out, page = [], 0
        while len(out) < self.max_records:
            r = c.get_json(path, {"pageNumber": page, "pageSize": PAGE, "orderBy": "lastModified desc"})
            batch = r.get(key) or []
            out += batch
            total = r.get("totalHits")
            page += 1
            if not batch or len(batch) < PAGE or (total is not None and len(out) >= total):
                break
        return out[: self.max_records]

    def mock_handler(self):
        docs = {e["id"]: {"id": e["id"], "globalId": f"SD{e['id']}", "name": e["title"],
                          "created": M.ts(e["date"]), "lastModified": M.ts(e["date"]),
                          "form": {"name": "Dose response" if e["ic50_nM"] is not None else "Basic Document"},
                          "owner": {"username": M.OWNER["username"]}, "tags": ",".join(e["tags"]),
                          "signed": False} for e in M.EXPERIMENTS}

        def fields(e):
            if e["ic50_nM"] is None:
                return [{"name": "Data", "type": "text", "content": e["body"], "lastModified": M.ts(e["date"])}]
            return [{"name": n, "type": t, "content": v, "lastModified": M.ts(e["date"])} for n, t, v in [
                ("Compound", "string", e["compound"]), ("Cell line", "choice", e["cell_line"]),
                ("IC50 (nM)", "number", str(e["ic50_nM"])), ("Max inhibition (%)", "number", str(e["max_inhibition_pct"])),
                ("Notes", "text", e["body"])]]

        samples = [{"id": s["id"], "globalId": f"SA{s['id']}", "name": s["name"], "created": M.ts(s["created"]),
                    "lastModified": M.ts(s["created"]), "owner": {"username": M.OWNER["username"]},
                    "tags": None, "description": s["kind"],
                    "quantity": {"numericValue": s["volume_uL"], "unitId": 7},
                    "extraFields": [{"name": "Location", "content": s["location"]}],
                    "fields": [{"name": "Concentration (mM)", "content": s["concentration_mM"]}]} for s in M.SAMPLES]

        def handler(method, path, q, headers, body):
            if not headers.get("apikey"):
                return 401, {"message": "No API key"}
            page, size = int(q.get("pageNumber", 0)), int(q.get("pageSize", 20))
            if path == "/api/v1/documents":
                ds = list(docs.values())
                return 200, {"totalHits": len(ds), "pageNumber": page,
                             "documents": ds[page * size:(page + 1) * size], "_links": []}
            if path.startswith("/api/v1/documents/"):
                i = int(path.rsplit("/", 1)[1])
                e = next(x for x in M.EXPERIMENTS if x["id"] == i)
                return 200, {**docs[i], "fields": fields(e)}
            if path == "/api/inventory/v1/samples":
                return 200, {"totalHits": len(samples), "pageNumber": page,
                             "samples": samples[page * size:(page + 1) * size], "_links": []}
            return 404, {"message": "Not found"}

        return handler

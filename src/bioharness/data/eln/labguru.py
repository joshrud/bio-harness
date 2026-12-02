"""Labguru (Cenevo/BioData). REST API v1 with a ``token`` query parameter.

Get a token with your login (POST /api/v1/sessions) or, for SSO accounts, create a personal token in
Labguru. Docs: https://help.labguru.com/en/articles/6149483-api-introduction-and-overview and
https://dev.labguru.com/api-docs/v1/swagger.yaml
"""

from __future__ import annotations

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, slug, strip_html
from .http import ElnApiError

PAGE = 200  # Labguru's default page size


def _flat(rec: dict) -> dict:
    out = {}
    for k, v in rec.items():
        if k in ("description", "notes") and isinstance(v, str):
            out[k] = strip_html(v)
        elif isinstance(v, dict) and k in ("owner", "project", "milestone", "storage", "source"):
            out[k] = v.get("name") or v.get("title") or v.get("id")
            if v.get("id") is not None:
                out[f"{k}_id"] = v.get("id")
        else:
            out[k] = v
    return out


@register("labguru")
class LabguruConnector(ElnConnector):
    label = "Labguru"
    secrets = ("token",)
    default_url = "https://my.labguru.com"
    setup = {"url": "https://my.labguru.com", "token": "env:LABGURU_TOKEN",
             "collections": ["antibodies", "plasmids", "cell_lines"]}
    note = ("Projects and experiments come from the notebook; each name in `collections` (antibodies, plasmids, "
            "cell_lines, or a custom biocollection) becomes a table of inventory items.")

    def fetch(self):
        c = self.client(params={"token": self.secret("token")})
        tables, notes = {}, []
        for name in ["projects", "experiments"]:
            rows = self._pages(c, f"/api/v1/{name}.json")
            tables[name] = frame([_flat(r) for r in rows])
        for coll in self.opts.get("collections", ["antibodies", "plasmids", "cell_lines"]):
            path = f"/api/v1/{coll}.json"
            try:
                rows = self._pages(c, path)
            except ElnApiError:
                try:  # custom collections live under biocollections/
                    rows = self._pages(c, f"/api/v1/biocollections/{coll}.json")
                except ElnApiError as e:
                    notes.append(f"collection {coll}: not available ({str(e)[:100]})")
                    continue
            tables[slug(coll)] = frame([_flat(r) for r in rows])
        return tables, notes

    def _pages(self, c, path):
        out, page = [], 1
        while len(out) < self.max_records:
            r = c.get_json(path, {"page": page, "page_size": PAGE})
            batch = r if isinstance(r, list) else (r.get("data") or r.get("items") or [])
            out += batch
            page += 1
            if len(batch) < PAGE:
                break
        return out[: self.max_records]

    def mock_handler(self):
        owner = {"id": M.OWNER["id"], "name": f"{M.OWNER['first']} {M.OWNER['last']}"}
        projects = [{"id": 1, "title": "Kinase inhibitor screen", "description": "<p>Q4 screen</p>",
                     "owner": owner, "created_at": M.ts("2026-09-01"), "updated_at": M.ts("2026-10-16")}]
        exps = [{"id": e["id"], "title": e["title"], "project_id": 1, "start_date": e["date"], "end_date": None,
                 "description": e["body"], "owner": owner, "created_at": M.ts(e["date"]),
                 "updated_at": M.ts(e["date"])} for e in M.EXPERIMENTS]
        cells = [{"id": s["id"], "name": s["name"], "auto_name": f"CL{s['id']}", "description": s["location"],
                  "owner": owner, "created_at": M.ts(s["created"])} for s in M.SAMPLES if s["kind"] == "Cell line"]
        compounds = [{"id": s["id"], "name": s["name"], "auto_name": f"CMP{s['id']}",
                      "concentration_mM": s["concentration_mM"], "owner": owner, "created_at": M.ts(s["created"])}
                     for s in M.SAMPLES if s["kind"] == "Compound"]
        routes = {"/api/v1/projects.json": projects, "/api/v1/experiments.json": exps,
                  "/api/v1/cell_lines.json": cells, "/api/v1/biocollections/compounds.json": compounds}

        def handler(method, path, q, headers, body):
            if not q.get("token"):
                return 401, {"error": "token missing"}
            if path not in routes:
                return 404, {"error": "not found"}
            p, size = int(q.get("page", 1)), int(q.get("page_size", PAGE))
            return 200, routes[path][(p - 1) * size: p * size]

        return handler

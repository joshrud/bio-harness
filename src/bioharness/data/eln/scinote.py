"""SciNote ELN (cloud or self-hosted). JSON:API at ``/api/v1``.

Auth: an API key in the ``Api-Key`` header (Settings > Account > API key, when your server enables it),
or an OAuth access token sent as ``Authorization: Bearer``. Docs: https://scinote-eln.github.io/scinote-api-docs
"""

from __future__ import annotations

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, slug, strip_html

PAGE = 100


def cell_value(v):
    """SciNote inventory cells hold a typed object (text, number, list item, date, stock ...)."""
    if not isinstance(v, dict):
        return v
    for k in ("text", "data", "number", "value", "date", "datetime", "time", "start_time"):
        if v.get(k) not in (None, ""):
            return v[k]
    for k, x in v.items():
        if k.endswith("_name") and x not in (None, ""):
            return x
    if "inventory_checklist_items" in v:
        return ", ".join(str(i.get("checklist_item_name") or i) for i in v["inventory_checklist_items"])
    return v or None


@register("scinote")
class SciNoteConnector(ElnConnector):
    label = "SciNote"
    secrets = ("api_key", "token")
    setup = {"url": "https://your-team.scinote.net", "api_key": "env:SCINOTE_API_KEY"}
    note = ("Hierarchy: team > project > experiment > task. Inventory items carry one column per inventory "
            "column (field_<name>); inventory_items is all inventories stacked with an `inventory` column.")

    def fetch(self):
        if self.opts.get("token"):
            headers = {"Authorization": f"Bearer {self.secret('token')}"}
        else:
            headers = {"Api-Key": self.secret("api_key")}
        c = self.client(headers=headers)
        want_team = self.opts.get("team")
        teams = [t for t in self._all(c, "/api/v1/teams")
                 if want_team is None or str(want_team) in (t["id"], t["attributes"].get("name"))]
        projects, experiments, tasks, items, notes = [], [], [], [], []
        for t in teams:
            tid, tname = t["id"], t["attributes"].get("name")
            for p in self._all(c, f"/api/v1/teams/{tid}/projects"):
                a = p["attributes"]
                projects.append({"id": p["id"], "team": tname, "name": a.get("name"), "status": a.get("status"),
                                 "archived": a.get("archived"), "start_date": a.get("start_date"),
                                 "due_date": a.get("due_date"), "created_at": a.get("created_at"),
                                 "updated_at": a.get("updated_at")})
                for e in self._all(c, f"/api/v1/teams/{tid}/projects/{p['id']}/experiments"):
                    ea = e["attributes"]
                    experiments.append({"id": e["id"], "project_id": p["id"], "project": a.get("name"),
                                        "name": ea.get("name"), "status": ea.get("status"),
                                        "description": strip_html(ea.get("description")),
                                        "archived": ea.get("archived"), "started_at": ea.get("started_at"),
                                        "done_at": ea.get("done_at"), "created_at": ea.get("created_at"),
                                        "updated_at": ea.get("updated_at")})
                    if self.opts.get("tasks", True):
                        for k in self._all(c, f"/api/v1/teams/{tid}/projects/{p['id']}/experiments/{e['id']}/tasks"):
                            ka = k["attributes"]
                            tasks.append({"id": k["id"], "experiment_id": e["id"], "experiment": ea.get("name"),
                                          "project": a.get("name"), "name": ka.get("name"),
                                          "status": ka.get("status_name"), "state": ka.get("state"),
                                          "started_on": ka.get("started_on"), "due_date": ka.get("due_date"),
                                          "archived": ka.get("archived"),
                                          "description": strip_html(ka.get("description")),
                                          "created_at": ka.get("created_at"), "updated_at": ka.get("updated_at")})
            if self.opts.get("inventories", True):
                for inv in self._all(c, f"/api/v1/teams/{tid}/inventories"):
                    cols = {col["id"]: col["attributes"].get("name")
                            for col in self._all(c, f"/api/v1/teams/{tid}/inventories/{inv['id']}/inventory_columns")}
                    got = self._all(c, f"/api/v1/teams/{tid}/inventories/{inv['id']}/items",
                                    {"include": "inventory_cells"}, with_included=True)
                    for it, included in got:
                        cells = {x["id"]: x["attributes"] for x in included if x.get("type") == "inventory_cells"}
                        rel = ((it.get("relationships") or {}).get("inventory_cells") or {}).get("data") or []
                        row = {"id": it["id"], "inventory": inv["attributes"].get("name"),
                               "name": it["attributes"].get("name"), "archived": it["attributes"].get("archived"),
                               "created_at": it["attributes"].get("created_at"),
                               "updated_at": it["attributes"].get("updated_at")}
                        for ref in rel:
                            cell = cells.get(ref["id"])
                            if cell:
                                col = cols.get(str(cell.get("column_id")), cell.get("column_id"))
                                row[f"field_{slug(col)}"] = cell_value(cell.get("value"))
                        items.append(row)
        for name, rows in [("projects", projects), ("experiments", experiments), ("tasks", tasks)]:
            if len(rows) >= self.max_records:
                notes.append(f"{name}: stopped at max_records={self.max_records}")
        tables = {"projects": frame(projects[: self.max_records]),
                  "experiments": frame(experiments[: self.max_records])}
        if tasks:
            tables["tasks"] = frame(tasks[: self.max_records])
        if items:
            tables["inventory_items"] = frame(items[: self.max_records])
        return tables, notes

    def _all(self, c, path, params=None, with_included=False):
        out = []
        url, q = path, {"page[size]": PAGE, "page[number]": 1, **(params or {})}
        while url and len(out) < self.max_records:
            r = c.get_json(url, q)
            data = r.get("data") or []
            out += [(d, r.get("included") or []) for d in data] if with_included else data
            url = (r.get("links") or {}).get("next")
            q = None  # the next link carries its own query string
            if not data:
                break
        return out

    def mock_handler(self):
        base = "/api/v1/teams/1"
        projects = [{"id": "11", "type": "projects", "attributes": {
            "name": "Kinase inhibitor screen", "status": "in_progress", "archived": False, "start_date": "2026-09-01",
            "due_date": None, "created_at": M.ts("2026-09-01"), "updated_at": M.ts("2026-10-16")}}]
        exps = [{"id": "21", "type": "experiments", "attributes": {
            "name": "Cell viability dose response", "status": "in_progress", "description": "<p>CTG, 72 h</p>",
            "archived": False, "started_at": M.ts("2026-10-02"), "done_at": None,
            "created_at": M.ts("2026-10-01"), "updated_at": M.ts("2026-10-09")}}]
        tasks = [{"id": str(300 + i), "type": "tasks", "attributes": {
            "name": e["title"], "status_name": "Completed" if e["status"] == "Success" else "In progress",
            "state": "completed" if e["status"] == "Success" else "uncompleted", "started_on": M.ts(e["date"]),
            "due_date": None, "archived": False, "description": e["body"],
            "created_at": M.ts(e["date"]), "updated_at": M.ts(e["date"])}} for i, e in enumerate(M.EXPERIMENTS)]
        columns = [{"id": "41", "type": "inventory_columns", "attributes": {"name": "Kind", "data_type": "RepositoryListValue"}},
                   {"id": "42", "type": "inventory_columns", "attributes": {"name": "Volume (uL)", "data_type": "RepositoryNumberValue"}},
                   {"id": "43", "type": "inventory_columns", "attributes": {"name": "Location", "data_type": "RepositoryTextValue"}}]
        items, included = [], []
        for s in M.SAMPLES:
            ids = [f"c{s['id']}a", f"c{s['id']}b", f"c{s['id']}c"]
            items.append({"id": str(s["id"]), "type": "inventory_items",
                          "attributes": {"name": s["name"], "archived": False, "created_at": M.ts(s["created"]),
                                         "updated_at": M.ts(s["created"])},
                          "relationships": {"inventory_cells": {"data": [{"id": i, "type": "inventory_cells"} for i in ids]}}})
            included += [
                {"id": ids[0], "type": "inventory_cells", "attributes": {"value_type": "list", "column_id": 41,
                 "value": {"inventory_list_item_id": 1, "inventory_list_item_name": s["kind"]}}},
                {"id": ids[1], "type": "inventory_cells", "attributes": {"value_type": "number", "column_id": 42,
                 "value": {"data": str(s["volume_uL"])}}},
                {"id": ids[2], "type": "inventory_cells", "attributes": {"value_type": "text", "column_id": 43,
                 "value": {"text": s["location"]}}}]
        routes = {
            "/api/v1/teams": [{"id": "1", "type": "teams", "attributes": {"name": "Oncology lab"}}],
            f"{base}/projects": projects,
            f"{base}/projects/11/experiments": exps,
            f"{base}/projects/11/experiments/21/tasks": tasks,
            f"{base}/inventories": [{"id": "31", "type": "inventories", "attributes": {"name": "Stocks"}}],
            f"{base}/inventories/31/inventory_columns": columns,
            f"{base}/inventories/31/items": items,
        }

        def handler(method, path, q, headers, body):
            if not (headers.get("api-key") or headers.get("authorization", "").startswith("Bearer ")):
                return 401, {"errors": [{"title": "Unauthorized"}]}
            if path not in routes:
                return 404, {"errors": [{"title": "Not found"}]}
            data = routes[path]
            n, size = int(q.get("page[number]", 1)), int(q.get("page[size]", 10))
            chunk = data[(n - 1) * size: n * size]
            nxt = None
            if n * size < len(data):
                nxt = f"https://mock-scinote.invalid{path}?page%5Bnumber%5D={n + 1}&page%5Bsize%5D={size}"
                if "include" in q:
                    nxt += "&include=" + q["include"]
            out = {"data": chunk, "links": {"self": path, "next": nxt}}
            if q.get("include") == "inventory_cells":
                want = {r["id"] for d in chunk for r in d["relationships"]["inventory_cells"]["data"]}
                out["included"] = [x for x in included if x["id"] in want]
            return 200, out

        return handler

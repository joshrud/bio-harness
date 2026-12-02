"""openBIS (ETH Zurich's open source ELN-LIMS). JSON-RPC V3 API.

Log in with a personal access token (``token``, preferred) or ``user`` + ``password``. Only the search
methods are called; the client refuses any other POST. The wire format follows pyBIS
(https://pypi.org/project/PyBIS/) and the V3 API docs at https://openbis.readthedocs.io/.
"""

from __future__ import annotations

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, slug, strip_html

ENDPOINT = "/openbis/openbis/rmi-application-server-v3.json"
PAGE = 500
READ_METHODS = ("login", "searchSamples", "searchExperiments", "searchProjects")

FO = {
    "type": lambda kind: {"@type": f"as.dto.{kind}.fetchoptions.{kind.capitalize()}TypeFetchOptions"},
    "properties": {"@type": "as.dto.property.fetchoptions.PropertyFetchOptions"},
    "space": {"@type": "as.dto.space.fetchoptions.SpaceFetchOptions"},
    "project": {"@type": "as.dto.project.fetchoptions.ProjectFetchOptions"},
    "experiment": {"@type": "as.dto.experiment.fetchoptions.ExperimentFetchOptions"},
    "registrator": {"@type": "as.dto.person.fetchoptions.PersonFetchOptions"},
}


def dereference(obj, seen=None):
    """openBIS (Jackson) sends each object once with an ``@id``; later mentions are just that number."""
    if seen is None:
        seen = {}
        _collect(obj, seen)
    if isinstance(obj, dict):
        return {k: (seen.get(v, v) if k in _REFS and isinstance(v, int) else dereference(v, seen))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [dereference(x, seen) for x in obj]
    return obj


_REFS = {"type", "space", "project", "experiment", "registrator", "modifier", "sample"}


def _collect(obj, seen):
    if isinstance(obj, dict):
        if "@id" in obj:
            seen[obj["@id"]] = obj
        for v in obj.values():
            _collect(v, seen)
    elif isinstance(obj, list):
        for x in obj:
            _collect(x, seen)


def _code(v):
    return v.get("code") if isinstance(v, dict) else None


def _ident(v):
    if not isinstance(v, dict):
        return None
    i = v.get("identifier")
    return i.get("identifier") if isinstance(i, dict) else i


def _when(ms):
    import datetime as dt

    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat() if isinstance(ms, (int, float)) else ms


@register("openbis")
class OpenBISConnector(ElnConnector):
    label = "openBIS"
    secrets = ("token", "user", "password")
    setup = {"url": "https://openbis.example.org", "token": "env:OPENBIS_TOKEN",
             "sample_types": ["EXPERIMENTAL_STEP"]}
    note = ("experiments (openBIS collections/experiments) and samples (objects); properties are columns "
            "field_<property code>. `sample_types` limits which object types are read.")

    def _token(self, c) -> str:
        tok = self.secret("token", required=False)
        if tok:
            return tok
        user, pw = self.secret("user", required=False), self.secret("password", required=False)
        if not (user and pw):
            raise ValueError(f"source '{self.source.name}': openbis needs `token`, or `user` and `password`")
        r = self._rpc(c, "login", [user, pw])
        if not r:
            raise ValueError("openBIS login failed: check user and password")
        return r

    def _rpc(self, c, method, params):
        out = c.post_query(ENDPOINT, {"method": method, "params": params, "id": "1", "jsonrpc": "2.0"},
                           method_name=method)
        if out.get("error"):
            raise ValueError(f"openBIS {method}: {out['error'].get('message')}")
        return out.get("result")

    def _search(self, c, token, kind, extra_fo):
        fo = {"@type": f"as.dto.{kind}.fetchoptions.{kind.capitalize()}FetchOptions", "type": FO["type"](kind),
              "properties": FO["properties"], "registrator": FO["registrator"], **extra_fo}
        crit = {"@type": f"as.dto.{kind}.search.{kind.capitalize()}SearchCriteria", "operator": "AND", "criteria": []}
        out, start = [], 0
        while len(out) < self.max_records:
            res = dereference(self._rpc(c, f"search{kind.capitalize()}s", [token, crit, {**fo, "from": start, "count": PAGE}]))
            objs = res.get("objects") or []
            out += objs
            start += len(objs)
            if not objs or start >= int(res.get("totalCount", 0)):
                break
        return out[: self.max_records]

    def _row(self, o) -> dict:
        row = {"perm_id": (o.get("permId") or {}).get("permId"), "identifier": _ident(o), "code": o.get("code"),
               "type": _code(o.get("type")), "registrator": (o.get("registrator") or {}).get("userId")
               if isinstance(o.get("registrator"), dict) else None,
               "registered_at": _when(o.get("registrationDate")), "modified_at": _when(o.get("modificationDate"))}
        for k, v in (o.get("properties") or {}).items():
            row[f"field_{slug(k)}"] = strip_html(v) if isinstance(v, str) and "<" in v else v
        return row

    def fetch(self):
        c = self.client(allow_post=READ_METHODS)
        token = self._token(c)
        exps = self._search(c, token, "experiment", {"project": FO["project"]})
        samples = self._search(c, token, "sample", {"space": FO["space"], "experiment": FO["experiment"]})
        types = self.opts.get("sample_types")
        if types:
            samples = [s for s in samples if _code(s.get("type")) in types]
        e_rows = [{**self._row(e), "project": _ident(e.get("project"))} for e in exps]
        s_rows = [{**self._row(s), "space": _code(s.get("space")), "experiment": _ident(s.get("experiment"))}
                  for s in samples]
        notes = [f"{n}: stopped at max_records={self.max_records}" for n, r in (("experiments", exps), ("samples", samples))
                 if len(r) >= self.max_records]
        return {"experiments": frame(e_rows), "samples": frame(s_rows)}, notes

    def mock_handler(self):
        pid = 1

        def nid():
            nonlocal pid
            pid += 1
            return pid

        def handler(method, path, q, headers, body):
            if method != "POST" or path != ENDPOINT:
                return 404, "not found"
            m, params = body["method"], body["params"]
            if m == "login":
                return 200, {"id": body["id"], "jsonrpc": "2.0", "result": "admin-260101-TOKEN"}
            if not params or not params[0]:
                return 200, {"error": {"message": "Session token is null"}}
            fo = params[2]
            if m == "searchExperiments":
                proj = {"@id": nid(), "code": "SCREEN", "identifier": {"identifier": "/LAB/SCREEN"}}
                etype = {"@id": nid(), "code": "DEFAULT_EXPERIMENT"}
                objs = []
                for e in M.EXPERIMENTS[:2]:
                    objs.append({"@id": nid(), "permId": {"permId": f"20261002-{e['id']}"}, "code": f"EXP{e['id']}",
                                 "identifier": {"identifier": f"/LAB/SCREEN/EXP{e['id']}"},
                                 "type": etype if not objs else etype["@id"], "project": proj if not objs else proj["@id"],
                                 "registrationDate": 1790000000000, "modificationDate": 1790000000000,
                                 "registrator": {"@id": nid(), "userId": M.OWNER["username"]},
                                 "properties": {"$NAME": e["title"]}})
                return 200, {"result": {"objects": objs, "totalCount": len(objs)}}
            if m == "searchSamples":
                stype = {"@id": nid(), "code": "EXPERIMENTAL_STEP"}
                space = {"@id": nid(), "code": "LAB"}
                all_objs = []
                for e in M.EXPERIMENTS:
                    props = {"$NAME": e["title"], "COMPOUND": e["compound"], "CELL_LINE": e["cell_line"],
                             "EXPERIMENTAL_STEP.EXPERIMENTAL_DESCRIPTION": e["body"]}
                    if e["ic50_nM"] is not None:
                        props["IC50_NM"] = str(e["ic50_nM"])
                    all_objs.append({"permId": {"permId": f"S{e['id']}"}, "code": f"STEP{e['id']}",
                                     "identifier": {"identifier": f"/LAB/SCREEN/STEP{e['id']}"},
                                     "registrationDate": 1790000000000, "properties": props,
                                     "experiment": {"identifier": {"identifier": "/LAB/SCREEN/EXP101"}}})
                all_objs.append({"permId": {"permId": "S900"}, "code": "STOCK1", "identifier": {"identifier": "/LAB/STOCK1"},
                                 "registrationDate": 1790000000000, "properties": {"$NAME": "Compound stock"},
                                 "type": {"@id": 9999, "code": "CHEMICAL"}})
                start, count = fo.get("from", 0), fo.get("count", 100)
                chunk = all_objs[start:start + count]
                first = True
                for o in chunk:
                    o["@id"] = nid()
                    if "type" not in o:
                        o["type"] = stype if first else stype["@id"]
                        first = False
                    o["space"] = space if o is chunk[0] else space["@id"]
                return 200, {"result": {"objects": chunk, "totalCount": len(all_objs)}}
            return 200, {"error": {"message": f"unknown method {m}"}}

        return handler

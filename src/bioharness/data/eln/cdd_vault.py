"""CDD Vault (Collaborative Drug Discovery): assay protocols and their readout data.

REST API v1, ``X-CDD-Token`` header, one vault per source. A vault admin must enable API access and you
create the token under your user settings. Docs: https://docs.collaborativedrug.com/
"""

from __future__ import annotations

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, strip_html

PAGE = 1000  # the most CDD returns synchronously


def _readout(v):
    """Readout values are plain numbers/strings, or objects with value/modifier/outlier."""
    if isinstance(v, dict):
        return v.get("value"), v.get("modifier"), v.get("outlier"), v.get("note")
    return v, None, None, None


@register("cdd_vault")
class CDDVaultConnector(ElnConnector):
    label = "CDD Vault"
    secrets = ("api_key",)
    default_url = "https://app.collaborativedrug.com"
    setup = {"url": "https://app.collaborativedrug.com", "api_key": "env:CDD_VAULT_TOKEN", "vault_id": 1234}
    note = ("protocol_data is long format: one row per readout value, with the readout name and unit, so "
            "`WHERE readout = 'IC50'` picks one measurement. `value` is numeric; text readouts are in value_text. protocol_rows is the same data wide: one row per "
            "readout row, one column per readout (named after the readout).")
    column_notes = {
        "protocol_data": {"modifier": "Qualifier such as < or > on the value", "outlier": "Flagged as outlier in CDD",
                          "molecule_id": "CDD molecule id", "batch_id": "CDD batch id", "run_id": "CDD run id"},
    }

    def fetch(self):
        vault = self.opts.get("vault_id")
        if not vault:
            raise ValueError(f"source '{self.source.name}': cdd_vault needs `options.vault_id`")
        c = self.client(headers={"X-CDD-Token": self.secret("api_key")})
        root = f"/api/v1/vaults/{vault}"
        protocols = self._pages(c, f"{root}/protocols", {"no_runs": True})
        wanted = self.opts.get("protocols")
        if wanted:
            wanted = {str(w) for w in wanted}
            protocols = [p for p in protocols if str(p.get("id")) in wanted or p.get("name") in wanted]
        max_p = int(self.opts.get("max_protocols", 25))
        notes = []
        if len(protocols) > max_p:
            notes.append(f"{len(protocols)} protocols; read the first {max_p} (set `protocols:` or `max_protocols:`)")
            protocols = protocols[:max_p]
        prot_rows, defs, data, wide = [], {}, [], []
        for p in protocols:
            prot_rows.append({"id": p.get("id"), "name": p.get("name"), "category": p.get("category"),
                              "description": strip_html(p.get("description")), "owner": p.get("owner"),
                              "created_at": p.get("created_at"), "modified_at": p.get("modified_at"),
                              "readouts": len(p.get("readout_definitions") or [])})
            for d in p.get("readout_definitions") or []:
                defs[str(d.get("id"))] = {"protocol_id": p.get("id"), "protocol": p.get("name"),
                                          "readout_id": d.get("id"), "readout": d.get("name"),
                                          "unit": d.get("unit_label") or d.get("unit"), "data_type": d.get("data_type")}
            for r in self._pages(c, f"{root}/protocols/{p['id']}/data"):
                base = {"protocol_id": p.get("id"), "protocol": p.get("name"), "row_id": r.get("id"),
                        "row_type": r.get("type"), "molecule_id": _id(r.get("molecule")),
                        "molecule": _name(r.get("molecule")), "batch_id": _id(r.get("batch")),
                        "run_id": _id(r.get("run")), "run_date": (r.get("run") or {}).get("run_date")
                        if isinstance(r.get("run"), dict) else None}
                w = dict(base)
                for rid, v in (r.get("readouts") or {}).items():
                    value, mod, outlier, note = _readout(v)
                    d = defs.get(str(rid), {})
                    w[d.get("readout", str(rid))] = value
                    num = value if isinstance(value, (int, float)) and not isinstance(value, bool) else None
                    data.append({**base, "readout": d.get("readout", str(rid)), "unit": d.get("unit"),
                                 "value": num, "value_text": None if num is not None else value,
                                 "modifier": mod, "outlier": outlier, "note": note})
                wide.append(w)
                if len(data) >= self.max_records * 10:
                    notes.append("protocol_data: stopped early; narrow with `protocols:`")
                    break
        cols = ["protocol_id", "protocol", "row_id", "row_type", "molecule_id", "molecule", "batch_id", "run_id",
                "run_date", "readout", "unit", "value", "value_text", "modifier", "outlier", "note"]
        return {"protocols": frame(prot_rows),
                "readout_definitions": frame(list(defs.values()),
                                             ["protocol_id", "protocol", "readout_id", "readout", "unit", "data_type"]),
                "protocol_data": frame(data, cols),
                "protocol_rows": frame(wide)}, notes

    def _pages(self, c, path, params=None):
        out, offset = [], 0
        while True:
            r = c.get_json(path, {"page_size": PAGE, "offset": offset, **(params or {})})
            objs = r.get("objects") or []
            out += objs
            offset += len(objs)
            if not objs or offset >= int(r.get("count", 0)) or len(out) >= self.max_records * 10:
                return out

    def mock_handler(self):
        defs = [{"id": 501, "name": "Concentration", "unit_label": "nM", "data_type": "Number"},
                {"id": 502, "name": "% Inhibition", "unit_label": "%", "data_type": "Number"},
                {"id": 503, "name": "Cell line", "unit_label": None, "data_type": "Text"}]
        protocol = {"id": 401, "name": "Cell viability CTG 72h", "category": "Cell based",
                    "description": "<p>CellTiter-Glo</p>", "owner": "Ada Okafor", "created_at": M.ts("2026-09-25"),
                    "modified_at": M.ts("2026-10-09"), "readout_definitions": defs}
        mols = {cpd: 600 + i for i, cpd in enumerate(M.COMPOUNDS)}
        rows = [{"id": r["row_id"], "type": "detail_row",
                 "molecule": {"id": mols[r["compound"]], "name": r["compound"]},
                 "batch": {"id": mols[r["compound"]] * 10 + 1}, "run": {"id": 700 + r["replicate"], "run_date": "2026-10-02"},
                 "readouts": {"501": r["concentration_nM"],
                              "502": {"value": r["inhibition_pct"], "outlier": False},
                              "503": r["cell_line"]}} for r in M.dose_response()]

        def page(objs, q):
            off, size = int(q.get("offset", 0)), int(q.get("page_size", 50))
            return {"count": len(objs), "offset": off, "page_size": size, "objects": objs[off: off + size]}

        def handler(method, path, q, headers, body):
            if not headers.get("x-cdd-token"):
                return 401, {"error": "Missing X-CDD-Token"}
            if path.endswith("/protocols"):
                return 200, page([protocol], q)
            if path.endswith("/protocols/401/data"):
                return 200, page(rows, q)
            return 404, {"error": "not found"}

        return handler


def _id(v):
    return v.get("id") if isinstance(v, dict) else v


def _name(v):
    return v.get("name") if isinstance(v, dict) else None

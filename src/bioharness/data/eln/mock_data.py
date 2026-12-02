"""One small, made-up study that every mock ELN server serves in its own vendor's format.

A kinase-inhibitor screen: three compounds tested on two cancer cell lines. CPD-002 is planted as the
most potent (lowest IC50), so tests can check that numbers survive each vendor's JSON or XML intact.
"""

from __future__ import annotations

import math
import random

OWNER = {"id": 7, "first": "Ada", "last": "Okafor", "email": "ada@example.org", "username": "aokafor"}

COMPOUNDS = {"CPD-001": 850.0, "CPD-002": 45.0, "CPD-003": 4000.0}  # true IC50 in nM
CELL_LINES = ["A549", "HCT116"]
CONCENTRATIONS_NM = [1, 10, 100, 1000, 10000]

EXPERIMENTS = [
    {"id": 101, "title": "Dose response CPD-001 in A549", "date": "2026-10-02", "status": "Success",
     "category": "Cell viability", "compound": "CPD-001", "cell_line": "A549", "ic50_nM": 812.5,
     "max_inhibition_pct": 96.1, "tags": ["kinase", "screen"],
     "body": "<p>CellTiter-Glo, 72 h. <b>Plate 1</b> edge wells excluded.</p>"},
    {"id": 102, "title": "Dose response CPD-002 in A549", "date": "2026-10-02", "status": "Success",
     "category": "Cell viability", "compound": "CPD-002", "cell_line": "A549", "ic50_nM": 41.7,
     "max_inhibition_pct": 98.4, "tags": ["kinase", "screen", "lead"],
     "body": "<p>CellTiter-Glo, 72 h. Strong response.</p>"},
    {"id": 103, "title": "Dose response CPD-003 in A549", "date": "2026-10-03", "status": "Success",
     "category": "Cell viability", "compound": "CPD-003", "cell_line": "A549", "ic50_nM": 3920.0,
     "max_inhibition_pct": 71.0, "tags": ["kinase", "screen"],
     "body": "<p>CellTiter-Glo, 72 h. Partial curve.</p>"},
    {"id": 104, "title": "Dose response CPD-001 in HCT116", "date": "2026-10-09", "status": "Success",
     "category": "Cell viability", "compound": "CPD-001", "cell_line": "HCT116", "ic50_nM": 905.0,
     "max_inhibition_pct": 94.3, "tags": ["kinase", "screen"],
     "body": "<p>Repeat in a second line.</p>"},
    {"id": 105, "title": "Dose response CPD-002 in HCT116", "date": "2026-10-09", "status": "Success",
     "category": "Cell viability", "compound": "CPD-002", "cell_line": "HCT116", "ic50_nM": 52.3,
     "max_inhibition_pct": 97.9, "tags": ["kinase", "screen", "lead"],
     "body": "<p>Confirms A549 result.</p>"},
    {"id": 106, "title": "Western blot pERK after CPD-002", "date": "2026-10-16", "status": "Running",
     "category": "Western blot", "compound": "CPD-002", "cell_line": "HCT116", "ic50_nM": None,
     "max_inhibition_pct": None, "tags": ["mechanism"],
     "body": "<p>pERK down at 100 nM. Loading control: GAPDH.</p>"},
]

SAMPLES = [
    {"id": 201, "name": "CPD-001 10 mM DMSO stock", "kind": "Compound", "concentration_mM": 10.0,
     "volume_uL": 480.0, "location": "Freezer B / Box 3 / A1", "created": "2026-09-20"},
    {"id": 202, "name": "CPD-002 10 mM DMSO stock", "kind": "Compound", "concentration_mM": 10.0,
     "volume_uL": 350.0, "location": "Freezer B / Box 3 / A2", "created": "2026-09-20"},
    {"id": 203, "name": "CPD-003 10 mM DMSO stock", "kind": "Compound", "concentration_mM": 10.0,
     "volume_uL": 495.0, "location": "Freezer B / Box 3 / A3", "created": "2026-09-21"},
    {"id": 204, "name": "A549 passage 12", "kind": "Cell line", "concentration_mM": None,
     "volume_uL": 1000.0, "location": "LN2 tank 1 / Rack 2", "created": "2026-09-15"},
    {"id": 205, "name": "HCT116 passage 8", "kind": "Cell line", "concentration_mM": None,
     "volume_uL": 1000.0, "location": "LN2 tank 1 / Rack 2", "created": "2026-09-15"},
]


def dose_response(seed: int = 7) -> list[dict]:
    """Percent inhibition per compound x cell line x concentration x replicate (Hill slope 1)."""
    rng = random.Random(seed)
    rows = []
    rid = 9000
    for cpd, ic50 in COMPOUNDS.items():
        for line in CELL_LINES:
            for c in CONCENTRATIONS_NM:
                for rep in (1, 2, 3):
                    rid += 1
                    inh = 100.0 / (1.0 + math.pow(ic50 / c, 1.0)) + rng.gauss(0, 3)
                    rows.append({"row_id": rid, "compound": cpd, "cell_line": line, "concentration_nM": c,
                                 "replicate": rep, "inhibition_pct": round(inh, 2)})
    return rows


def ts(date: str) -> str:
    return f"{date}T09:30:00Z"

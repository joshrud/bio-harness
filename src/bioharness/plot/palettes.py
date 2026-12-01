"""Named colour palettes, journal presets and colour-vision-deficiency (CVD) checks.

Journal palettes are the community palettes from the ggsci R package, which
imitate colours used in each journal's figures. They are not endorsed by the
journals. Journal size and font presets are approximate summaries of the
author guidelines; check the current guidelines before submission.
"""

from __future__ import annotations

from typing import Any

import numpy as np

# --------------------------------------------------------------------------- palettes
# name -> (colours, colour-blind safe?, source / note)
PALETTES: dict[str, dict[str, Any]] = {
    # colour-blind-safe qualitative palettes
    "okabe_ito": {
        "colors": ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"],
        "cvd_safe": True,
        "source": "Okabe & Ito 2008 (also called Wong, Nat Methods 2011). Default.",
    },
    "tol_bright": {
        "colors": ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"],
        "cvd_safe": True,
        "source": "Paul Tol, bright qualitative scheme",
    },
    "tol_vibrant": {
        "colors": ["#0077BB", "#33BBEE", "#009988", "#EE7733", "#CC3311", "#EE3377", "#BBBBBB"],
        "cvd_safe": True,
        "source": "Paul Tol, vibrant qualitative scheme",
    },
    "tol_muted": {
        "colors": ["#332288", "#88CCEE", "#44AA99", "#117733", "#999933", "#DDCC77", "#CC6677", "#882255", "#AA4499"],
        "cvd_safe": True,
        "source": "Paul Tol, muted qualitative scheme (9 colours)",
    },
    "tol_light": {
        "colors": ["#77AADD", "#EE8866", "#EEDD88", "#FFAABB", "#99DDFF", "#44BB99", "#BBCC33", "#AAAA00", "#DDDDDD"],
        "cvd_safe": True,
        "source": "Paul Tol, light qualitative scheme (fills, backgrounds)",
    },
    "tol_high_contrast": {
        "colors": ["#004488", "#DDAA33", "#BB5566"],
        "cvd_safe": True,
        "source": "Paul Tol, high-contrast scheme; also readable in greyscale",
    },
    "ibm": {
        "colors": ["#648FFF", "#785EF0", "#DC267F", "#FE6100", "#FFB000"],
        "cvd_safe": True,
        "source": "IBM Design colour-blind-safe palette",
    },
    "tableau_cb10": {
        "colors": ["#006BA4", "#FF800E", "#ABABAB", "#595959", "#5F9ED1", "#C85200", "#898989", "#A2C8EC", "#FFBC79", "#CFCFCF"],
        "cvd_safe": True,
        "source": "Tableau 10 Color Blind (matplotlib 'tableau-colorblind10')",
    },
    "grey": {
        "colors": ["#222222", "#777777", "#BBBBBB", "#4D4D4D", "#999999", "#DDDDDD"],
        "cvd_safe": True,
        "source": "Greyscale, for print in black and white",
    },
    # journal-inspired palettes (ggsci)
    "npg": {
        "colors": ["#E64B35", "#4DBBD5", "#00A087", "#3C5488", "#F39B7F", "#8491B4", "#91D1C2", "#DC0000", "#7E6148", "#B09C85"],
        "cvd_safe": False,
        "source": "ggsci 'npg': Nature Publishing Group style",
    },
    "aaas": {
        "colors": ["#3B4992", "#EE0000", "#008B45", "#631879", "#008280", "#BB0021", "#5F559B", "#A20056", "#808180", "#1B1919"],
        "cvd_safe": False,
        "source": "ggsci 'aaas': Science / AAAS style",
    },
    "nejm": {
        "colors": ["#BC3C29", "#0072B5", "#E18727", "#20854E", "#7876B1", "#6F99AD", "#FFDC91", "#EE4C97"],
        "cvd_safe": False,
        "source": "ggsci 'nejm': New England Journal of Medicine style",
    },
    "lancet": {
        "colors": ["#00468B", "#ED0000", "#42B540", "#0099B4", "#925E9F", "#FDAF91", "#AD002A", "#ADB6B6", "#1B1919"],
        "cvd_safe": False,
        "source": "ggsci 'lancet': The Lancet style",
    },
    "jama": {
        "colors": ["#374E55", "#DF8F44", "#00A1D5", "#B24745", "#79AF97", "#6A6599", "#80796B"],
        "cvd_safe": False,
        "source": "ggsci 'jama': Journal of the American Medical Association style",
    },
    "jco": {
        "colors": ["#0073C2", "#EFC000", "#868686", "#CD534C", "#7AA6DC", "#003C67", "#8F7700", "#3B3B3B", "#A73030", "#4A6990"],
        "cvd_safe": False,
        "source": "ggsci 'jco': Journal of Clinical Oncology style",
    },
    "bmj": {
        "colors": ["#2A6EBB", "#F0AB00", "#C50084", "#7D5CC6", "#E37222", "#69BE28", "#00B2A9", "#CD202C", "#747678"],
        "cvd_safe": False,
        "source": "ggsci 'bmj': BMJ style",
    },
    "frontiers": {
        "colors": ["#D51317", "#F39200", "#EFD500", "#95C11F", "#007B3D", "#31B7BC", "#0094CD", "#164194", "#6F286A", "#706F6F"],
        "cvd_safe": False,
        "source": "ggsci 'frontiers': Frontiers style",
    },
    "d3": {
        "colors": ["#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD", "#8C564B", "#E377C2", "#7F7F7F", "#BCBD22", "#17BECF"],
        "cvd_safe": False,
        "source": "D3 category10 (matplotlib 'tab10')",
    },
}
PALETTE_ALIASES = {
    "wong": "okabe_ito", "okabe": "okabe_ito", "colorblind": "okabe_ito", "nature": "npg", "science": "aaas",
    "tab10": "d3", "gray": "grey", "greyscale": "grey", "grayscale": "grey",
}

# Continuous colour maps that stay readable with colour-vision deficiency.
CVD_SAFE_CMAPS = {
    "sequential": ["viridis", "cividis", "magma", "inferno", "plasma", "mako", "rocket", "Blues", "Greys"],
    "diverging": ["RdBu_r", "PuOr_r", "BrBG", "vlag", "icefire"],
}

# --------------------------------------------------------------------------- journals
MM = 1 / 25.4
JOURNALS: dict[str, dict[str, Any]] = {
    "nature": {
        "widths_in": {"single": 89 * MM, "onehalf": 120 * MM, "double": 183 * MM},
        "style": {"palette": "npg", "font_family": ["Arial", "Helvetica"], "font_size": 7, "dpi": 600, "linewidth": 1.0,
                  "axes_linewidth": 0.6, "panel_label_weight": "bold"},
        "notes": "Nature: 89 mm single / 183 mm double column, sans-serif 5-7 pt, lowercase bold panel labels (a, b).",
    },
    "science": {
        "widths_in": {"single": 57 * MM, "onehalf": 121 * MM, "double": 184 * MM},
        "style": {"palette": "aaas", "font_family": ["Helvetica", "Arial"], "font_size": 7, "dpi": 600, "linewidth": 1.0,
                  "axes_linewidth": 0.6, "panel_label_weight": "bold"},
        "notes": "Science: 5.7 cm single / 12.1 cm 1.5 / 18.4 cm double column, Helvetica, bold capital panel labels (A, B).",
    },
    "cell": {
        "widths_in": {"single": 85 * MM, "onehalf": 114 * MM, "double": 174 * MM},
        "style": {"palette": "okabe_ito", "font_family": ["Arial", "Helvetica"], "font_size": 7, "dpi": 600,
                  "linewidth": 1.0, "axes_linewidth": 0.6, "panel_label_weight": "bold"},
        "notes": "Cell Press: 85 mm single / 114 mm 1.5 / 174 mm full width, Arial 6-8 pt. Cell has no house palette; Okabe-Ito used.",
    },
    "pnas": {
        "widths_in": {"single": 87 * MM, "onehalf": 114 * MM, "double": 178 * MM},
        "style": {"palette": "okabe_ito", "font_family": ["Arial", "Helvetica"], "font_size": 7, "dpi": 600,
                  "linewidth": 1.0, "axes_linewidth": 0.6, "panel_label_weight": "bold"},
        "notes": "PNAS: 8.7 cm single / 11.4 cm 1.5 / 17.8 cm double column, sans-serif 6-8 pt.",
    },
    "plos": {
        "widths_in": {"single": 5.2, "double": 7.5},
        "style": {"palette": "okabe_ito", "font_family": ["Arial", "Times New Roman"], "font_size": 8, "dpi": 600,
                  "linewidth": 1.0, "axes_linewidth": 0.6},
        "notes": "PLOS: up to 7.5 in wide (5.2 in for a figure beside text), 8-12 pt Arial / Times, TIFF or EPS.",
    },
    "nejm": {
        "widths_in": {},
        "style": {"palette": "nejm", "font_family": ["Arial", "Helvetica"], "font_size": 8, "dpi": 600},
        "notes": "NEJM-style colours and fonts only (NEJM redraws accepted figures); set width yourself.",
    },
    "lancet": {
        "widths_in": {},
        "style": {"palette": "lancet", "font_family": ["Arial", "Helvetica"], "font_size": 8, "dpi": 600},
        "notes": "Lancet-style colours and fonts only; set width yourself.",
    },
    "jama": {
        "widths_in": {},
        "style": {"palette": "jama", "font_family": ["Arial", "Helvetica"], "font_size": 8, "dpi": 600},
        "notes": "JAMA-style colours and fonts only; set width yourself.",
    },
    "jco": {
        "widths_in": {},
        "style": {"palette": "jco", "font_family": ["Arial", "Helvetica"], "font_size": 8, "dpi": 600},
        "notes": "JCO-style colours and fonts only; set width yourself.",
    },
    "bmj": {
        "widths_in": {},
        "style": {"palette": "bmj", "font_family": ["Arial", "Helvetica"], "font_size": 8, "dpi": 600},
        "notes": "BMJ-style colours and fonts only; set width yourself.",
    },
    "frontiers": {
        "widths_in": {"single": 85 * MM, "double": 180 * MM},
        "style": {"palette": "frontiers", "font_family": ["Arial", "Helvetica"], "font_size": 8, "dpi": 600},
        "notes": "Frontiers: about 85 mm single / 180 mm double column.",
    },
}
JOURNAL_ALIASES = {"science_advances": "science", "aaas": "science", "npg": "nature", "nature_methods": "nature",
                   "nature_communications": "nature", "cell_reports": "cell", "plos_one": "plos"}


def palette_names() -> list[str]:
    return sorted(PALETTES)


def lookup_palette(name: str) -> tuple[str, dict[str, Any]] | None:
    key = name.strip().lower().replace("-", "_").replace(" ", "_")
    key = PALETTE_ALIASES.get(key, key)
    return (key, PALETTES[key]) if key in PALETTES else None


def lookup_journal(name: str) -> tuple[str, dict[str, Any]] | None:
    key = name.strip().lower().replace("-", "_").replace(" ", "_")
    key = JOURNAL_ALIASES.get(key, key)
    return (key, JOURNALS[key]) if key in JOURNALS else None


# --------------------------------------------------------------------------- colour science
# Machado, Oliveira & Fernandes 2009, severity 1.0, applied in linear RGB.
CVD_MATRICES = {
    "protanopia": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
    "deuteranopia": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
    "tritanopia": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]),
}
VISION_TYPES = ["normal", "deuteranopia", "protanopia", "tritanopia", "greyscale"]
# CIEDE2000 distance under which two colours are hard to tell apart as small plot marks.
DE_CONFUSABLE = 8.0
DE_INDISTINCT = 5.0


def _to_linear(rgb: np.ndarray) -> np.ndarray:
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def _to_srgb(lin: np.ndarray) -> np.ndarray:
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)


def simulate(rgb: np.ndarray, vision: str) -> np.ndarray:
    """Simulate how sRGB colours (..., 3) in 0-1 look with a given vision type."""
    rgb = np.asarray(rgb, dtype=float)
    if vision == "normal":
        return rgb
    lin = _to_linear(rgb[..., :3])
    if vision in ("greyscale", "grayscale", "achromatopsia"):
        y = lin @ np.array([0.2126, 0.7152, 0.0722])
        out = _to_srgb(np.repeat(y[..., None], 3, axis=-1))
    else:
        out = _to_srgb(lin @ CVD_MATRICES[vision].T)
    if rgb.shape[-1] == 4:
        out = np.concatenate([out, rgb[..., 3:]], axis=-1)
    return out


def _to_lab(rgb: np.ndarray) -> np.ndarray:
    lin = _to_linear(np.asarray(rgb, dtype=float))
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def delta_e2000(lab1: np.ndarray, lab2: np.ndarray) -> float:
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cb**7 / (Cb**7 + 25**7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    if C1p * C2p == 0:
        dh = 0.0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) > 180:
        hbp = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    else:
        hbp = (h1p + h2p) / 2
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dtheta = 30 * np.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cbp**7 / (Cbp**7 + 25**7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return float(np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh)))


def to_rgb_array(colors: list[str]) -> np.ndarray:
    from matplotlib.colors import to_rgb

    return np.array([to_rgb(c) for c in colors], dtype=float).reshape(-1, 3)


def to_hex(color: Any) -> str:
    from matplotlib.colors import to_hex as _hex

    return _hex(color).upper()


def check_colors(colors: list[str], labels: list[str] | None = None) -> dict[str, Any]:
    """How distinguishable each pair of colours is under each vision type (CIEDE2000)."""
    labels = [str(x) for x in (labels or colors)]
    uniq: dict[str, str] = {}
    for lab, c in zip(labels, colors):
        uniq.setdefault(lab, c)
    labels, colors = list(uniq), list(uniq.values())
    rgb = to_rgb_array(colors)
    report: dict[str, Any] = {"colors": dict(zip(labels, [to_hex(c) for c in colors])), "vision": {}, "warnings": []}
    for v in VISION_TYPES:
        lab = _to_lab(simulate(rgb, v))
        worst, pairs = None, []
        for i in range(len(colors)):
            for j in range(i + 1, len(colors)):
                if colors[i].upper() == colors[j].upper():
                    continue  # the same colour on purpose
                d = delta_e2000(lab[i], lab[j])
                if worst is None or d < worst[0]:
                    worst = (d, labels[i], labels[j])
                if d < DE_CONFUSABLE:
                    pairs.append({"pair": [labels[i], labels[j]], "delta_e": round(d, 1)})
        report["vision"][v] = {
            "min_delta_e": round(worst[0], 1) if worst else None,
            "closest_pair": [worst[1], worst[2]] if worst else None,
            "confusable_pairs": sorted(pairs, key=lambda p: p["delta_e"]),
        }
        for p in pairs:
            level = "indistinguishable" if p["delta_e"] < DE_INDISTINCT else "hard to tell apart"
            if v != "greyscale":  # greyscale is informational; many good palettes collide there
                report["warnings"].append(f"{p['pair'][0]} and {p['pair'][1]} are {level} with {v} (ΔE {p['delta_e']})")
    report["cvd_ok"] = not report["warnings"]
    return report

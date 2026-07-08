"""Mullion section catalogues, exposed for the configurator.

Two catalogues mirroring sections.py: aluminium proprietary profiles and steel
add-on (RHS/SHS) reinforcing sections. Row indices match the lookups in
models.structural.mullion (lookupAluminiumProfile / lookupRHS).
"""
from models.structural.mullion import _load_aluminium_data, _load_addon_data


def _build(df, label_fn) -> list[dict]:
    cat = []
    for row, data in df.iterrows():
        cat.append({
            "row": int(row),
            "ref": str(data["ref"]),
            "depth_mm": float(data["depth_mm"]),
            "label": label_fn(data),
        })
    return cat


ALU_SECTIONS: list[dict] = _build(
    _load_aluminium_data(),
    lambda d: f"{d['ref']} ({int(d['depth_mm'])} mm)",
)
ADDON_SECTIONS: list[dict] = _build(
    _load_addon_data(),
    lambda d: f"{d['family']} {d['ref']}",
)

ALU_SECTION_ROWS: tuple = tuple(s["row"] for s in ALU_SECTIONS)
ALU_SECTION_LABELS: tuple = tuple(s["label"] for s in ALU_SECTIONS)
ADDON_SECTION_ROWS: tuple = tuple(s["row"] for s in ADDON_SECTIONS)
ADDON_SECTION_LABELS: tuple = tuple(s["label"] for s in ADDON_SECTIONS)

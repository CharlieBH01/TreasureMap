"""Kingspan C-section catalogue, exposed for the configurator.

Built once at import from the same cached dataframe the structural module
uses, so the catalogue row indices here always match lookupSectionRow().
User-facing labels are depth × flange × gauge in mm (the catalogue reference
is kept in the data for tooltips/debugging but not shown).

All mm→m conversion for section depths lives here (DEPTH_M_BY_ROW).
"""
from models.structural import _load_kingspan_data


def _format_dim(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


def _build_catalogue() -> list[dict]:
    df = _load_kingspan_data()
    catalogue = []
    for row, data in df.iterrows():
        depth_mm = float(data["W (mm)"])
        flange_mm = float(data["F (mm)"])
        gauge_mm = float(data["T (mm)"])
        catalogue.append({
            "row": int(row),
            "ref": str(data["Section Ref."]),
            "depth_mm": depth_mm,
            "flange_mm": flange_mm,
            "gauge_mm": gauge_mm,
            "depth_m": depth_mm / 1000.0,
            "label": f"{_format_dim(depth_mm)} × {_format_dim(flange_mm)} × {_format_dim(gauge_mm)}",
        })
    return catalogue


SECTIONS: list[dict] = _build_catalogue()
SECTION_ROWS: tuple = tuple(s["row"] for s in SECTIONS)
SECTION_LABELS: tuple = tuple(s["label"] for s in SECTIONS)
DEPTH_M_BY_ROW: dict[int, float] = {s["row"]: s["depth_m"] for s in SECTIONS}


def rows_for_depth_range(lo_mm: float, hi_mm: float) -> list[int]:
    """Catalogue rows whose depth falls within [lo_mm, hi_mm]."""
    return [s["row"] for s in SECTIONS if lo_mm <= s["depth_mm"] <= hi_mm]

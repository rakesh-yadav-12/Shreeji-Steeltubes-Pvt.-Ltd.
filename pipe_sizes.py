"""Pipe size table kept on the server: Inch <-> NB (mm) -> OD (mm).
The calculator (static/calculator.html) asks /calc/sizes while the user types.
1/2" to 6" = Shreeji's own OD list; the other sizes are standard values.
To change an OD or add a size, just edit the SIZES list below and restart the app.

Each row: (inch label, inch value, NB mm, OD mm)
"""
import re

SIZES = [
    ("1/8", 0.125, 6, 10.3), ("1/4", 0.25, 8, 13.7), ("3/8", 0.375, 10, 17.1),
    ("1/2", 0.5, 15, 21.7), ("3/4", 0.75, 20, 26.7), ("1", 1, 25, 33.7),
    ("1 1/4", 1.25, 32, 42.4), ("1 1/2", 1.5, 40, 48.3), ("2", 2, 50, 60.3),
    ("2 1/2", 2.5, 65, 76.3), ("3", 3, 80, 88.9), ("3 1/2", 3.5, 90, 101.6),
    ("4", 4, 100, 114.3), ("5", 5, 125, 139.7), ("6", 6, 150, 165.1),
    ("8", 8, 200, 219.1), ("10", 10, 250, 273.0), ("12", 12, 300, 323.9),
    ("14", 14, 350, 355.6), ("16", 16, 400, 406.4), ("18", 18, 450, 457.0),
    ("20", 20, 500, 508.0), ("22", 22, 550, 559.0), ("24", 24, 600, 610.0),
    ("26", 26, 650, 660.0), ("28", 28, 700, 711.0), ("30", 30, 750, 762.0),
    ("32", 32, 800, 813.0), ("34", 34, 850, 864.0), ("36", 36, 900, 914.0),
    ("40", 40, 1000, 1016.0), ("42", 42, 1050, 1067.0), ("48", 48, 1200, 1219.0),
]


def _row(r):
    od = r[3]
    return {"inch": r[0], "nb": r[2], "od": int(od) if float(od).is_integer() else od}


def parse_inch(s):
    """1/2 , 3/4 , 1 1/2 , 1-1/2 , 1.5 , 0.5 , 2" -> number (0 if not a complete inch value)"""
    s = re.sub(r"\s+", " ", str(s or "").replace('"', "").replace("'", "").replace("-", " ").strip())
    m = re.fullmatch(r"(\d+) (\d+)/(\d+)", s)
    if m:
        return int(m[1]) + int(m[2]) / int(m[3]) if int(m[3]) else 0
    m = re.fullmatch(r"(\d+)/(\d+)", s)
    if m:
        return int(m[1]) / int(m[2]) if int(m[2]) else 0
    return float(s) if re.fullmatch(r"\d+(\.\d+)?", s) else 0


def search(by, q, limit=8):
    """by = 'in' (typed inch) or 'nb' (typed NB) or 'od' (typed OD mm). Returns {"items": [...suggestions...], "exact": row or None}"""
    q = re.sub(r"\s+", " ", str(q or "").replace('"', "").strip())
    if by in ("nb", "od"):
        q = re.sub(r"[^0-9.]", "", q)      # 20NB / 20 NB / 20nb / NB20 -> 20 (same cleanup for OD mm)
    if not q:
        return {"items": [], "exact": None}
    if by == "nb":
        key = lambda r: str(r[2])
        val = float(q) if re.fullmatch(r"\d+(\.\d+)?", q) else 0
        exact = next((r for r in SIZES if val and r[2] == val), None)
    elif by == "od":
        key = lambda r: str(r[3])
        val = float(q) if re.fullmatch(r"\d+(\.\d+)?", q) else 0
        exact = next((r for r in SIZES if val and abs(r[3] - val) < 1e-6), None)
    else:
        q = q.replace("-", " ")
        key = lambda r: r[0]
        val = parse_inch(q)
        exact = next((r for r in SIZES if val and abs(r[1] - val) < 1e-6), None)
    items = [r for r in SIZES if key(r).startswith(q)]
    if by == "od" and not items and val:
        # nothing starts with the typed digits (e.g. "220") -> suggest the nearest standard ODs instead
        items = sorted(SIZES, key=lambda r: abs(r[3] - val))[:limit]
    if exact and exact not in items:
        items.insert(0, exact)
    return {"items": [_row(r) for r in items[:limit]], "exact": _row(exact) if exact else None}

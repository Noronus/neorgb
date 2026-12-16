"""Where each LED of a keyboard sits.

OpenRGB names keyboard LEDs after their key ("Key: Escape", "Key: Q", ...).
Those names are looked up in a full-size physical layout (ISO or ANSI) to get
the real key position and size in key units.  Keyboards without names fall
back to OpenRGB's matrix map (one cell per key).  The setup wizard in the GUI
stores corrections per LED on top of that.

Positions are [x, y, w, h] in key units (1 u = one normal key), top left.
"""

from __future__ import annotations

# ---------------------------------------------------------------- full size layout
_F = 0.0     # rows: function keys at y 0, the main block from y 1.5
_R1, _R2, _R3, _R4, _R5 = 1.5, 2.5, 3.5, 4.5, 5.5
NAV = 15.25  # Insert/Delete column
NUM = 18.5   # number pad


def _row(y: float, x: float, keys: str) -> dict[str, list[float]]:
    return {k: [x + i, y, 1, 1] for i, k in enumerate(keys.split(" "))}


COMMON: dict[str, list[float]] = {
    "Escape": [0, _F, 1, 1],
    **{f"F{i}": [1 + i + (0.5 if i > 4 else 0) + (0.5 if i > 8 else 0), _F, 1, 1] for i in range(1, 13)},
    "Print Screen": [NAV, _F, 1, 1], "Scroll Lock": [NAV + 1, _F, 1, 1], "Pause/Break": [NAV + 2, _F, 1, 1],
    "Calculator": [NUM, _F, 1, 1], "Media Mute": [NUM + 1, _F, 1, 1],
    "Media Volume -": [NUM + 2, _F, 1, 1], "Media Volume +": [NUM + 3, _F, 1, 1],
    **_row(_R1, 0, "` 1 2 3 4 5 6 7 8 9 0 - ="),
    "Backspace": [13, _R1, 2, 1],
    "Insert": [NAV, _R1, 1, 1], "Home": [NAV + 1, _R1, 1, 1], "Page Up": [NAV + 2, _R1, 1, 1],
    "Num Lock": [NUM, _R1, 1, 1], "Number Pad /": [NUM + 1, _R1, 1, 1],
    "Number Pad *": [NUM + 2, _R1, 1, 1], "Number Pad -": [NUM + 3, _R1, 1, 1],
    "Tab": [0, _R2, 1.5, 1],
    **_row(_R2, 1.5, "Q W E R T Y U I O P [ ]"),
    "Delete": [NAV, _R2, 1, 1], "End": [NAV + 1, _R2, 1, 1], "Page Down": [NAV + 2, _R2, 1, 1],
    "Number Pad 7": [NUM, _R2, 1, 1], "Number Pad 8": [NUM + 1, _R2, 1, 1],
    "Number Pad 9": [NUM + 2, _R2, 1, 1], "Number Pad +": [NUM + 3, _R2, 1, 2],
    "Caps Lock": [0, _R3, 1.75, 1],
    **_row(_R3, 1.75, "A S D F G H J K L ; '"),
    "Number Pad 4": [NUM, _R3, 1, 1], "Number Pad 5": [NUM + 1, _R3, 1, 1], "Number Pad 6": [NUM + 2, _R3, 1, 1],
    **_row(_R4, 2.25, "Z X C V B N M , . /"),
    "Right Shift": [12.25, _R4, 2.75, 1],
    "Up Arrow": [NAV + 1, _R4, 1, 1],
    "Number Pad 1": [NUM, _R4, 1, 1], "Number Pad 2": [NUM + 1, _R4, 1, 1],
    "Number Pad 3": [NUM + 2, _R4, 1, 1], "Number Pad Enter": [NUM + 3, _R4, 1, 2],
    "Left Control": [0, _R5, 1.25, 1], "Left Windows": [1.25, _R5, 1.25, 1], "Left Alt": [2.5, _R5, 1.25, 1],
    "Space": [3.75, _R5, 6.25, 1], "Right Alt": [10, _R5, 1.25, 1],
    "Right Windows": [11.25, _R5, 1.25, 1], "Right Fn": [12.5, _R5, 1.25, 1], "Menu": [12.5, _R5, 1.25, 1],
    "Left Fn": [1.25, _R5, 1.25, 1],
    "Right Control": [13.75, _R5, 1.25, 1],
    "Left Arrow": [NAV, _R5, 1, 1], "Down Arrow": [NAV + 1, _R5, 1, 1], "Right Arrow": [NAV + 2, _R5, 1, 1],
    "Number Pad 0": [NUM, _R5, 2, 1], "Number Pad .": [NUM + 2, _R5, 1, 1],
}

LAYOUTS: dict[str, dict[str, list[float] | None]] = {
    "iso": {**COMMON,
            "Enter": [13.75, _R2, 1.25, 2], "#": [12.75, _R3, 1, 1],
            "Left Shift": [0, _R4, 1.25, 1], "\\ (ISO)": [1.25, _R4, 1, 1], "\\ (ANSI)": None},
    "ansi": {**COMMON,
             "\\ (ANSI)": [13.5, _R2, 1.5, 1], "Enter": [12.75, _R3, 2.25, 1],
             "Left Shift": [0, _R4, 2.25, 1], "#": None, "\\ (ISO)": None},
}
LAYOUT_NAMES = {"iso": "ISO (Deutsch)", "ansi": "ANSI (US)", "matrix": "Raster von OpenRGB"}


def key_name(led_name: str) -> str:
    return led_name[5:] if led_name.startswith("Key: ") else led_name


def template(names: list[str], matrix: tuple[int, int, list[int]] | None, layout: str) -> list[list[float] | None]:
    """Position of each LED from its name, or from the matrix map."""
    n = len(names)
    out: list[list[float] | None] = [None] * n
    table = LAYOUTS.get(layout)
    if table is not None:
        for i, nm in enumerate(names):
            pos = table.get(key_name(nm))
            if pos is not None:
                out[i] = list(pos)
        return out
    if matrix:
        h, w, cells = matrix
        for k, led in enumerate(cells):
            if 0 <= led < n and out[led] is None:
                out[led] = [float(k % w), float(k // w), 1.0, 1.0]
    return out


def default_layout(names: list[str], matrix) -> str:
    """ISO if the names match a keyboard at all, else the matrix map."""
    known = sum(1 for nm in names if key_name(nm) in COMMON)
    return "iso" if known >= 10 else "matrix"


def resolve(names: list[str], matrix, cfg: dict | None) -> dict:
    """{"layout", "keys": [[x,y,w,h] | None per LED], "size": [w, h]} with the user's corrections."""
    cfg = cfg or {}
    layout = cfg.get("layout") or default_layout(names, matrix)
    keys = template(names, matrix, layout)
    for idx, pos in (cfg.get("keys") or {}).items():
        try:
            i = int(idx)
        except ValueError:
            continue
        if 0 <= i < len(keys):
            keys[i] = [float(v) for v in pos][:4] if pos else None
    # corrections are stored in these same coordinates, so nothing is shifted;
    # a keyboard without number pad simply ends further left
    placed = [k for k in keys if k]
    size = [max(k[0] + k[2] for k in placed), max(k[1] + k[3] for k in placed)] if placed else [1.0, 1.0]
    return {"layout": layout, "keys": keys, "size": size}

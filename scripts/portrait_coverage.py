"""Check paired portrait annotations in aligned pixels, never infer hidden skin."""
import argparse
import json
import math
from pathlib import Path

LEVELS = ("eye", "cheek", "nose", "mouth", "jaw", "chin")
SIDES = ("left", "right")
LAYERS = ("skin", "hair", "neck")


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def audit(data):
    if not isinstance(data, dict) or set(data) != {"y", "left", "right"}:
        raise ValueError("Expected y, left and right")
    y = data["y"]
    if not isinstance(y, list) or len(y) != len(LEVELS) or not all(map(number, y)):
        raise ValueError("Supply one finite y per level: " + ", ".join(LEVELS))
    if any(b <= a for a, b in zip(y, y[1:])):
        raise ValueError("Rows must run from eye to chin")
    missing, hidden, results = [], [], {}
    for side in SIDES:
        rows = data[side]
        if not isinstance(rows, dict) or set(rows) - set(LEVELS):
            raise ValueError("Unknown level for " + side)
        results[side] = {}
        previous = None
        for name, height in zip(LEVELS, y):
            label = side + "." + name
            row = rows.get(name)
            if row is None:
                missing.append(label)
                previous = None
                continue
            if not isinstance(row, dict) or not row or set(row) - set(LAYERS):
                raise ValueError("Invalid layers at " + label)
            if "skin" not in row:
                missing.append(label + ".skin")
            elif row["skin"] is None:
                hidden.append(label + ".skin")
            values = results[side][name] = {}
            for layer, pair in row.items():
                if pair is None and layer == "skin":
                    continue
                if not isinstance(pair, list) or len(pair) != 2 or not all(map(number, pair)):
                    raise ValueError(label + "." + layer + " needs [reference x, candidate x]")
                delta = (pair[1] - pair[0]) * (-1 if side == "left" else 1)
                item = values[layer] = {"outward_px": delta}
                if previous and previous[1].get(layer) is not None:
                    old_y, old = previous
                    item["chords_px"] = [math.hypot(x - start, height - old_y)
                                         for x, start in zip(pair, old[layer])]
            previous = height, row
    return {"coverage": "incomplete" if missing else "limited" if hidden else "complete",
            "missing": missing, "occluded": hidden, "levels": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    args = parser.parse_args()
    try:
        report = audit(json.loads(args.annotations.read_text(encoding="utf-8-sig")))
        print(json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, OSError, OverflowError) as error:
        parser.error(str(error))
    return 2 if report["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

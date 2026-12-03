"""Parse CHI electrochemical workstation .txt files (CV/LSV/i-t/EIS) into clean CSV + metadata JSON."""
import argparse
import csv
import json
import re
from pathlib import Path

UNIT_SCALE = {"A": 1.0, "mA": 1e3, "uA": 1e6, "µA": 1e6}


def parse_chi_file(path: Path, unit: str = "uA", area_cm2: float | None = None,
                   segment: str = "all") -> tuple[dict, list[tuple[float, float]]]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    meta: dict[str, str | float | int] = {"source": str(path)}
    header_idx = None
    for idx, line in enumerate(lines):
        s = line.strip()
        if s.lower().startswith("potential/") or s.lower().startswith("time/"):
            header_idx = idx
            meta["columns"] = s
            break
        if "=" in s and not s.lower().startswith("segment"):
            k, v = [p.strip() for p in s.split("=", 1)]
            meta[k] = v
        elif s.startswith("Instrument Model:"):
            meta["instrument"] = s.split(":", 1)[1].strip()
        elif idx == 1 and s:
            meta["technique"] = s

    if header_idx is None:
        raise ValueError(f"Could not find data header (Potential/ or Time/) in {path}")

    scale = UNIT_SCALE[unit] / (area_cm2 if area_cm2 else 1.0)
    raw_pairs: list[tuple[float, float]] = []
    for line in lines[header_idx + 1:]:
        parts = re.split(r"[,\t;]+", line.strip())
        if len(parts) < 2:
            continue
        try:
            raw_pairs.append((float(parts[0]), float(parts[1]) * scale))
        except ValueError:
            continue

    # Detect CV segments by reversal of potential direction
    selected = raw_pairs
    if segment == "last_cycle" and len(raw_pairs) > 10:
        turns = [0]
        prev_dir = 0
        for i in range(1, len(raw_pairs)):
            dx = raw_pairs[i][0] - raw_pairs[i - 1][0]
            cur_dir = 1 if dx > 0 else (-1 if dx < 0 else prev_dir)
            if prev_dir != 0 and cur_dir != prev_dir:
                turns.append(i - 1)
            if cur_dir != 0:
                prev_dir = cur_dir
        turns.append(len(raw_pairs) - 1)
        meta["detected_segments"] = len(turns) - 1
        if len(turns) >= 3:
            selected = raw_pairs[turns[-3]:]
            meta["selected_segment_note"] = f"Last full cycle (last 2 segments of {len(turns) - 1})"

    meta["total_points"] = len(raw_pairs)
    meta["exported_points"] = len(selected)
    meta["current_unit"] = f"{unit} cm^-2" if area_cm2 else unit
    return meta, selected


def main():
    ap = argparse.ArgumentParser(description="Convert CHI .txt electrochemical file to clean CSV.")
    ap.add_argument("input", type=Path, help="Input CHI .txt file")
    ap.add_argument("-o", "--output", type=Path, required=True, help="Output .csv path")
    ap.add_argument("--unit", choices=["A", "mA", "uA"], default="uA", help="Current output unit")
    ap.add_argument("--area-cm2", type=float, default=None, help="Optional electrode area (cm^2) for current density")
    ap.add_argument("--segment", choices=["all", "last_cycle"], default="all", help="Keep all data or only last CV cycle")
    args = ap.parse_args()

    meta, pairs = parse_chi_file(args.input, unit=args.unit, area_cm2=args.area_cm2, segment=args.segment)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    y_header = f"Current density ({args.unit} cm^-2)" if args.area_cm2 else f"Current ({args.unit})"
    with args.output.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Potential (V)", y_header])
        w.writerows(pairs)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

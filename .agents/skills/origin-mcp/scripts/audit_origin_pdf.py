"""Unified QA audit for Origin-exported chemistry PDFs: physical size, min font size, collisions, and Unicode/font extractability."""
import argparse
import subprocess
import sys
from pathlib import Path

import pymupdf

SCRIPTS_DIR = Path(__file__).resolve().parent
VENDOR_SCRIPTS = SCRIPTS_DIR / "vendor"
AUDIT_TEXT = VENDOR_SCRIPTS / "audit_pdf_text.py"
AUDIT_COLLISIONS = VENDOR_SCRIPTS / "audit_figure_collisions.py"


def check_page_size(pdf_path: Path, target_width_mm: float | None, tolerance_mm: float,
                    max_width_mm: float, max_height_mm: float) -> tuple[bool, str]:
    doc = pymupdf.open(str(pdf_path))
    try:
        if len(doc) == 0:
            return False, "FAIL: PDF has 0 pages."
        rect = doc[0].rect
        w_mm = rect.width * 25.4 / 72.0
        h_mm = rect.height * 25.4 / 72.0
    finally:
        doc.close()

    if w_mm < 15.0 or h_mm < 15.0:
        return False, f"FAIL: Collapsed page detected ({w_mm:.2f} x {h_mm:.2f} mm). Check Origin page size."
    if h_mm > max_height_mm:
        return False, f"FAIL: Page height {h_mm:.2f} mm exceeds journal page limit (<= {max_height_mm:.0f} mm)."
    if target_width_mm is not None:
        diff = abs(w_mm - target_width_mm)
        if diff > tolerance_mm:
            return False, (f"FAIL: Width {w_mm:.2f} mm deviates from target {target_width_mm:.1f} mm "
                           f"by {diff:.2f} mm (tolerance +/-{tolerance_mm:.1f} mm). Height: {h_mm:.2f} mm.")
        return True, f"PASS: Physical size = {w_mm:.2f} x {h_mm:.2f} mm (target {target_width_mm:.1f} mm, delta {w_mm - target_width_mm:+.2f} mm)."
    if w_mm > max_width_mm:
        return False, (f"FAIL: Width {w_mm:.2f} mm exceeds journal double-column maximum ({max_width_mm:.0f} mm). "
                       "Call set_page_size(graph, 89, 66) or set_page_size(graph, 183, 120), or pass --target-width-mm explicitly.")
    return True, f"PASS: Physical size = {w_mm:.2f} x {h_mm:.2f} mm (within <= {max_width_mm:.0f} x {max_height_mm:.0f} mm journal bounds)."


def check_pdf_unicode_and_fonts(pdf_path: Path, strict_unicode: bool) -> tuple[bool, str]:
    doc = pymupdf.open(str(pdf_path))
    try:
        page = doc[0]
        fonts = page.get_fonts()
        text = page.get_text()
    finally:
        doc.close()

    type3_fonts = [f for f in fonts if (f[2] or "").lower() == "type3"]
    bad_chars = [ch for ch in text if ord(ch) < 32 and ch not in ("\n", "\r", "\t")]
    printable = [ch for ch in text if not ch.isspace()]
    if not type3_fonts and not bad_chars:
        return True, f"PASS: All {len(fonts)} embedded font(s) are vector TrueType/Type1 with clean Unicode mapping."

    detail = (f"Type3 font subsets={len(type3_fonts)}/{len(fonts)}, "
              f"unmapped control chars={len(bad_chars)}/{len(printable) + len(bad_chars)}. "
              "Origin's PDF driver emits Type3 glyphs without /ToUnicode for rotated or Unicode labels (e.g. µ, ⁻¹, −). "
              "Vector rendering/print is intact, but also export .svg and .opju for fully editable text.")
    if strict_unicode:
        return False, f"FAIL (strict-unicode): {detail}"
    return True, f"WARN (Unicode/Type3): {detail}"


def run_step(name: str, cmd: list[str]) -> int:
    print(f"\n=== {name} ===", flush=True)
    proc = subprocess.run(cmd, text=True)
    return proc.returncode


def main():
    ap = argparse.ArgumentParser(description="Audit an Origin-exported PDF against chemistry journal QA gates.")
    ap.add_argument("pdf", type=Path, help="Path to exported PDF figure")
    ap.add_argument("--target-width-mm", type=float, default=None, help="Expected width in mm (e.g. 89 or 183)")
    ap.add_argument("--tolerance-mm", type=float, default=3.0, help="Allowed width tolerance in mm (default 3.0)")
    ap.add_argument("--max-width-mm", type=float, default=188.0, help="Max width in mm when --target-width-mm is omitted (default 188.0)")
    ap.add_argument("--max-height-mm", type=float, default=230.0, help="Max height in mm (default 230.0)")
    ap.add_argument("--min-pt", type=float, default=5.0, help="Minimum allowed font size in pt (default 5.0)")
    ap.add_argument("--strict-unicode", action="store_true", help="Treat missing PDF /ToUnicode (Type3 fonts) as FAIL")
    args = ap.parse_args()

    pdf = args.pdf.resolve(strict=True)
    ok_size, msg_size = check_page_size(pdf, args.target_width_mm, args.tolerance_mm,
                                        args.max_width_mm, args.max_height_mm)
    print("=== 1. Physical Page Size ===")
    print(msg_size)

    ok_uni, msg_uni = check_pdf_unicode_and_fonts(pdf, args.strict_unicode)
    print("\n=== 2. PDF Font & Unicode Extractability ===")
    print(msg_uni)

    rc_text = run_step(
        "3. PDF Text & Font Floor Audit",
        [sys.executable, str(AUDIT_TEXT), str(pdf), "--min-pt", str(args.min_pt)],
    )
    rc_coll = run_step(
        "4. PDF Collision & Clipping Audit",
        [sys.executable, str(AUDIT_COLLISIONS), str(pdf)],
    )

    overall_ok = ok_size and ok_uni and rc_text == 0 and rc_coll == 0
    print("\n=== OVERALL VERDICT ===")
    print("PASS" if overall_ok else "FAIL (fix issues above, re-export, and re-audit)")
    sys.exit(0 if overall_ok else 1)


if __name__ == "__main__":
    main()

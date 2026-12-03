"""Render a visual color swatch card PNG directly from references/color-palettes.md."""
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SKILL_DIR = Path(__file__).resolve().parents[1]
MD_PATH = SKILL_DIR / "references" / "color-palettes.md"
OUT_PATH = SKILL_DIR / "references" / "palette-swatches.png"

HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def load_font(size: int, bold: bool = False):
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/msyhbd.ttc"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/msyh.ttc"]
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_cjk_font(size: int, bold: bool = False):
    candidates = (
        ["C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc", "C:/Windows/Fonts/arial.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def blend_white(rgb: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    return tuple(round(c * alpha + 255 * (1.0 - alpha)) for c in rgb)


def parse_palettes(md_text: str) -> list[tuple[str, list[tuple[str, str, list[str], str]]]]:
    """Parse sections and named palettes from color-palettes.md.
    Returns: [(section_title, [(palette_id, subtitle, [hex...], kind), ...])]
    """
    sections: list[tuple[str, list[tuple[str, str, list[str], str]]]] = []
    cur_sec_title = ""
    cur_sec_items: list[tuple[str, str, list[str], str]] = []
    cur_sub_id = None
    cur_sub_label = ""
    cur_sub_hex: list[str] = []

    def flush_sub():
        nonlocal cur_sub_id, cur_sub_label, cur_sub_hex
        if cur_sub_id and cur_sub_hex:
            cur_sec_items.append((cur_sub_id, cur_sub_label, list(dict.fromkeys(cur_sub_hex)), "line"))
        cur_sub_id, cur_sub_label, cur_sub_hex = None, "", []

    def flush_sec():
        flush_sub()
        if cur_sec_title and cur_sec_items:
            sections.append((cur_sec_title, list(cur_sec_items)))
        cur_sec_items.clear()

    in_yaml = False
    yaml_name = None
    yaml_hex: list[str] = []

    for raw in md_text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            if in_yaml and yaml_name and yaml_hex:
                cur_sec_items.append((yaml_name, "自定义色板", list(dict.fromkeys(yaml_hex)), "line"))
            in_yaml = not in_yaml
            yaml_name, yaml_hex = None, []
            continue

        if in_yaml:
            if not line or line.startswith("#"):
                continue
            if line.endswith(":") and not HEX_RE.search(line):
                if yaml_name and yaml_hex:
                    cur_sec_items.append((yaml_name, "自定义色板", list(dict.fromkeys(yaml_hex)), "line"))
                yaml_name = line[:-1].strip()
                yaml_hex = []
            else:
                yaml_hex.extend(HEX_RE.findall(line))
            continue

        if line.startswith("## "):
            flush_sec()
            title = line[3:].strip()
            if title.startswith(("1.", "2.", "3.", "4.", "6.")):
                cur_sec_title = title
            else:
                cur_sec_title = ""
            continue

        if not cur_sec_title:
            continue

        if line.startswith("### "):
            flush_sub()
            m = re.match(r"###\s+`([^`]+)`\s*[—\-–]?\s*(.*)", line)
            if m:
                cur_sub_id, cur_sub_label = m.group(1), m.group(2).strip()
            continue

        # Table rows with named palettes (Sections 2 & 4)
        if line.startswith("| `"):
            cols = [c.strip() for c in line.strip("|").split("|")]
            m = re.match(r"`([^`]+)`", cols[0])
            hexes = HEX_RE.findall(line)
            if m and hexes:
                pid = m.group(1)
                sub = cols[1] if len(cols) > 1 and not HEX_RE.search(cols[1]) else ""
                kind = "grad" if pid.startswith("grad-") else "dual"
                cur_sec_items.append((pid, sub, list(dict.fromkeys(hexes)), kind))
            continue

        # Bullet list with named palettes (Section 3 XPS)
        m_b = re.match(r"-\s+\*\*`([^`]+)`(?:（([^）]+)）)?\*\*", line)
        if m_b:
            hexes = HEX_RE.findall(line)
            if hexes:
                cur_sec_items.append((m_b.group(1), m_b.group(2) or "半透明填充", list(dict.fromkeys(hexes)), "fill"))
            continue

        if cur_sub_id:
            cur_sub_hex.extend(HEX_RE.findall(line))

    flush_sec()
    return sections


def render_card(sections, out_path: Path):
    W = 1480
    pad_x = 44
    row_h = 84
    sec_h = 46
    header_h = 86
    footer_h = 44

    total_h = header_h + footer_h
    for _, items in sections:
        total_h += sec_h + len(items) * row_h + 18

    img = Image.new("RGB", (W, total_h), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    f_title = load_cjk_font(28, bold=True)
    f_sub = load_cjk_font(15, bold=False)
    f_sec = load_cjk_font(19, bold=True)
    f_id = load_font(18, bold=True)
    f_desc = load_cjk_font(14, bold=False)
    f_hex = load_font(13, bold=False)

    # Header
    draw.rectangle([0, 0, W, header_h], fill=(247, 249, 252))
    draw.line([0, header_h, W, header_h], fill=(220, 226, 234), width=2)
    draw.text((pad_x, 18), "Origin 化学顶刊配色色卡（Color Palette Swatches）", fill=(20, 30, 45), font=f_title)
    draw.text((pad_x, 55), "画图前可直接报色板名（如 acs-deep / grad-teal / morandi-chem），或回复「自动」由模型按数据类型选择", fill=(90, 100, 115), font=f_sub)

    y = header_h + 16
    label_col_w = 340
    swatch_start_x = pad_x + label_col_w

    for sec_title, items in sections:
        draw.rectangle([pad_x, y + 6, pad_x + 6, y + 32], fill=(15, 77, 146))
        draw.text((pad_x + 16, y + 7), sec_title, fill=(25, 35, 50), font=f_sec)
        y += sec_h

        for idx, (pid, desc, hexes, kind) in enumerate(items):
            if idx % 2 == 1:
                draw.rectangle([pad_x, y, W - pad_x, y + row_h - 6], fill=(250, 251, 253))
            draw.text((pad_x + 12, y + 14), pid, fill=(15, 30, 55), font=f_id)
            if desc:
                clean_desc = desc.replace("↔", "-")
                short_desc = clean_desc if len(clean_desc) <= 30 else clean_desc[:29] + "…"
                draw.text((pad_x + 12, y + 42), short_desc, fill=(105, 115, 128), font=f_desc)

            n = len(hexes)
            avail_w = W - pad_x - swatch_start_x - 16
            gap = 12
            sw_w = min(116, max(76, (avail_w - gap * max(0, n - 1)) // max(1, n)))
            sw_h = 38

            for j, hx in enumerate(hexes):
                x0 = swatch_start_x + j * (sw_w + gap)
                y0 = y + 8
                rgb = hex_to_rgb(hx)
                if kind == "fill":
                    fill_rgb = blend_white(rgb, 0.55)
                    draw.rounded_rectangle([x0, y0, x0 + sw_w, y0 + sw_h], radius=6, fill=fill_rgb, outline=rgb, width=2)
                else:
                    draw.rounded_rectangle([x0, y0, x0 + sw_w, y0 + sw_h], radius=6, fill=rgb, outline=(210, 215, 222), width=1)
                    # Draw a crisp 2.5px simulated curve preview bar underneath on pure white
                    draw.line([x0 + 6, y0 + sw_h + 10, x0 + sw_w - 6, y0 + sw_h + 10], fill=rgb, width=3)

                hx_txt = hx.upper()
                tw = draw.textlength(hx_txt, font=f_hex)
                draw.text((x0 + (sw_w - tw) / 2, y0 + sw_h + 16), hx_txt, fill=(65, 75, 90), font=f_hex)

            y += row_h
        y += 12

    draw.text((pad_x, total_h - 30),
              "注：色块下方横线为白底曲线实测观感；XPS 分峰色块按 45% 透明度预览。修改 color-palettes.md 后运行 scripts/render_palette_card.py 即可更新本图。",
              fill=(115, 125, 138), font=f_desc)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"Saved swatch card: {out_path} ({W}x{total_h} px, {sum(len(v) for _, v in sections)} palettes)")


if __name__ == "__main__":
    text = MD_PATH.read_text(encoding="utf-8")
    secs = parse_palettes(text)
    render_card(secs, OUT_PATH)

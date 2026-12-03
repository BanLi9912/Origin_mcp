"""Local stdio MCP for OriginLab Origin on Windows. All COM calls run on one thread."""
import csv
import math
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import date, time
from pathlib import Path
from typing import Literal

import originpro as op
import win32gui
import win32process
from mcp.server.fastmcp import FastMCP
from openpyxl import load_workbook
import xlrd

mcp = FastMCP("origin")
mode = None
private_visible = False
Cell = float | int | str | bool | None
Role = Literal["X", "Y", "Z", "E", "M", "L", "N"]


def current():
    if mode is None:
        raise ValueError("Call connect_origin or new_project first.")


def worksheet(ref):
    current()
    sheet = op.find_sheet("w", ref) if ref else None
    if sheet is None:
        raise ValueError(f"Worksheet not found: {ref!r}")
    return sheet


def graph_page(name):
    current()
    page = op.find_graph(name) if name else None
    if page is None:
        raise ValueError(f"Graph not found: {name!r}")
    return page


def connection_info():
    return dict(mode=mode, version=op.lt_float("@V"), install_dir=op.path("e"),
                project_name=op.get_lt_str("%G"), project_dir=op.path("p"),
                workbooks=[b.name for b in op.pages("w")],
                graphs=[g.name for g in op.pages("g")])


@mcp.tool()
def origin_status() -> dict:
    """List visible Origin windows without launching Origin. Include project contents if connected."""
    windows = []
    def visit(hwnd, _):
        try:
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if re.search(r" - Origin(?:Pro)? \d{4}", title):
                    windows.append(dict(pid=win32process.GetWindowThreadProcessId(hwnd)[1], title=title))
        except Exception:
            pass
        return True
    try:
        win32gui.EnumWindows(visit, None)
    except Exception:
        pass
    return dict(windows=windows, connection=connection_info() if mode else None)


@mcp.tool()
def connect_origin(connection: Literal["single", "attach", "private"] = "single",
                   visible: bool = True, force_new_instance: bool = False) -> dict:
    """Connect to Origin using a single shared instance by default (OriginExt.ApplicationSI) so Origin windows never pile up.
    Passing connection='private' also reuses the single instance unless force_new_instance=True (or ORIGIN_MCP_DIAGNOSTIC=1)."""
    global mode, private_visible
    want_isolated = (
        connection == "private"
        and (force_new_instance or os.environ.get("ORIGIN_MCP_DIAGNOSTIC") == "1")
    )
    target_mode = "private" if want_isolated else "single"
    if mode is not None:
        if mode == target_mode or not want_isolated:
            if visible:
                op.set_show(True)
            elif mode == "private":
                private_visible = False
                op.set_show(False)
            return connection_info()
        raise ValueError("Use close_origin or release_origin before switching to an isolated private instance.")
    if target_mode == "single":
        op.attach()
    version = op.lt_float("@V")
    if not math.isfinite(version) or version <= 0:
        op.detach()
        raise RuntimeError("Origin did not return its version.")
    mode = target_mode
    private_visible = visible
    op.set_show(visible)
    return connection_info()


@mcp.tool()
def release_origin(close: bool = False) -> str:
    """Release automation. In single-instance mode keeps the one Origin window visible for reuse (unless close=True); in isolated private mode exits unless close=False with visible=True."""
    global mode, private_visible
    if mode:
        if close:
            op.exit()
            mode = None
            private_visible = False
            return "Closed"
        op.set_show(True)
        op.detach()
        mode = None
        private_visible = False
    return "Released"


@mcp.tool()
def close_origin() -> str:
    """Exit the connected Origin instance cleanly so no Origin processes remain running."""
    global mode, private_visible
    if mode:
        op.exit()
        mode = None
        private_visible = False
        return "Closed Origin instance."
    return "No Origin connection active."


@mcp.tool()
def new_project(visible: bool = True) -> dict:
    """Start a fresh empty project inside the single Origin instance (reuses existing Origin via op.new(), never spawns extra windows)."""
    global mode, private_visible
    if mode is not None:
        op.new()
        private_visible = visible
        op.set_show(visible)
        return connection_info()
    conn = "private" if os.environ.get("ORIGIN_MCP_DIAGNOSTIC") == "1" else "single"
    info = connect_origin(conn, visible=visible)
    # If we attached to an existing Origin window that already holds books/graphs, clear into a fresh project.
    if info["workbooks"] or info["graphs"]:
        op.new()
        info = connection_info()
    return info


@mcp.tool()
def new_workbook(name: str = "") -> dict:
    """Create a workbook and return its short name and explicit first-sheet reference."""
    current()
    book = op.new_book("w", lname=name)
    return dict(workbook=book.name, sheet=book[0].lt_range())


def write_rows(ref, rows, headers):
    sheet = worksheet(ref)
    if sheet.rows > 0:
        raise ValueError("Destination contains data. Use a new workbook for import.")
    if not rows or not rows[0]:
        raise ValueError("Supply a nonempty rectangular table.")
    n = len(rows[0])
    if any(len(row) != n for row in rows) or (headers is not None and len(headers) != n):
        raise ValueError("Header and row widths must match.")
    sheet.cols = max(sheet.cols, n)
    # Mixed numeric/text columns retain cell types. Empty cells are left empty.
    for j in range(n):
        col = [row[j] for row in rows]
        start = 0
        while start < len(col):
            end = start
            while end < len(col) and col[end] is not None:
                end += 1
            if end > start:
                sheet.from_list(j, col[start:end], start=start)
            start = end + 1
    if headers:
        sheet.set_labels(headers)
    return dict(sheet=sheet.lt_range(), input_rows=len(rows), columns=n, origin_rows=sheet.rows)


@mcp.tool()
def import_array(sheet: str, rows: list[list[Cell]], headers: list[str] | None = None) -> dict:
    """Import a rectangular row-major array into an empty worksheet."""
    return write_rows(sheet, rows, headers)


def csv_value(value):
    if value == "":
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else value
    except ValueError:
        return value


@mcp.tool()
def import_file(sheet: str, path: str, header: bool = True, excel_sheet: str | None = None,
                encoding: str = "utf-8-sig", delimiter: str = ",", skip_rows: int = 0) -> dict:
    """Import CSV, TXT, DAT, TSV, XY, XLSX, XLSM or XLS into an empty worksheet. Use skip_rows to skip instrument headers, and delimiter='whitespace' for space/tab-separated spectra."""
    file = Path(path).expanduser().resolve(strict=True)
    ext = file.suffix.lower()
    if skip_rows < 0:
        raise ValueError("skip_rows must be non-negative.")
    if ext in (".csv", ".txt", ".dat", ".tsv", ".xy"):
        with file.open(encoding=encoding, errors="replace", newline="") as stream:
            lines = stream.read().splitlines()[skip_rows:]
        if delimiter == "whitespace":
            rows = [line.strip().split() for line in lines if line.strip()]
        else:
            sep = "\t" if ext == ".tsv" and delimiter == "," else delimiter
            rows = [r for r in csv.reader(lines, delimiter=sep) if any(c.strip() for c in r)]
    elif ext in (".xlsx", ".xlsm"):
        book = load_workbook(file, read_only=True, data_only=True)
        try:
            tab = book[excel_sheet] if excel_sheet else book.worksheets[0]
            rows = [[v.isoformat() if isinstance(v, (date, time)) else v for v in row]
                    for row in tab.values][skip_rows:]
        finally:
            book.close()
    elif ext == ".xls":
        with xlrd.open_workbook(str(file), on_demand=True) as book:
            tab = book.sheet_by_name(excel_sheet) if excel_sheet else book.sheet_by_index(0)
            rows = [tab.row_values(i) for i in range(skip_rows, tab.nrows)]
    else:
        raise ValueError("Supported extensions: .csv, .txt, .dat, .tsv, .xy, .xlsx, .xlsm, .xls")
    names = [str(v).strip() if v is not None else "" for v in rows.pop(0)] if header and rows else None
    if ext in (".csv", ".txt", ".dat", ".tsv", ".xy"):
        rows = [[csv_value(v.strip()) for v in row] for row in rows if row]
    return write_rows(sheet, rows, names)


@mcp.tool()
def set_column(sheet: str, column: int, name: str | None = None, role: Role | None = None,
               data_format: Literal["numeric", "text", "mixed"] | None = None) -> dict:
    """Set long name, plot designation and optional data format (converts values). Columns are 1-based. E=Y error, M=X error, L=label, N=none."""
    ws = worksheet(sheet)
    if not 1 <= column <= ws.cols:
        raise ValueError("Column outside worksheet.")
    i = column - 1
    if name is not None:
        ws.set_label(i, name)
    if role:
        ws.cols_axis(role, i, i)
    if data_format:
        ws.obj[i].SetDataFormat({"numeric":op.po.DF_DOUBLE, "text":op.po.DF_TEXT,
                                 "mixed":op.po.DF_TEXT_NUMERIC}[data_format])
    return dict(column=column, name=ws.get_label(i), designation=ws.obj[i].GetType(),
                data_format=ws.obj[i].GetDataFormat())


@mcp.tool()
def inspect_sheet(sheet: str, start_row: int = 1, count: int = 20) -> dict:
    """Read Origin worksheet metadata and cells, starting at a 1-based row."""
    ws = worksheet(sheet)
    if start_row < 1 or count < 1:
        raise ValueError("Positive start_row and count required.")
    end = min(ws.rows, start_row - 1 + count)
    # External OriginExt GetData returns the rectangular block column-first.
    rows = zip(*ws.to_list2(start_row - 1, end - 1)) if end >= start_row else []
    return dict(rows=ws.rows, headers=ws.get_labels(),
                designations=[ws.obj[i].GetType() for i in range(ws.cols)],
                data=[[None if isinstance(v, float) and not math.isfinite(v) else v for v in row] for row in rows])


PLOT_TYPES = {
    "scatter": "s",
    "line": "l",
    "linesymbol": "y",
    "column": "c",
    "bar": "b",
    "area": "a",
    "dropline": "d",
    "auto": "?",
}
PlotKind = Literal["scatter", "line", "linesymbol", "column", "bar", "area", "dropline", "auto"]
LINE_STYLES = {"solid": 0, "dash": 1, "dot": 2, "dashdot": 3, "shortdash": 5}
SYMBOL_INTERIORS = {
    "solid": 0, "open": 1, "dot": 2,
    "half_up": 8, "half_down": 9, "half_left": 10, "half_right": 11,
}
AXIS_SCALES = {"linear": 1, "log10": 2, "reciprocal": 5, "ln": 8}
TICK_DIRECTIONS = {"none": 0, "in": 1, "out": 2, "both": 3}
LAYER_TYPES = {"righty": 2, "topx": 3, "linked": 0, "inset": 4}


def graph_layer(graph: str, layer: int = 1):
    page = graph_page(graph)
    if layer < 1 or layer > len(page):
        raise ValueError(f"Layer {layer} outside graph {graph} (1..{len(page)}).")
    return page, page[layer - 1]


def hex_to_origin_rgb(color: str) -> int:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Use #RRGGBB.")
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    return op.ocolor((r, g, b))


@mcp.tool()
def create_graph(sheet: str, x: int = 1, y: int = 2,
                 kind: PlotKind = "line", name: str = "",
                 template: str = "", yerr: int | None = None, xerr: int | None = None) -> dict:
    """Plot 1-based X and Y columns (defaults to 'line' for chemistry spectra/CV; pass 'scatter', 'linesymbol', 'column', 'bar', 'area', or 'dropline' as needed) in a new graph."""
    ws = worksheet(sheet)
    if not (1 <= x <= ws.cols and 1 <= y <= ws.cols and ws.rows):
        raise ValueError("Select populated X and Y columns.")
    if yerr is not None and not (1 <= yerr <= ws.cols):
        raise ValueError("yerr column outside worksheet.")
    if xerr is not None and not (1 <= xerr <= ws.cols):
        raise ValueError("xerr column outside worksheet.")
    page = op.new_graph(lname=name, template=template) if template else op.new_graph(lname=name)
    if page is None:
        raise RuntimeError(f"Origin failed to create graph (template={template!r}).")
    layer = page[0]
    kw = dict(colx=x - 1, coly=y - 1, type=PLOT_TYPES[kind])
    if yerr is not None:
        kw["colyerr"] = yerr - 1
    if xerr is not None:
        kw["colxerr"] = xerr - 1
    if not layer.add_plot(ws, **kw):
        raise RuntimeError("Origin failed to add the plot.")
    layer.rescale()
    return dict(graph=page.name, layer=1, plots=len(layer.plot_list()))


@mcp.tool()
def add_plot(graph: str, sheet: str, x: int = 1, y: int = 2, layer: int = 1,
             kind: PlotKind = "line", yerr: int | None = None, xerr: int | None = None,
             rescale: bool = True) -> dict:
    """Add an additional data series (with optional error bars) to an existing graph layer."""
    ws = worksheet(sheet)
    _, ly = graph_layer(graph, layer)
    if not (1 <= x <= ws.cols and 1 <= y <= ws.cols and ws.rows):
        raise ValueError("Select populated X and Y columns.")
    if yerr is not None and not (1 <= yerr <= ws.cols):
        raise ValueError("yerr column outside worksheet.")
    if xerr is not None and not (1 <= xerr <= ws.cols):
        raise ValueError("xerr column outside worksheet.")
    kw = dict(colx=x - 1, coly=y - 1, type=PLOT_TYPES[kind])
    if yerr is not None:
        kw["colyerr"] = yerr - 1
    if xerr is not None:
        kw["colxerr"] = xerr - 1
    if not ly.add_plot(ws, **kw):
        raise RuntimeError("Origin failed to add the plot.")
    if rescale:
        ly.rescale()
    return dict(graph=graph, layer=layer, plots=len(ly.plot_list()))


@mcp.tool()
def add_layer(graph: str, kind: Literal["righty", "topx", "linked", "inset"] = "righty") -> dict:
    """Add a new layer to a graph (e.g., righty for dual-Y catalysis/spectroscopy plots)."""
    page = graph_page(graph)
    ly = page.add_layer(LAYER_TYPES[kind])
    if ly is None:
        raise RuntimeError(f"Origin failed to add layer {kind!r}.")
    return dict(graph=graph, layer=len(page), kind=kind)


def page_size_mm(page) -> tuple[float, float]:
    units = page.obj.GetUnits()
    w, h = float(page.obj.GetWidth()), float(page.obj.GetHeight())
    if units == 0:  # inch
        return round(w * 25.4, 2), round(h * 25.4, 2)
    if units == 1:  # cm
        return round(w * 10.0, 2), round(h * 10.0, 2)
    if units == 2:  # mm
        return round(w, 2), round(h, 2)
    return round(op.lt_float("page.width") * 25.4 / 600, 2), round(op.lt_float("page.height") * 25.4 / 600, 2)


@mcp.tool()
def set_page_size(graph: str, width_mm: float, height_mm: float, auto_layout: bool = True) -> dict:
    """Set exact graph physical page size in millimeters (e.g. 89x66 single column, 183x120 double column).
    Uses Origin COM SetWidth/SetHeight (no aspect-ratio lock, +/-0.3 mm accuracy) and optionally adjusts layer margins and frame thickness so axis titles stay inside the page."""
    if width_mm <= 10 or height_mm <= 10:
        raise ValueError("Physical width_mm and height_mm must exceed 10 mm.")
    page = graph_page(graph)
    page.activate()
    # COM SetUnits(0=inch) + SetWidth/SetHeight avoids Origin's LabTalk aspect-ratio lock.
    page.obj.SetUnits(0)
    page.obj.SetWidth(width_mm / 25.4)
    page.obj.SetHeight(height_mm / 25.4)
    op.lt_exec("doc -uw;")
    if auto_layout and len(page) == 1:
        ly = page[0]
        ly.activate()
        if width_mm <= 115:
            left, top, lw, lh = 19.0, 6.0, 75.0, 71.0
            thick, tlen = 0.75, 3.5
        else:
            left, top, lw, lh = 13.0, 6.0, 82.0, 74.0
            thick, tlen = 0.85, 4.0
        ly.lt_exec(
            f"layer.unit=1;layer.left={left};layer.top={top};layer.width={lw};layer.height={lh};"
            f"layer.x.thickness={thick};layer.y.thickness={thick};"
            f"layer.x2.thickness={thick};layer.y2.thickness={thick};"
            f"layer.x.tickLength={tlen};layer.y.tickLength={tlen};"
        )
    return dict(graph=graph, width_mm=round(width_mm, 2), height_mm=round(height_mm, 2), auto_layout=auto_layout)


@mcp.tool()
def set_layer_layout(graph: str, layer: int = 1, left: float | None = None, top: float | None = None,
                     width: float | None = None, height: float | None = None) -> dict:
    """Set a graph layer's position and size in percentage of page (0-100) to prevent axis title clipping or build multi-panel layouts."""
    page, ly = graph_layer(graph, layer)
    page.activate()
    ly.activate()
    cmds = ["layer.unit=1;"]
    for name, val in (("left", left), ("top", top), ("width", width), ("height", height)):
        if val is not None:
            if not (0 <= val <= 100):
                raise ValueError(f"{name} must be between 0 and 100 (% of page).")
            cmds.append(f"layer.{name}={val};")
    ly.lt_exec("".join(cmds))
    return dict(graph=graph, layer=layer,
                left=op.lt_float("layer.left"), top=op.lt_float("layer.top"),
                width=op.lt_float("layer.width"), height=op.lt_float("layer.height"))


@mcp.tool()
def set_axis(graph: str, axis: Literal["x", "y"], title: str | None = None,
             minimum: float | None = None, maximum: float | None = None, step: float | None = None,
             layer: int = 1, scale: Literal["linear", "log10", "ln", "reciprocal"] | None = None,
             reverse: bool | None = None, show_ticks: bool | None = None,
             show_labels: bool | None = None,
             tick_direction: Literal["none", "in", "out", "both"] | None = None,
             minor_ticks: int | None = None, show_opposite: bool | None = None) -> dict:
    """Set axis title, limits, scale, direction (e.g. reverse=True for XPS/FTIR), ticks, and opposite box frame."""
    _, ly = graph_layer(graph, layer)
    ax = ly.axis(axis)
    if step is not None and step <= 0:
        raise ValueError("Major tick step must be positive.")
    if not reverse and minimum is not None and maximum is not None and minimum >= maximum:
        raise ValueError("Maximum must exceed minimum (set reverse=True for descending axes like XPS/FTIR).")
    if title is not None:
        lbl_name = {"x": "xb", "y": "yr" if layer == 2 else "yl"}[axis]
        lbl = ly.label(lbl_name)
        if lbl is not None:
            lbl.text = title
        else:
            ax.title = title
    if scale is not None:
        ax.scale = AXIS_SCALES[scale]
    if reverse:
        cur_from, cur_to, _ = ax.limits
        lo = minimum if minimum is not None else min(cur_from, cur_to)
        hi = maximum if maximum is not None else max(cur_from, cur_to)
        ax.set_limits(hi, lo, step)
    elif any(v is not None for v in (minimum, maximum, step)):
        ax.set_limits(minimum, maximum, step)
    cmds = []
    if show_labels is not None:
        cmds.append(f"layer.{axis}.label.show={1 if show_labels else 0};")
    if show_ticks is not None:
        if not show_ticks:
            cmds.append(f"layer.{axis}.majorTicks=0;layer.{axis}.minorTicks=0;")
    if tick_direction is not None:
        td = TICK_DIRECTIONS[tick_direction]
        cmds.append(f"layer.{axis}.majorTicks={td};layer.{axis}.minorTicks={td};")
    if minor_ticks is not None:
        if minor_ticks < 0:
            raise ValueError("minor_ticks must be non-negative.")
        cmds.append(f"layer.{axis}.incMinor={minor_ticks};")
    if show_opposite is not None:
        opp = f"{axis}2"
        cmds.append(f"layer.{opp}.showAxes={1 if show_opposite else 0};")
    if cmds:
        ly.lt_exec("".join(cmds))
    return dict(title=ax.title, limits=ax.limits, layer=layer)


@mcp.tool()
def style_graph(graph: str, plot: int = 1, font: str | None = None, font_size: float | None = None,
                color: str | None = None, line_width: float | None = None,
                symbol: int | None = None, symbol_size: float | None = None,
                layer: int = 1, title_font_size: float | None = None,
                tick_font_size: float | None = None,
                line_style: Literal["solid", "dash", "dot", "dashdot", "shortdash"] | None = None,
                symbol_interior: Literal["solid", "open", "dot", "half_up", "half_down", "half_left", "half_right"] | None = None,
                transparency: int | None = None, fill_area_color: str | None = None,
                fill_area_type: int | None = None) -> dict:
    """Style axis titles, tick labels, and one 1-based series (color, width, dash, symbol interior, transparency, XPS/area fill)."""
    _, ly = graph_layer(graph, layer)
    plots = ly.plot_list()
    if not 1 <= plot <= len(plots):
        raise ValueError("Plot index outside layer.")
    if color and not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Use #RRGGBB.")
    if font and not re.fullmatch(r"[\w .-]+", font):
        raise ValueError("Use a Windows font family name.")
    if any(v <= 0 for v in (font_size, title_font_size, tick_font_size, line_width, symbol_size) if v is not None):
        raise ValueError("Sizes must be positive.")
    if transparency is not None and not (0 <= transparency <= 100):
        raise ValueError("transparency must be between 0 and 100.")
    series = plots[plot - 1]
    if color:
        series.color = color
    if line_width is not None:
        series.set_cmd(f"-w {round(line_width * 500)}")
    if line_style is not None:
        series.set_cmd(f"-d {LINE_STYLES[line_style]}")
    if symbol is not None:
        series.symbol_kind = symbol
    if symbol_size is not None:
        series.symbol_size = symbol_size
    if symbol_interior is not None:
        series.symbol_interior = SYMBOL_INTERIORS[symbol_interior]
    if transparency is not None:
        series.transparency = transparency
    if fill_area_color is not None:
        c_idx = hex_to_origin_rgb(fill_area_color)
        series.set_fill_area(above=c_idx, type=fill_area_type if fill_area_type is not None else 1)
    t_size = title_font_size if title_font_size is not None else font_size
    tk_size = tick_font_size if tick_font_size is not None else font_size
    y_obj = "yr" if layer == 2 else "yl"
    for axis, obj in (("x", "xb"), ("y", y_obj)):
        if font:
            ly.lt_exec(f"{obj}.font=font({font});layer.{axis}.label.font=font({font});")
        if t_size is not None:
            ly.lt_exec(f"{obj}.fsize={t_size};")
        if tk_size is not None:
            ly.lt_exec(f"layer.{axis}.label.pt={tk_size};")
    return inspect_graph(graph, layer=layer)


@mcp.tool()
def configure_legend(graph: str, layer: int = 1, show: bool = True, frameless: bool = True,
                     font: str | None = None, font_size: float | None = None,
                     text: str | None = None) -> dict:
    """Show/hide legend, remove its border frame (frameless=True), and set font, size, or custom text."""
    page, ly = graph_layer(graph, layer)
    if font and not re.fullmatch(r"[\w .-]+", font):
        raise ValueError("Use a Windows font family name.")
    if font_size is not None and font_size <= 0:
        raise ValueError("font_size must be positive.")
    page.activate()
    ly.activate()
    cmds = [f"legend.show={1 if show else 0};"]
    if show:
        cmds.append(f"legend.background={0 if frameless else 1};")
        if font:
            cmds.append(f"legend.font=font({font});")
        if font_size is not None:
            cmds.append(f"legend.fsize={font_size};")
    ly.lt_exec("".join(cmds))
    if text is not None:
        lbl = ly.label("legend")
        if lbl is not None:
            lbl.text = text
    return dict(graph=graph, layer=layer, show=show, frameless=frameless)


@mcp.tool()
def add_annotation(graph: str, kind: Literal["text", "line", "arrow"] = "text", layer: int = 1,
                   text: str | None = None, x: float | None = None, y: float | None = None,
                   x2: float | None = None, y2: float | None = None,
                   font: str | None = None, font_size: float | None = None,
                   bold: bool = False, color: str | None = None,
                   line_width: float | None = None,
                   line_style: Literal["solid", "dash", "dot", "dashdot", "shortdash"] | None = None) -> dict:
    """Add a text label (supports Origin \\+(sup) \\-(sub) and Unicode), reference line, or arrow to a graph layer."""
    page, ly = graph_layer(graph, layer)
    page.activate()
    ly.activate()
    if kind == "text":
        if not text:
            raise ValueError("text is required when kind='text'.")
        lbl = ly.add_label(text, x, y)
        if font:
            if not re.fullmatch(r"[\w .-]+", font):
                raise ValueError("Use a Windows font family name.")
            lbl.set_int("font", op.lt_int(f"font({font})"))
        if font_size is not None:
            lbl.set_float("fsize", font_size)
        if bold:
            lbl.set_int("bold", 1)
        if color:
            lbl.set_int("color", hex_to_origin_rgb(color))
        return dict(graph=graph, layer=layer, kind="text", name=lbl.name, text=lbl.text)
    if None in (x, y, x2, y2):
        raise ValueError("x, y, x2, y2 are required for line/arrow annotations.")
    line = ly.add_line(x, y, x2, y2)
    if color:
        line.set_int("color", hex_to_origin_rgb(color))
    if line_width is not None:
        line.set_float("width", line_width)
    if line_style is not None:
        line.set_int("linetype", LINE_STYLES[line_style])
    if kind == "arrow":
        line.set_int("arrowendshape", 2)
    return dict(graph=graph, layer=layer, kind=kind, name=line.name)


@mcp.tool()
def inspect_graph(graph: str, layer: int = 1) -> dict:
    """Read page size, layer layout, axis titles, ranges, plot count and series style from the Origin graph."""
    page, ly = graph_layer(graph, layer)
    page.activate()
    ly.activate()
    w_mm, h_mm = page_size_mm(page)
    plots = [dict(dataset=p.obj.GetDatasetName(), color=p.color, symbol=p.symbol_kind, symbol_size=p.symbol_size)
             for p in ly.plot_list()]
    return dict(graph=graph, layer=layer, layer_count=len(page),
                page_width_mm=w_mm, page_height_mm=h_mm,
                layer_box_pct=dict(left=op.lt_float("layer.left"), top=op.lt_float("layer.top"),
                                   width=op.lt_float("layer.width"), height=op.lt_float("layer.height")),
                plots=plots, x_title=ly.axis("x").title, y_title=ly.axis("y").title,
                x_limits=ly.xlim, y_limits=ly.ylim,
                title_font_id=op.lt_int("xb.font"), title_size=op.lt_float("xb.fsize"),
                tick_font_id=op.lt_int("layer.x.label.font"), tick_size=op.lt_float("layer.x.label.pt"))


def new_path(path, extensions, overwrite: bool = False):
    p = Path(path).expanduser()
    if not p.is_absolute() or p.suffix.lower() not in extensions:
        raise ValueError(f"Supply an absolute path with extension in {sorted(extensions)}.")
    if p.exists() and not overwrite:
        raise FileExistsError(f"File already exists: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def reserve_save(path, overwrite: bool = False):
    # Coordinate concurrent MCP clients while allowing Origin to save to the real project path.
    lock = path.with_name(path.name + ".origin-mcp.lock")
    handle = lock.open("x")
    try:
        if path.exists() and not overwrite:
            raise FileExistsError(path)
        yield
    finally:
        handle.close()
        lock.unlink()


@mcp.tool()
def save_project(path: str, overwrite: bool = False) -> dict:
    """Save the connected project to an absolute .opju path. Refuses existing files unless overwrite=True."""
    current()
    target = new_path(path, {".opju"}, overwrite=overwrite)
    with reserve_save(target, overwrite=overwrite):
        if not op.save(str(target)) or not target.is_file() or not target.stat().st_size:
            raise OSError(f"Origin failed to save {target}")
    return dict(path=str(target), bytes=target.stat().st_size)


@mcp.tool()
def export_graph(graph: str, path: str, width: int | None = None, overwrite: bool = False) -> dict:
    """Export an Origin graph as PNG, TIFF, PDF, SVG or EPS. Width (px) applies only to raster formats (defaults to 1800 px); vector formats accept width=0 or omitted."""
    page = graph_page(graph)
    target = new_path(path, {".png", ".tif", ".tiff", ".pdf", ".svg", ".eps"}, overwrite=overwrite)
    ext = target.suffix.lower()
    is_raster = ext in (".tif", ".tiff", ".png")
    if is_raster:
        raster_w = 1800 if width is None else width
        if raster_w <= 0:
            raise ValueError("Raster width must be positive for PNG/TIFF exports.")
    else:
        if width is not None and width < 0:
            raise ValueError("width cannot be negative.")
        raster_w = 0
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / ("figure" + (".tif" if ext == ".tiff" else ext))
        page.activate()
        result = page.save_fig(str(staged), replace=False, width=raster_w)
        if not result or not staged.is_file() or not staged.stat().st_size:
            raise OSError(f"Origin failed to export {ext}")
        if overwrite:
            os.replace(staged, target)
        else:
            os.rename(staged, target)  # On Windows an existing target is never replaced.
    return dict(path=str(target), bytes=target.stat().st_size)


if __name__ == "__main__":
    try:
        mcp.run(transport="stdio")
    finally:
        if mode:
            if mode == "private" and (os.environ.get("ORIGIN_MCP_DIAGNOSTIC") == "1" or not private_visible):
                op.exit()
            else:
                release_origin()

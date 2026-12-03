"""End-to-end MCP stdio test. Creates a unique output folder on every run."""
import argparse
import asyncio
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, timedelta

from PIL import Image
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openpyxl import Workbook

BASE = Path(__file__).resolve().parent
ROWS = [[x, 2*x + 1] for x in range(6)]


async def run(out, temp):
    params = StdioServerParameters(command=sys.executable, args=[str(BASE / "origin_mcp_server.py")],
                                   env={**os.environ, "ORIGIN_MCP_DIAGNOSTIC":"1"})
    async with stdio_client(params) as streams, ClientSession(*streams, read_timeout_seconds=timedelta(seconds=150)) as session:
        init = await session.initialize()
        print("MCP", init.protocolVersion, flush=True)
        print("Tools", [t.name for t in (await session.list_tools()).tools], flush=True)
        async def call(name, /, **args):
            result = await session.call_tool(name, args)
            if result.isError:
                raise RuntimeError(f"{name}: {result.content}")
            data = result.structuredContent or json.loads(result.content[0].text)
            print(name, data, flush=True)
            return data

        await call("origin_status")
        await call("new_project", visible=False)
        book = await call("new_workbook", name="Calibration")
        sheet = book["sheet"]
        await call("import_array", sheet=sheet, rows=ROWS)
        for i, (name, role) in enumerate([("Time","X"), ("Signal","Y")], start=1):
            await call("set_column", sheet=sheet, column=i, name=name, role=role)
        got = await call("inspect_sheet", sheet=sheet)
        assert got["data"] == ROWS and got["headers"][:2] == ["Time","Signal"], got
        graph = (await call("create_graph", sheet=sheet, kind="linesymbol", name="Response"))["graph"]
        await call("set_axis", graph=graph, axis="x", title="Time (s)", minimum=0, maximum=5, step=1)
        await call("set_axis", graph=graph, axis="y", title="Signal (mV)", minimum=0, maximum=12, step=2)
        info = await call("style_graph", graph=graph, color="#176B87", font="Arial", font_size=18,
                          line_width=2, symbol=2, symbol_size=9)
        assert info["x_title"] == "Time (s)" and info["y_title"] == "Signal (mV)", info
        assert info["x_limits"] == [0,5,1] and info["y_limits"] == [0,12,2], info
        assert len(info["plots"]) == 1 and info["plots"][0]["color"] == [23,107,135], info
        await call("export_graph", graph=graph, path=str(out/"Calibration.png"), width=1400)
        with Image.open(out/"Calibration.png") as im:
            im.load()
            assert im.format=="PNG" and im.width==1400 and im.convert("L").getextrema()[0]<100
            print("PNG", im.size, flush=True)
        await call("save_project", path=str(out/"Calibration.opju"))
        for ext in ["tiff","pdf","svg","eps"]:
            file = temp / ("test."+ext)
            await call("export_graph", graph=graph, path=str(file))
            raw = file.read_bytes()
            if ext == "tiff":
                with Image.open(file) as im:
                    im.load()
                    assert im.format == "TIFF"
            elif ext == "pdf":
                assert raw.startswith(b"%PDF")
            elif ext == "eps":
                assert b"%!PS" in raw[:4096]
            else:
                assert b"<svg" in raw[:8192]
        csv_path = temp / "table.csv"
        csv_path.write_text("X,Y\n0,1\n1,3\n", encoding="utf-8-sig")
        excel = Workbook()
        for row in [["X","Y"], *ROWS[:2]]:
            excel.active.append(row)
        excel_path = temp / "table.xlsx"
        excel.save(excel_path)
        excel.close()
        for path, kind in [(csv_path, "scatter"), (excel_path, "line")]:
            target = (await call("new_workbook"))["sheet"]
            await call("import_file", sheet=target, path=str(path))
            assert (await call("inspect_sheet", sheet=target))["data"] == ROWS[:2]
            assert (await call("create_graph", sheet=target, kind=kind))["plots"] == 1
    # Use a second, dedicated automation instance to check what is actually on disk.
    # Two Origin 2027 behaviours make a naive assertion unreliable here:
    #   * op.open() returns False even when the project opens and reads correctly;
    #   * a readonly open exposes no worksheet data (rows=0, to_list=[]).
    # So verify a writable copy and assert on the data itself, not on the return value.
    # The copy also sidesteps the stdio server's private Origin still holding the file.
    import originpro as op
    try:
        project = str(out/"Calibration.opju")
        verify = temp/"reopen-check.opju"
        for attempt in range(15):
            shutil.copy2(project, verify)
            op.open(str(verify), readonly=False)
            ws = op.find_sheet("w", sheet)
            if ws is not None and ws.rows == len(ROWS):
                break
            op.exit()
            time.sleep(2)
        else:
            raise AssertionError(f"Independent reopen never exposed data: {project}")
        ws = op.find_sheet("w", sheet)
        assert list(zip(ws.to_list(0), ws.to_list(1))) == [tuple(r) for r in ROWS]
        assert ws.obj[0].GetType() == op.po.COLTYPE_X and ws.obj[1].GetType() == op.po.COLTYPE_Y
        layer = op.find_graph(graph)[0]
        plots = layer.plot_list()
        assert len(plots) == 1 and plots[0].obj.GetDatasetName() == ws.obj[1].GetDatasetName()
        assert layer.axis("x").title == "Time (s)" and layer.axis("y").title == "Signal (mV)"
        assert list(layer.xlim) == [0,5,1] and list(layer.ylim) == [0,12,2]
        assert tuple(plots[0].color) == (23,107,135) and plots[0].symbol_size == 9
        assert plots[0].symbol_kind == 2
        layer.activate()
        assert op.lt_float("xb.fsize") == 18 and op.lt_int("xb.font") == op.lt_int("font(Arial)")
        layer.lt_exec(f"range mcpData={plots[0].lt_range()};get mcpData -w mcpWidth;")
        assert op.lt_float("mcpWidth") == 1000
        print("PASS: independently reopened OPJU; verified roles, cells, plot source, axes and style.", flush=True)
    finally:
        op.exit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output_parent", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args()
    output = args.output_parent.resolve() / ("Origin-MCP-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(output, Path(tmp)))
    print("Verified files:", output)

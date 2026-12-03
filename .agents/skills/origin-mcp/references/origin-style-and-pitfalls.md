# Origin 2027 样式参数、富文本语法与避坑手册

本手册记录在 **Windows + Origin 2027** + `originpro` 环境下实测验证过的参数换算、化学富文本写法与避坑要点。

---

## 1. 物理页面尺寸与字号/线宽映射（实测有效）

**踩坑警告（LabTalk 宽高比锁定）**：在 Origin 2027 中直接执行 LabTalk `page.width=...; page.height=...;` 会被默认宽高比锁定（`1.4105:1`），导致设置高度时反过来改写宽度（例如 `183×120` 跑偏成 `169×120`）；且只改纸张不调图层边距，会把 X/Y 轴标题推到页面之外！

**正确做法**：调用 MCP `set_page_size(graph, width_mm, height_mm, auto_layout=True)`：
- 内部走 COM 接口 `page.obj.SetUnits(0); page.obj.SetWidth(w/25.4); page.obj.SetHeight(h/25.4); doc -uw;`（实测 `60×45` 到 `183×120 mm` 全尺寸误差 **≤ 0.35 mm**，不受宽高比锁定影响）。
- `auto_layout=True` 自动把 `layer.unit=1`（页面百分比）设为适配小画布的边距（单栏 `left=19, top=6, width=75, height=71`），同时把轴框线宽调为 `0.75 pt`、刻度长度调为 `3.5 pt`，保证 X/Y 轴标题与负号刻度完全留在画布内。如需针对双 Y 轴微调右边距，再调 `set_layer_layout(...)`。

| 目标版面 | `width_mm × height_mm` | 轴标题字号 | 刻度字号 | 图例字号 | 曲线线宽 | 符号大小 | PNG 预览宽度 (600 dpi) |
|---|---|---|---|---|---|---|---|
| **Nature / ACS 单栏** | `89 × 66` | `8.0 pt` | `7.0 pt` | `6.5 pt` | `1.2 pt` | `4.0 pt` | `2100 px` |
| **1.5 栏 / 宽单图** | `130 × 85` | `8.5 pt` | `7.5 pt` | `7.0 pt` | `1.3 pt` | `4.5 pt` | `3000 px` |
| **双栏复合图** | `183 × 120` | `8.0 pt` | `7.0 pt` | `6.5 pt` | `1.1 pt` | `3.8 pt` | `4200 px` |

> **若沿用 Origin 默认大画布**（约 `272 × 193 mm`，即缩小约 `3×` 贴入单栏）：字号需同步放大约 `2.5–3×`（如标题 `21 pt`、刻度 `18 pt`、图例 `16 pt`、线宽 `3.6 pt`）。**强烈优先用真实物理尺寸画图**，这样 `audit_pdf_text.py` 测出的字号就是投稿最终真实字号。

---

## 2. Origin 化学富文本语法（禁止写 LaTeX `$...$`）

Origin 轴标题、图例、文本框**不解析 LaTeX**，必须使用 Origin 转义语法或标准 Unicode：

| 需求 | Origin 正确写法 | 渲染效果 |
|---|---|---|
| 上标 | `\+(...)` 如 `mV s\+(-1)`、`Rh\+(4+)`、`cm\+(-2)` | mV s⁻¹, Rh⁴⁺, cm⁻² |
| 下标 | `\-(...)` 如 `H\-(2)O`、`TiO\-(2)`、`E\-(a)`、`O\-(v)` | H₂O, TiO₂, Eₐ, Oᵥ |
| 斜体 | `\i(...)` 如 `\i(E)\-(a)`、`\i(m)/\i(z)`、`\i(R)\+(2)` | *E*ₐ, *m*/*z*, *R*² |
| 粗体 | `\b(...)` 如 `\b(a)` | **a** |
| 微米/微安 | 直接传 Unicode `\u03bc`（`µ`），如 `Current (µA)` | Current (µA) |
| 摄氏度/埃 | Unicode `°C` (`\u00b0C`)、`Å` (`\u00c5`) | °C, Å |
| 负号 | Unicode `−` (`\u2212`) 或 ASCII `-` | −0.2 |
| 图例自动引用第 1 条曲线 | `\l(1) %(1)` | `[线型] 曲线1长名` |

---

## 3. 化学/材料顶刊语义色板

所有内置命名色板（分类对比、连续渐变、XPS 半透明填充、双 Y 轴配对、`mycolor.space` 筛选规则及用户自定义色板）已独立维护在 [color-palettes.md](color-palettes.md)，选色与调色请直接查阅该文件。

---

## 4. Origin 符号索引速查（`symbol` 与 `symbol_interior`）

| `symbol` 值 | 形状 | 常用搭配 |
|---|---|---|
| `1` | 正方形 □ | 催化活性 / 产率 |
| `2` | 圆形 ○ | 通用散点 / XPS 原始点（配 `symbol_interior="open"`） |
| `3` | 上三角 △ | 对比体系 |
| `4` | 下三角 ▽ | 对比体系 |
| `5` | 菱形 ◇ | 特殊条件点 |
| `6` | 星形/叉号 | 辅助标记 |

`symbol_interior` 可选：`solid`（实心）、`open`（空心）、`dot`（中心点）、`half_up` / `half_down` / `half_left` / `half_right`（半实心，催化双组分图常用）。

---

## 5. Origin 2027 实测避坑清单

1. **连续曲线 vs 散点**：`create_graph` 默认已是 `kind="line"`；若误把上千个密集点（CV/光谱）画成 `kind="scatter"`，默认 9 pt 实心方块会重叠成一条极粗的色带。
2. **单实例复用（不堆积窗口）**：`connect_origin()` / `new_project()` 默认走 `OriginExt.ApplicationSI` 单实例模式，反复连接/释放始终复用同一实例；调用前注意检查 `origin_status()` 防止覆盖用户未保存工程。
3. **修改 MCP 后须重启 MCP Server 进程**：已启动的 stdio MCP 进程在内存中缓存旧代码，修改 `origin_mcp_server.py` 后必须重启 MCP 客户端连接才会生效。
4. **图例去边框**：`legend.frame=0` 在 Origin 2027 返回 `nan` 无效；**必须用 `legend.background=0`**（已封装在 `configure_legend(..., frameless=True)`）。
5. **上/右边框开关**：`layer.x.showAxes=1` 只控制底轴；控制上/右轴框线必须用 **`layer.x2.showAxes` 和 `layer.y2.showAxes`**（已封装在 `set_axis(..., show_opposite=...)`）。
6. **PDF 导出中的 Type3 字体与 Unicode 限制**：Origin 2027 的 PDF 导出对水平纯 ASCII 字符使用 `TrueType WinAnsiEncoding`，但对旋转 90° 的 Y 轴标题及 Unicode 符号（`µ`, `⁻¹`, `−`）会写入无 `/ToUnicode` 映射的 `Type3` 字体（视觉印刷无损，但 `pymupdf.get_text()` 提取为控制字符）。需要 Illustrator 直接编辑文字时，**务必同步导出 `.svg`（保留完整 UTF-8 `<text>`）与 `.opju`**。
7. **线宽单位**：LabTalk `set -w` 的单位是 **`pt × 500`**（例如 `1.2 pt` 对应 `-w 600`；已封装在 `style_graph(..., line_width=1.2)`）。
8. **重新打开 `.opju` 验证**：`op.open()` 返回 `False` 不代表打开失败；且 `readonly=True` 读不到工作表数据，独立验证必须拷一份临时副本并以 `readonly=False` 打开。
9. **反转坐标轴**：设置 XPS/FTIR 降序 X 轴时，直接用 `set_axis(..., reverse=True, minimum=452, maximum=466)`，工具会自动把 `sfrom=466, sto=452` 写入 Origin。

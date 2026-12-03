---
name: origin-mcp
description: >-
  使用 Origin（通过 Origin MCP 服务器或 originpro）绘制化学、催化、电化学与材料表征领域的顶刊级科研图表
  （适用 JACS / ACS Catalysis / Angewandte Chemie / Nature Catalysis / Nature Communications / AM 等）。
  当用户需要科研绘图、论文配图、Origin 出图、处理电化学（CV/LSV/EIS/光电流）或光谱表征（XPS/XRD/FTIR/UV-vis/质谱）
  数据并生成投稿级矢量图与 .opju 工程文件时激活。
---

# Origin 化学顶刊绘图 Skill

本 Skill 指导 Agent 通过本机 **Origin MCP**（或 `originpro` 脚本）将原始实验/表征数据转化为符合化学顶刊规范的可编辑矢量图与 `.opju` 工程文件。

> **核心原则**：图表服务于化学科学结论，而不是堆砌装饰。所有样式规范遵循**化学/材料领域期刊惯例**（ACS / Wiley / Nature Portfolio），而非生信/计算机领域的默认模板。

---

## 按需加载参考文档（Progressive Disclosure）

不要一次性读完所有参考文档，按当前任务阶段按需打开：

| 文件 | 何时读取 |
|---|---|
| [references/chemistry-journal-specs.md](references/chemistry-journal-specs.md) | 确定目标期刊栏宽、物理尺寸、字号/线宽、单位与化学符号排版规范时 |
| [references/color-palettes.md](references/color-palettes.md) | 选择或调整曲线/柱状/梯度/XPS 配色，或接纳用户提供的 `mycolor.space` / 自定义色号时 |
| [references/chemistry-chart-recipes.md](references/chemistry-chart-recipes.md) | 绘制具体化学图型（CV/LSV/EIS、双 Y 轴催化活性、XPS 堆叠分峰、XRD/DRIFTS、Arrhenius 拟合、分组柱状误差棒）时 |
| [references/origin-style-and-pitfalls.md](references/origin-style-and-pitfalls.md) | 设置 Origin 页面物理尺寸、字号、线宽、上下标/希腊字母，或遇到 Origin 2027 COM/LabTalk 行为异常时 |
| [references/qa-and-delivery-contract.md](references/qa-and-delivery-contract.md) | 导出后执行 PDF 字号/碰撞自动审计、视觉自检闭环与最终交付包验收时 |

---

## 5 步标准执行协议（SOP）

### 第 1 步：数据侦察与完整性门禁（Data Integrity）
1. **检查原始文件格式**：化学仪器导出文件常含多行元数据头（如 CHI 电化学工作站 `.txt`、XRD `.xy`、XPS `.txt`）。
   - 对于 CHI 电化学 `.txt`，优先使用 `scripts/parse_chi_ec.py` 解析元数据（扫速、参比电极、Segment 圈数）并输出干净 CSV。
   - 对于通用文本数据，可使用 MCP `import_file(..., skip_rows=N, delimiter=...)`。
2. **禁止静默删改数据**：
   - 如需单位换算（如 `A → µA` 或 `mA cm⁻²`）、截取特定扫描圈（如 CV 只取稳定圈 Segment 2–3）、平滑或基线扣除，**必须明确告知用户并在交付说明中记录换算规则与起止范围**。
   - 保留原始文件不变，绝不伪造数据点或误差棒。

### 第 2 步：立图契约与配色确认（Figure Contract — 先定逻辑与配色再画图）
动手调 Origin 前，先完成以下两件事：

1. **配色询问门禁（画图前必检）**：
   - 如果用户在当前请求或同任务上下文中**尚未指定配色**（也未说“直接画 / 自动配色”），且 [color-palettes.md](references/color-palettes.md) 第 6 节「用户自定义色板」未配置固定论文配色：
     - **先简短询问一次配色偏好**，同时给出视觉参考，避免只甩裸 `#RRGGBB` 让用户盲选：
       - 附上可视化色卡路径 [references/palette-swatches.png](references/palette-swatches.png)（在支持展示图片的客户端直接呈现或给可点击链接）；
       - 用直白中文概括与当前数据最匹配的前 3–4 个方案（如 *“① `acs-deep` 稳重深蓝+砖红（默认）、② `nature-npg` 珊瑚红+湖蓝+祖母青、③ `angew-modern` 青绿+天蓝+琥珀橙、④ `morandi-chem` 低饱和莫兰迪，或直接贴参考图 / `mycolor.space` 色号；回复「自动」则按数据类型自动选色”*）。
   - 如果用户已指定方案、贴了参考图/色号、说了“自动/直接画”，或同一会话前文已定好配色，**不再重复询问**，直接进入绘图；未指定时按数据类型自动识别（样品对比 → `acs-deep`，扫速/温度梯度 → `grad-blue`，XPS 分峰 → `xps-classic`，双 Y 轴 → `dual-teal-orange`）。

2. **用 3–5 行文字确认图契约**：
   - **核心化学结论**：这张图要证明什么（如“修饰电极相比裸电极峰值电流提升 1.6 倍且保持扩散控制”）？
   - **目标期刊与栏宽**：默认按 **Nature / ACS 单栏（85–89 mm）** 或 **双栏（178–183 mm）** 设计（详见 [chemistry-journal-specs.md](references/chemistry-journal-specs.md)）。
   - **图型与学科惯例**：查 [chemistry-chart-recipes.md](references/chemistry-chart-recipes.md) 确定：
     - 框线风格：化学/催化/电化学默认**完整四边框**（`show_opposite=True`）；若为纯统计对比图或用户要求极简风，再关闭上/右边框。
     - 坐标轴方向：XPS 结合能（Binding Energy, eV）、FTIR/DRIFTS 波数（Wavenumber, cm⁻¹）**必须反转 X 轴**（`reverse=True`，大值在左、小值在右）。
     - 配色落定：按 [color-palettes.md](references/color-palettes.md) 落定每条曲线/柱/子峰的 `#RRGGBB`；若来自 `mycolor.space` 或参考图，须先过白底对比度（$L \le 0.58$）与色盲安全检查。

### 第 3 步：Origin 建图与样式精调
1. **单实例生命周期规则（从始至终操作同一个 Origin 实例）**：
   - 先查 `origin_status()`。`connect_origin()` 与 `new_project()` 默认使用**单实例模式（`single` / `OriginExt.ApplicationSI`）**，即使跨多次调用或 `release_origin()` 后重连，也只复用同一个 Origin 实例，不再堆积多个 Origin 进程。
   - **重要保护**：如果 `origin_status()` 查到用户桌面已打开自己的 `.opju` 工程且尚未保存，调用 `new_project()` 前应先提醒用户保存（或直接在当前工程里新建工作簿/图层，而不是清空当前工程）。
   - 任务结束后，按需调用 `release_origin()`（保留这唯一一个 Origin 窗口供用户手动微调）或 `close_origin()`（后台完全退出）。
2. **工具选择与防踩坑**：
   - 常规单图、多曲线、双 Y 轴、误差棒、面积填充、标注与物理页面设置，**优先直接调用 Origin MCP 工具**（`create_graph` / `add_plot` / `add_layer` / `set_page_size` / `set_layer_layout` / `set_axis` / `style_graph` / `configure_legend` / `add_annotation`）。
   - `create_graph` 已默认 `kind="line"`（适合 CV / LSV / 光谱等连续曲线）；画离散散点/拟合点或柱状图时显式传 `kind="scatter"` / `"linesymbol"` / `"column"`。
   - 若涉及极复杂的多面板不规则网格（如 7–9 面板复合图）或自定义 `.otpu` 模板批量套用，可编写可复现的 `originpro` 脚本并在 `finally` 中调用 `op.exit()`。
3. **必守物理排版铁律**（详见 [origin-style-and-pitfalls.md](references/origin-style-and-pitfalls.md)）：
   - 先用 `set_page_size(graph, width_mm, height_mm, auto_layout=True)` 锁定真实物理尺寸（基于 COM `SetWidth/SetHeight`，实测 ±0.3 mm 精度，并自动重设图层百分比边距、轴框粗细与刻度长度，防止 X/Y 轴标题跑出画布）；双 Y 轴或多图层再用 `set_layer_layout(...)` 微调。
   - 全局统一 **Arial**（或 Helvetica），最终导出 PDF 中所有可读文字 **≥ 5 pt**（推荐刻度 6.5–7 pt、轴标题 7.5–8 pt、图例 6.5–7 pt、面板标签 `a, b, c` 8 pt 粗体小写）。
   - 图例默认去边框（`configure_legend(..., frameless=True, font="Arial", font_size=6.5)`），绝不留 Origin 默认 18 pt 黑框大图例。
   - 上下标与符号必须使用 Origin 富文本（`\+(...)` / `\-(...)`）或标准 Unicode（`µ`, `°`, `⁻¹`, `²`），**严禁出现未渲染的 LaTeX `$...$`**。

### 第 4 步：导出与双轨 QA 闭环（不可跳过）
每次生成或修改图后，同时导出 **PDF + SVG（矢量可编辑文字备份）+ PNG（高分辨率预览，width=1800–2100 px）**（矢量格式调用 `export_graph` 时可不传 `width` 或传 `width=0`），并依次执行：
1. **自动化 PDF 审计**：运行 `scripts/audit_origin_pdf.py <figure.pdf> --target-width-mm <89|183>`，检查：
   - 物理页面尺寸是否落在目标栏宽 ±3 mm 内（不传 `--target-width-mm` 时也会拦截 > 188 mm 的默认大页）；
   - 字体与 Unicode 编码检查（实测 Origin 2027 导出的 PDF 对旋转 90° 或 Unicode 字符如 `µ`/`⁻¹` 会退化为无 `/ToUnicode` 的 Type3 字形——印刷矢量完全清晰，但若期刊/AI 需直接编辑文字，须同时交付 `.svg` 与 `.opju`）；
   - 最小字号是否 ≥ 5 pt（`audit_pdf_text.py`）；
   - 是否存在文字重叠或页面裁切（`audit_figure_collisions.py`）。
2. **视觉自检闭环（Visual QA）**：读取导出的 PNG 图像，逐项检查：
   - X/Y 轴标题和最左/最下刻度（如 `-10`、`-0.2`）全部完整在画布内、无裁切；
   - 曲线粗细正常（不是误画成散点色带），数据峰值留出 5–10% 呼吸留白；
   - 图例无边框、字号协调、不压数据线和图框；
   - 化学式上下标与单位括号规范、梯度最浅色清晰可见。
3. 发现任何 FAIL 或视觉瑕疵，立即调参并用 `overwrite=True` 重导并复检，直至通过。

### 第 5 步：标准交付与清理
1. 保存可继续精修的 Origin 工程：`save_project("<dir>/<name>.opju", overwrite=True)`。
2. 释放或退出连接：默认调用 `release_origin()` 释放自动化连接并保留这唯一一个 Origin 窗口（既防止误关用户原有工程，也方便用户直接微调）；仅当确认无用户未保存工程且需要完全后台退出时，再调用 `close_origin()`。
3. 向用户交付完整产物清单（详见 [qa-and-delivery-contract.md](references/qa-and-delivery-contract.md)）：
   - 矢量主图（`.pdf` + `.svg`）
   - 审稿/预览图（`.png` / `.tiff`）
   - Origin 工程文件（`.opju`，方便用户手动微调最后 10% 细节）
   - 数据处理说明 + 规范化 Figure Legend 草稿（含测试条件、参比电极、扫速/温度、误差棒定义）。

# 化学 / 催化 / 电化学 / 光谱 6 大高频图型菜谱

本菜谱对应化学与材料顶刊中最常见的 6 类核心图型，给出**视觉结构、化学惯例与 Origin MCP 落地参数**。

---

## 图型 1：电化学曲线（CV / LSV / 瞬态光电流 / EIS）

- **典型数据**：CHI / Autolab / BioLogic 导出的 `.txt`/`.csv`（如循环伏安 CV、极化曲线 LSV、*i–t* 光电流响应）。
- **化学惯例**：
  - **四边框**（`show_opposite=True`），主次刻度清晰（`minor_ticks=1`）。
  - CV 多圈数据时，**确认是展示完整多圈还是仅展示稳定圈**（如 CHI `Segment 2–3`），并在交付说明中注明。
  - 电流单位按量级自动缩放：`10⁻⁶ A → µA`，`10⁻³ A → mA`；若有电极面积，优先归一化为 `Current density (mA cm⁻²)`。
  - **对比组**（Bare GC vs. Modified）：裸电极用深灰 `#4D4D4D`，修饰电极用主色深蓝 `#0F4D92` 或青绿 `#008080`。
  - **多扫速梯度**（20–100 mV s⁻¹）：用同色系由浅到深，但**最浅色明度不能太淡**（建议起色不浅于 `#8EB4D9`，确保白底印刷清晰）。
  - **EIS Nyquist 图**：必须设 X/Y 等比例坐标轴（`-Z'' (Ω)` vs. `Z' (Ω)`），避免半圆被拉扁失真。
- **MCP 调用骨架**：
  1. `create_graph(sheet, x=1, y=2, kind="line")`
  2. 循环 `add_plot(graph, sheet, x=..., y=..., kind="line")`
  3. `set_page_size(graph, 89, 66)`
  4. `set_axis(..., show_opposite=True, minor_ticks=1)`
  5. `style_graph(..., font="Arial", title_font_size=8, tick_font_size=7, line_width=1.2)`
  6. `configure_legend(graph, frameless=True, font="Arial", font_size=6.5)`

---

## 图型 2：双 Y 轴复合图（催化产率 + 选择性 / UV-vis + AQY）

- **典型场景**：左 Y 为柱状图或折线（`Production rate (mmol g⁻¹ h⁻¹)` / `Absorbance (a.u.)`），右 Y 为折线散点（`H₂/CO` / `AQY (%)` / `Selectivity (%)`）。
- **化学惯例**：
  - 左轴数据用冷色调（青绿 `#0F8B8D` / 湖蓝 `#3A9AD9`），右轴数据用高对比暖色或深色（深蓝 `#1F5AA6` / 橙色 `#E07A22` / 炭黑 `#222222`）。
  - **右轴坐标轴与标题可与右轴曲线同色**，或使用短水平箭头（`add_annotation(kind="arrow")`）从曲线指向对应 Y 轴，彻底消除读图歧义。
  - 柱状图带误差棒时，先在工作表设好 `E` 列，通过 `create_graph(..., kind="column", yerr=...)` 绑定。
- **MCP 调用骨架**：
  1. Layer 1 画左轴主数据（`column` 或 `line` + 可选 `yerr`）
  2. `add_layer(graph, kind="righty")` 创建 Layer 2
  3. `add_plot(graph, sheet, x=..., y=..., layer=2, kind="linesymbol")`
  4. `set_axis(graph, "y", layer=2, title="H\\-(2)/CO", minimum=0, maximum=1.0, step=0.2)`
  5. `add_annotation(graph, kind="arrow", layer=2, ...)` 加指向右轴的提示箭头

---

## 图型 3：堆叠光谱与分峰拟合（XPS / XRD / FTIR / CO-DRIFTS）

- **典型场景**：XPS 高分辨分峰（Ti 2p, N 1s, O 1s, Ru 3d, Rh 3d）、多样品 XRD 对比、原位 CO-DRIFTS。
- **化学惯例（极其重要）**：
  - **必须反转 X 轴**：XPS `Binding energy (eV)`、FTIR/DRIFTS `Wavenumber (cm⁻¹)` 均为**从大到小**（`set_axis(..., axis="x", reverse=True)`）。
  - **隐藏 Y 轴刻度数字与刻度线**（`show_labels=False, show_ticks=False`），只保留居中轴标题 `Intensity (a.u.)`。
  - **XPS 分峰视觉层次**：
    - 原始实验点：小号空心圆（`kind="scatter"`, `symbol_interior="open"`, `color="#4D4D4D"`, `symbol_size=3`）
    - 总拟合包络线：实线黑/深灰（`line_width=1.0`）
    - 各子峰：半透明面积填充（`style_graph(..., fill_area_color="#...", fill_area_type=1, transparency=45)`）
  - **峰位移标注**：用垂直虚线贯穿各样品峰顶（`add_annotation(kind="line", line_style="dash", line_width=0.6)`），顶部加同色物种标签（如 `Rh\+(4+)`、`O\-(L)`）与水平位移箭头（如 `0.9 eV`）。
  - **CO-DRIFTS 比例尺**：无 Y 轴刻度时，在左上角用垂直短线 + 数值标注吸光度标尺（如 `0.05`）。

---

## 图型 4：动力学线性拟合（Arrhenius 图 / Tafel 图 / Randles–Ševčík 图）

- **典型场景**：`ln(r)` vs. `1000/T (K⁻¹)` 求表观活化能 *E*ₐ；`Iₚ` vs. `v¹/²` 验证扩散控制。
- **化学惯例**：
  - 实测数据用实心/半实心符号（`kind="scatter"`），拟合线用同色实线（`kind="line"`，不强行连点成折线）。
  - 在拟合线旁空白处用同色文字直接标注关键动力学参数（`add_annotation(kind="text", text="E\\-(a) = 9.48 kJ mol\\+(-1)", color=...)`），比堆在图例里更直观。
  - 若多条拟合线斜率差异大，确保两条线的标注不交叉、不压点。

---

## 图型 5：分组柱状图 + 误差棒（性能对比 / 循环稳定性）

- **化学惯例**：
  - 柱宽适中（组内紧靠、组间留白），误差棒线宽略细于柱边框（0.5–0.75 pt）。
  - 明确告知图注误差棒含义（如 `Error bars represent s.d. from n = 3 independent measurements`）。
  - 避免纯饱和红绿配对；用低饱和度专业配对（如深青 `#1B7F79` + 浅蓝 `#5FA8D3` + 暖橙 `#E69F00`）。

---

## 图型 6：质谱 / 离散谱（Mass Spectrum / Drop-line Plot）

- **典型场景**：同位素标记质谱（如 `C¹⁶O` *m*/*z*=28 vs. `C¹⁸O` *m*/*z*=30）。
- **化学惯例**：
  - 使用垂线图（`kind="dropline"`），特征峰与背景峰用颜色区分（如主峰天蓝 `#4A90D9`、标记峰珊瑚红 `#E05252`）。
  - X 轴标题 `*m*/*z*`（斜体），Y 轴 `Relative abundance (%)`，范围 `0–105`（顶部留 5% 给峰顶化学式标注）。

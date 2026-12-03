# 化学顶刊图表硬指标规范

本规范综合 **ACS（JACS / ACS Catalysis / Nano Letters）**、**Wiley（Angewandte Chemie / Advanced Materials）** 与 **Nature Portfolio（Nature Catalysis / Nature Communications / Nature）** 的投稿与制图惯例。

---

## 1. 物理画布尺寸（投稿最终尺寸）

画图前先锁定物理尺寸（通过 `set_page_size(graph, width_mm, height_mm)`），**严禁在大画布上用 20 pt 字体画完再靠 Word 硬缩放**。

| 期刊体系 | 单栏宽度 | 1.5 栏宽度 | 双栏宽度 | 最大页高 |
|---|---|---|---|---|
| **ACS** (JACS, ACS Catal., Anal. Chem.) | **82.5 mm** (3.25 in) | 120–140 mm | **177.8 mm** (7.0 in) | 228 mm (9.0 in) |
| **Wiley** (Angew. Chem., Adv. Mater.) | **80–85 mm** | 120–140 mm | **170–180 mm** | 230 mm |
| **Nature Portfolio** (Nature, Nat. Catal., Nat. Commun.) | **89 mm** | 120–136 mm | **183 mm** (NMI: 180 mm) | **170 mm**（留出图注空间） |
| **通用默认推荐**（未指定期刊时） | **89 × 65 mm** | **130 × 90 mm** | **183 × 120 mm** | ≤ 170 mm |

> 单图纵横比推荐 **4:3** 或 **1.35:1**（如 `89 × 66 mm`）；宽光谱（如长时稳定性、宽波段 XRD/UV-vis）可用 **1.6:1 ~ 2:1**。

---

## 2. 字体、字号与线宽标准（按 1:1 最终物理尺寸）

| 元素 | 推荐规范 | 硬性下限 / 注意事项 |
|---|---|---|
| **字体族** | **Arial**（Windows Origin 首选）或 Helvetica | 全图统一；严禁中英混排默认宋体（SimSun） |
| **面板标签** (`a`, `b`, `c`) | **8–9 pt 粗体小写正体**（Nature/Nat. Catal. 用小写 `a, b`；ACS 常用 `(a), (b)` 或 `A, B`，全稿统一） | 置于面板外左上角，对齐一致 |
| **坐标轴标题** | **7.5–8 pt**（常规正体，物理量符号可用斜体如 *E*, *j*, *T*, *m*/*z*） | 与刻度标签拉开 0.5–1 pt 层级 |
| **刻度数字** | **6.5–7 pt** | **绝不低于 5 pt**（Nature 硬门禁） |
| **图例与内部标注** | **6–7 pt** | 去边框（`frameless=True`），不遮挡数据 |
| **坐标轴边框线宽** | **0.75–1.0 pt**（纯黑 `#000000`） | 化学/电化学默认四边框 + 朝外或朝内刻度（全图统一） |
| **主数据曲线线宽** | **1.0–1.5 pt**（单栏推荐 1.2 pt；曲线 ≥ 5 条时用 1.0 pt） | 次要参考线/基线 0.5–0.75 pt 虚线 |
| **散点符号大小** | **3.5–5.0 pt** | 密集散点或 XPS 原始点用空心圆（`symbol_interior="open"`） |

---

## 3. 化学与物理量排版规范（IUPAC / ACS）

1. **坐标轴标题格式**：`物理量名称 (单位)`，单位放在圆括号内，**不用方括号 `[...]`，不用斜杠混用多个除号**：
   - 正确：`Production rate (mmol g⁻¹ h⁻¹)`、`Current density (mA cm⁻²)`、`Scan rate (mV s⁻¹)`
   - 错误：`Production rate (mmol/g/h)`、`Current [uA]`
2. **电化学参比电极必须标明**：
   - `Potential (V vs. Ag/AgCl)`、`Potential (V vs. RHE)`、`Potential (V vs. SCE)`
   - 若做了 *iR* 补偿，须在轴标题或图注标明（如 `Potential (V vs. RHE, iR-corrected)`）。
3. **化学式、价态、同位素与斜体**：
   - 化学式下标正体：`H₂O`、`CO₂`、`TiO₂`、`Sr₀.₄TiO₃`
   - 离子价态上标正体：`Rh⁴⁺`、`Rh³⁺`、`Ni⁰`、`O²⁻`
   - 同位素左上标：`C¹⁶O`、`C¹⁸O`
   - 物理量变量斜体：`*E*ₐ = 9.48 kJ mol⁻¹`、`*R*² = 0.998`、`*m*/*z*`、`*j*`、`*T*`
   - 常见错误修正：能量单位用 `kJ mol⁻¹`（小写 `k`、大写 `J`，不要写 `KJ/mol`）；任意单位写 `Intensity (a.u.)` 或 `Intensity (arb. units)`。
4. **负号与减号**：优先使用真实负号 `−`（Unicode `\u2212`）或确保字体渲染清晰；刻度范围左右对称且步长整洁（如 `0.2`, `0.5`, `10`, `20`）。

---

## 4. 导出格式与分辨率

| 用途 | 格式 | 要求 |
|---|---|---|
| **主图投稿（矢量）** | **`.pdf`**（首选）、`.eps`、`.svg` | 字体嵌入且可编辑，不转曲 |
| **审稿预览 / 嵌入 Word** | **`.png`** 或 **`.tiff`** | **≥ 300 dpi**（线条图推荐 600 dpi；单栏 89 mm @ 600 dpi ≈ `2100 px` 宽） |
| **可二次编辑工程** | **`.opju`** | 必交，保留全部原始工作表、图层与拟合曲线 |
| **Source Data** | `.xlsx` / `.csv` | Nature 系列强制要求按面板整理作图源数据 |

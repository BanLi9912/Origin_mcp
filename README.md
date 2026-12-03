# Origin_mcp — OriginLab MCP Server & 科研绘图 Agent Skill

一套面向 **化学、催化、电化学与材料表征** 领域的本地 **OriginLab Origin MCP Server** 与配套科研绘图 Agent Skill（`origin-mcp`）。帮助 AI 编程助手（Antigravity / Claude Code / Cursor / Codex 等）直接操作本机 Origin，将原始实验与表征数据绘制为符合 **ACS (JACS / ACS Catalysis) / Wiley (Angew. Chem. / Adv. Mater.) / Nature Portfolio** 投稿规范的矢量图（`.pdf` + `.svg` + `.png`）与可二次手调的 `.opju` 工程文件。

![Color Palette Swatches](.agents/skills/origin-mcp/references/palette-swatches.png)

---

## 核心特性

- **真实物理尺寸建图**：通过 Origin COM 接口精确锁定单栏（89 mm）/ 1.5 栏 / 双栏（183 mm）物理画布，拒绝大画布硬缩放，确保导出 PDF 字号与投稿最终字号 1:1 一致。
- **单实例生命周期保护**：默认以单实例共享模式（`OriginExt.ApplicationSI`）连接 Origin，避免反复弹出多个 Origin 进程窗口，并在新建工程前提醒保护已有未保存项目。
- **化学学科深度适配**：
  - 6 大高频图型菜谱：电化学（CV / LSV / EIS / 光电流）、双 Y 轴催化活性、堆叠光谱与 XPS 分峰（自动反转结合能/波数 X 轴）、动力学拟合（Arrhenius / Tafel / Randles–Ševčík）、分组柱状图误差棒、质谱垂线图；
  - 内置 CHI 电化学工作站 `.txt` 解析脚本（`parse_chi_ec.py`），自动提取元数据、换算单位、按需截取稳定循环圈；
  - 严格遵循 IUPAC/ACS 排版（化学式下标、价态上标、斜体物理量、规范单位括号）与 Origin 富文本语法；
  - 内置学术色板库 + 可视化色卡生成器（`render_palette_card.py`），支持外接 `mycolor.space` / 参考图吸色并执行白底亮度（$L \le 0.58$）与色盲安全质检。
- **自动化 PDF 质检闭环**：内置 `audit_origin_pdf.py`，一次完成物理尺寸校验、Type3/Unicode 字体提取检测、最小字号门禁（≥ 5 pt）及文字重叠/页面裁切检测。

---

## 运行前提（Prerequisites）

- **操作系统**：Windows 10 / 11（依赖 OriginLab Windows COM 自动化与 `pywin32`）
- **Origin 软件**：本地已安装 Origin / OriginPro（已在 **Origin 2027** 实测验证；支持 `originpro` 的版本理论均兼容）
- **Python**：Python 3.10 及以上

---

## 快速开始

### 1. 安装 Origin MCP Server 依赖

```powershell
cd mcp/origin
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

运行内置端到端诊断（可选，验证本机 Origin COM 与 MCP 联通性）：

```powershell
.\diagnose.cmd
```

### 2. 在 AI 客户端注册 Origin MCP Server

在你的 MCP 客户端配置（如 Antigravity / Claude Code / Cursor 的 `mcp.json`）中添加 stdio server，指向本仓库的 `mcp/origin/start.cmd`（请替换为你的实际绝对路径）：

```json
{
  "mcpServers": {
    "origin": {
      "command": "C:/path/to/Origin_mcp/mcp/origin/start.cmd"
    }
  }
}
```

### 3. 启用 `origin-mcp` Skill

- **项目级使用**：直接在本仓库根目录打开支持 `.agents/skills/` 的 Agent 客户端即可自动发现 `.agents/skills/origin-mcp/SKILL.md`。
- **全局复用**：将 `.agents/skills/origin-mcp/` 整个目录复制到你的客户端全局 skills 目录（如 `~/.gemini/antigravity/skills/` 或 `~/.claude/skills/`），并确保运行环境已安装该目录下的依赖：

```powershell
python -m pip install -r .agents/skills/origin-mcp/requirements.txt
```

---

## 仓库结构

```text
.
├── LICENSE                                         # Apache-2.0 协议
├── NOTICE                                          # 第三方开源声明与致谢
├── README.md
├── mcp/
│   └── origin/
│       ├── origin_mcp_server.py                    # OriginLab stdio MCP Server（20 个工具）
│       ├── requirements.txt                        # MCP + QA 依赖清单
│       ├── start.cmd                               # MCP 启动脚本
│       ├── diagnose.py / diagnose.cmd              # 端到端自检脚本
└── .agents/
    └── skills/
        └── origin-mcp/                             # 自包含 Skill 目录（可直接单独复制到全局 skills）
            ├── SKILL.md                            # 5 步标准执行协议（SOP）
            ├── NOTICE                              # Skill 级第三方声明
            ├── requirements.txt                    # 辅助脚本依赖（pymupdf, Pillow）
            ├── references/                         # 按需加载的化学规范、色板、图型菜谱、Origin 避坑、QA 契约
            │   ├── chemistry-journal-specs.md
            │   ├── color-palettes.md
            │   ├── palette-swatches.png
            │   ├── chemistry-chart-recipes.md
            │   ├── origin-style-and-pitfalls.md
            │   └── qa-and-delivery-contract.md
            └── scripts/
                ├── parse_chi_ec.py                 # CHI 电化学工作站 .txt → CSV + 元数据解析器
                ├── render_palette_card.py          # 从 color-palettes.md 渲染色卡 PNG
                ├── audit_origin_pdf.py             # Origin 导出 PDF 四项自动质检入口
                └── vendor/                         # Apache-2.0 上游后端无关 PDF 审计脚本
                    ├── audit_pdf_text.py
                    ├── audit_figure_collisions.py
                    └── LICENSE-APACHE-2.0.txt
```

---

## 贡献者（Contributors）

- **[@BanLi9912](https://github.com/BanLi9912)** — 项目发起人、化学领域绘图规范审定与实测验证
- **Antigravity (Google DeepMind)** — AI 协作开发（Origin MCP 扩展、Skill 架构与化学参考规范编写、PDF 自动质检封装与开源整理）
- **DeepSeek** — AI 协作开发（前期设计与开发协助）

---

## 许可与致谢（License & Acknowledgments）

- 本仓库采用 **Apache License 2.0** 协议开源，详见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)。
- 本项目的发表级图件契约、最小字号门禁与 PDF 自动审计流程深受开源项目 **[Yuan1z0825/nature-skills](https://github.com/Yuan1z0825/nature-skills)**（`skills/nature-figure`，Apache-2.0）启发，并在 `references/` 中针对化学/材料顶刊惯例与 OriginLab 后端进行了深度改写；同时在 `scripts/vendor/` 中完整保留并复用了其后端无关的 `audit_pdf_text.py` 与 `audit_figure_collisions.py`。

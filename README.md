# 紫微斗数排盘与解盘 Skill（v1.1 基本版）

面向 AI Agent（Antigravity / Claude / Codex / Gemini）的轻量级紫微斗数排盘与解盘 Skill，也可作为独立的 Python 命令行排盘工具使用。设计原则为**“脚本只做确定性排盘，解盘完全交给模型”**，不内置模板化话术。

当前版本：`v1.1.0`

## 主要功能

- 公历转农历，支持时区、午夜/子初换日、闰月按本月/分半、春节/立春流年年界。
- 准确排布命身宫、五行局、十二宫宫干、十四主星与固定版本庙旺亮度。
- 完整排布**六吉**（左辅、右弼、文昌、文曲、天魁、天钺）、**六煞**（擎羊、陀罗、火星、铃星、地空、地劫）及**禄马鸾喜**（禄存、天马、红鸾、天喜）。
- 计算生年、大限、小限、流年四化与十二宫自化（可选 `--with-flying` 输出全部 48 条宫干飞化）。
- 计算大限、小限、流年叠宫、大限/流年流曜，以及**流年斗君与十二流月**。
- 输出紧凑可读的中文文本盘（`--text`）或瘦身 JSON（`--json`）。

## 环境准备

依赖 Python 3.10+、`lunar-python==1.4.8`、`tzdata==2025.2`。首次运行可执行：

```bash
python scripts/setup_env.py
```

脚本仅在 Skill 目录内创建 `.venv`，不污染系统 Python；此后直接调用 `scripts/ziwei_cli.py` 会自动复用 `.venv`。

## 快速使用

```bash
# 文本排盘（含本命、四化、大限/小限/流年叠宫与流月）
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 --gender 男 --as-of 2026-06-15T12:00:00+08:00 --text

# 紧凑 JSON 输出（默认）
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 --gender 男 --as-of 2026-06-15T12:00:00+08:00 --json

# 附加输出全部 48 条十二宫宫干飞化
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 --gender 男 --with-flying --text
```

## 目录结构

```text
ziwei-jiepan/
├── SKILL.md                 # Skill 主指令（调用规范与五步解盘框架）
├── references/
│   └── 基础速查.md           # 十二宫、主星、吉煞、四化与格局速查
├── scripts/
│   ├── setup_env.py         # 显式独立虚拟环境安装脚本
│   ├── ziwei_cli.py         # 只读 CLI 启动器
│   ├── ziwei_engine.py      # 主排盘引擎与文本/JSON 格式化
│   ├── ziwei_extended_stars.py  # 六煞、原局魁钺禄马鸾喜与庙旺亮度
│   ├── ziwei_limits.py      # 大限、小限、流年、流曜与斗君流月
│   └── ziwei_transformations.py # 辅星、四层四化与宫干飞化/自化
├── rules/                   # 安星、庙旺、四化与岁运规则表（iztro v2.6.1 口径）
├── requirements.txt         # 依赖清单
└── LICENSE                  # MIT License
```

## 许可证

MIT License

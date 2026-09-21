# 紫微斗数排盘与解盘 Skill

这是一个面向 Codex 的紫微斗数排盘与解盘 Skill，也可以作为独立的 Python 命令行工具使用。项目根据公历出生时间生成可追溯的本命盘、四化、大限、小限和流年信息，并基于实际盘面证据输出中文解读。

当前版本：`v1.0.0`

## 主要功能

- 公历转农历，支持时区、午夜或子初换日、两种闰月口径。
- 计算命宫、身宫、十二宫宫干、五行局和十四主星。
- 安置左辅、右弼、文昌、文曲及羊陀火铃空劫六煞。
- 计算固定版本的星曜庙旺、十干四化、宫干飞化和自化。
- 计算大限、小限、流年及大限、流年流曜。
- 识别十二宫格局，并区分“成立”“不成立”和“条件不足”。
- 按事业、财运、感情、健康、学业、家庭、合作等主题生成结构化解读。
- 输出 JSON 或中文文本，保留规则版本和计算轨迹，方便复核。

## 运行环境

- Python 3.10 或更高版本
- `lunar-python==1.4.8`
- `tzdata==2025.2`

建议在虚拟环境中安装依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

如果 PowerShell 输出中文乱码，可先启用 UTF-8：

```powershell
$env:PYTHONUTF8='1'
```

## 快速开始

生成 JSON 排盘：

```powershell
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 --gender 男 --json
```

生成中文盘面：

```powershell
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 --gender 男 --text
```

指定分析时间和问题：

```powershell
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 `
  --gender 男 `
  --as-of 2026-08-01T12:00:00+08:00 `
  --question "今年事业和财运怎样" `
  --text
```

只排盘、不生成解读：

```powershell
python scripts/ziwei_cli.py 2007-05-05T13:57:00+08:00 --gender 男 --no-interpret --text
```

示例出生资料应得到：农历丁亥年三月十九未时，命宫己酉，身宫在亥，土五局，紫微在辰，天府在子。使用固定的 `--as-of` 后，岁运与解读结果可重复生成。

## 时间与规则选项

程序默认采用农历正月初一换年、午夜换日、闰月按本月、输入时间为民用时。

| 参数 | 说明 |
|---|---|
| `--day-boundary zi` | 23:00 起按次日农历日期处理，时辰仍为子时 |
| `--leap-month split` | 闰月十五及以前按本月，十六起按下月；安紫微的日数保持原值 |
| `--timezone Asia/Shanghai` | 指定当地时区；带偏移时间先转换，不带偏移时间视为该时区本地时间 |
| `--now` | 使用当前时间起盘，默认采用北京时间 |
| `--as-of` | 指定岁运分析的目标时间，便于复核结果 |
| `--question` | 指定解读主题或具体问题 |
| `--no-interpret` | 仅生成盘面，不生成解读 |

不指定时区时，带 UTC 偏移的输入使用该偏移对应的本地钟面；不带偏移的输入按固定 `UTC+08:00` 处理并给出提示。涉及历史夏令时的出生时间，建议明确传入 IANA 时区名称。

## 安装为 Codex Skill

将整个项目目录复制到个人 Codex Skills 目录：

```text
%USERPROFILE%\.codex\skills\ziwei-jiepan
```

重新打开任务后，即可用“紫微斗数排盘”“解读紫微命盘”等自然语言触发。Skill 的调用规则和解盘边界位于 [SKILL.md](SKILL.md)。

## 项目结构

```text
ziwei-jiepan-skill/
├── SKILL.md                 # Codex Skill 入口说明
├── scripts/                 # 命令行入口与排盘、岁运、四化、解读代码
├── rules/                   # 版本化安星、庙旺、四化、岁运与解读规则
├── references/              # 解盘边界、来源与核验记录
├── tests/                   # 回归测试
├── requirements.txt        # 锁定的运行依赖
└── LICENSE                 # MIT 开源许可证
```

## 测试

运行全部回归测试：

```powershell
python -m unittest discover -s tests -v
```

测试覆盖十干四化、六十甲子纳音定局、五行局与紫微定位、十二时辰、春节及子时边界、闰月、辅煞、庙旺、大限、小限、流年、宫干飞化、自化和结构化解读等关键路径。

## 已知边界

当前版本尚未启用六煞以外的辅曜杂曜神煞、流月、流日、长生十二神、真太阳时修正和节气边界提示。依赖缺失字段的格局会标记为 `not_evaluable`，不会伪造结论。

项目采用明确、版本化的基础规则，不宣称覆盖所有紫微斗数门派。传统术数解读仅供文化研究和自我观察，不能替代医疗、法律、投资或其他专业意见。

规则来源、修复记录和验证范围见 [修复与核验](references/修复与核验.md)。

## 许可证

本项目采用 [MIT License](LICENSE) 开源。

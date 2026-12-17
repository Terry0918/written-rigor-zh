# written-rigor-zh

一个面向中文交付材料的高严谨书面语 Skill。它把“先搭骨架、再填血肉、补全公文格式、最后全量扫描与冷读”固化为四层工作流，适用于报告、方案、合同、法律文书、PPT、HTML、Excel、Markdown、邮件、函件和课程材料。

仓库地址：<https://github.com/Terry0918/written-rigor-zh>

面向读者阅读的标准总则见 [STANDARD.md](STANDARD.md)。

## 它解决什么问题

口头表达可以依靠现场语境；落在纸面、页面和表格里的文字，读者不在场，必须自己把话说完整。

本 Skill 重点处理：

- 无主句、名词孤岛、动宾不配、状语悬空、主语漂移；
- 只有结论没有依据，只有背景没有下一步；
- 事实、判断、假设和待核事项混在一起；
- 空泛形容词、口号、AI 腔和半文半白的装饰；
- 硬拼标签、把“之”当“的”、口语固化为表头、用符号代替连接词；
- 把 Word 长段落塞进 PPT 或 Excel，把关键条件藏进口头解释；
- 改写后无批注、无原稿、无依据，或对未核内容作确定表述。

## 四层核心流程

每次调用依次完成四层，不跳层，也不只做最后的文字润色：

1. **先搭骨架**：明确交付物、读者、目标、材料、缺口和全部文字承载位置；按“问题或目标 → 概念和范围 → 层次与视角 → 事实与依据 → 比较 → 条件与例外 → 结论或行动”建立论证链。
2. **再填血肉**：读取领域 Skill、模板和原文，把事实、依据、责任、期限、金额、条件、交付物和验收证据填入骨架；未知标待核，不编补。
3. **补全公文格式**：以现代规范书面语为主，法言法语在约三至四成的重点句或核心条款中受控使用；标题、正文、表头、单元格、按钮、脚注、批注和元数据同步写完整。
4. **全量扫描与冷读**：运行本地扫描器，逐条处理 `error` 和 `warn`，再做搭配检验、冷读、回归复扫和成品读回；发现骨架、事实或句法问题分别回到相应层修复。

## 反例与扫描器

本仓库内置：

- `references/anti-patterns.md`：反例库、成因、三类处理边界和改法；
- `references/lexicon.json`：可扩展的机器可读词表；
- `scripts/lint_text.py`：只依赖 Python 标准库的本地扫描器；
- `tests/lint_cases.json`：正反例回归样例。

扫描器覆盖纯文本、Markdown、HTML、CSV/TSV，以及 DOCX、PPTX、XLSX 中的可见段落、表格、备注、批注、页眉页脚、替代文本、幻灯片版式/母版和文档属性。PDF、扫描件和图片不在内置解析范围内，报告中会列为未覆盖，必须另行导出文本或人工核读。扫描器不联网、不上传内容。

它能做确定性初筛，但不能理解全部语境，也不能替代事实核验、法律检索、人工搭配判断和冷读。不得把“lint 通过”写成“质量全部通过”。

## 适用场景

- Word、PDF：报告、方案、备忘录、合同、法律意见书、课程讲义。
- PPT：项目汇报、课程幻灯片、路演和培训材料。
- HTML：站点说明、产品文档、交互微文案、表单、错误提示和行动按钮。
- Excel：字段表、清单、台账、核对表和说明页。
- Markdown：README、技术文档、操作手册和项目说明。
- 邮件、通知、函件和需要按最高书面标准润色的现有材料。

## 不做什么

- 不替代法律检索、事实核验、会计或技术判断；
- 不替你决定实体法律结论，也不编造法条、案例、数据、引文或文件；
- 不覆盖领域 Skill 的模板、字段和文件格式；
- 不公开或外传用户材料；扫描器只在本地读取文件，仓库不包含真实客户数据；
- 不伪造“原稿”和修订批注。新建内容只记录依据、假设和待核事项；改写已有内容才使用“原稿—改稿—依据”批注；
- 不把所有“X与Y”和所有符号一刀切禁掉。固定搭配、法言结构、代码、公式和人名间隔号按语境保留。

## 快速开始

本仓库根目录本身就是一个 Skill 包，除可选的本地扫描脚本外不需要安装依赖。把它放入所用 Agent 宿主的 Skill 根目录即可。

### macOS / Linux

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/Terry0918/written-rigor-zh.git ~/.agents/skills/written-rigor-zh
```

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force "$HOME\.agents\skills" | Out-Null
git clone https://github.com/Terry0918/written-rigor-zh.git "$HOME\.agents\skills\written-rigor-zh"
```

不同宿主的 Skill 目录可能不同；核心是保留 `SKILL.md` 及其相对路径下的 `references/`、`scripts/`、`tests/`、`agents/` 和 `STANDARD.md`。手动安装时直接复制整个 `written-rigor-zh` 文件夹即可。

### 运行扫描器

```powershell
python scripts/lint_text.py --self-test
python scripts/lint_text.py "待检文件.docx" --format md --output "扫描报告.md" --fail-on warn
python scripts/lint_text.py "待检目录" --format json --output "扫描报告.json" --strict-coverage
```

`--fail-on warn` 适合交付门，要求逐条处理提示项；`--strict-coverage` 在存在未覆盖格式时返回非零退出码。为了排查误报，可先用 `--fail-on error`，再用 `--ignore-rules WR007_VAGUE_REFERENCE` 等参数按需豁免，但须记录理由。

### 30 秒试用

安装或克隆后，在支持 Skill 的 Agent 中输入：

```text
$written-rigor-zh 把下面这段话改成交付版，并指出哪些信息必须由我补充：
“相关部门要高度重视，尽快把整改情况报一下。现在有些材料还不齐，后面再看。”
```

正常情况下，它应当先拆出读者、目的和缺失要素，再给出可直接使用的书面版本，并明确指出：

- “相关部门”“尽快”缺少具体主体和期限，需要补充；
- “有些材料还不齐”缺少材料名称、责任人和提交时间；
- 正文按结构分析梳理概念、执行方与审核方、条件和结论，法言法语约三至四成点缀，不堆砌文言；
- 哪些内容可以保留，哪些内容必须等待确认，不能替用户编造。

如果它只做表面润色，没有指出缺失的主体、期限、交付物和待核事项，请把原输出和输入贴到 GitHub Issues。

### 常用调用

```text
$written-rigor-zh 把这份方案改成交付版，保留全部数字和附件结构，按四层流程审校。
```

```text
使用 $written-rigor-zh 生成一份面向客户的验收计划 Word 文档，运行扫描并说明哪些事项仍待确认。
```

```text
使用 $written-rigor-zh 检查这份 HTML 的标题、按钮、错误提示和正文，直接修改并保留对照说明。
```

## 目录结构

```text
written-rigor-zh/
├── SKILL.md                         # 触发入口与四层强制流程
├── STANDARD.md                      # 面向人和开源读者的标准总则
├── README.md                        # 项目说明
├── LICENSE                          # MIT
├── CHANGELOG.md                     # 版本记录
├── agents/
│   └── openai.yaml                  # 界面显示名、简介与默认提示
├── references/
│   ├── writing-standard.md          # 句法、论证、搭配、法言法语和风格细则
│   ├── document-profiles.md         # 不同载体与文种的规范
│   ├── anti-patterns.md             # 反例库、成因和改法
│   ├── annotation-and-delivery.md   # 批注、变更记录、扫描门和审校清单
│   ├── examples.md                  # 四层工作流与改稿示例
│   ├── compact-prompt.md            # 可移植的紧凑提示词
│   └── lexicon.json                 # 扫描器词表
├── scripts/
│   └── lint_text.py                 # 本地扫描器
└── tests/
    └── lint_cases.json              # 正反例回归样例
```

## 设计原则

- **准确先于华丽**：准确 > 完整 > 清楚 > 简洁 > 文采。
- **书面语自足**：读者不在现场，也能知道谁对谁做什么、依据什么、在什么条件下、下一步是什么。
- **先结构后文采**：骨架、事实和依据未通，不先做字句润色。
- **结构分析为默认骨架**：通知、方案、报告、PPT、网页、表格说明、邮件和课程材料都先完成问题界定、层次区分、比较、条件限定，再生成文字；不因文体简短而退回口号式。
- **法言法语受控使用**：现代规范书面语为主体，王泽鉴式表达约三至四成点缀于重点句或核心条款，服务于界定和论证，不逐句堆文言。
- **机器初筛加人工冷读**：扫描器负责稳定规则，人负责搭配、语境和结论判断。
- **未知不补成事实**：未核实、未取得、未测试的内容明确写出，不拿确定语气掩盖。
- **改稿留痕**：原稿保留，实际改动有“原稿—改稿—依据”，未改的地方不伪造批注。

## 许可

MIT License。详见 [LICENSE](LICENSE)。

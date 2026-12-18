# written-rigor-zh

中文书面材料的起草、改写和审校 Skill。先搭架构和填内容，回读初稿的一句话主张、因果链和段落承接；再逐句还原原意、回来源核对并重构扩写成完整直白句；随后去 AI 味、按主干、动词配价、句内连接和句间承接补完整句并复扫，只有表达同一个意思时才缩短，再从规范表达池加法言法语、统一公文格式，交付前回核原意、AI 味、模板和载体接缝。内容完整优先于简练；不同事实、条件、对象、动作、理由和后果不得为了短而合并或删去。支持读取使用者自己的文稿和词库（个人素材库），让改写沿用本人习惯并加入个人回避表述。适用于中文法律文书、业务说明、报价、报告、表格、课程和网页。

[最快试用](#最快试用)　[八步流程](#八步流程)　[个人素材库](#个人素材库)　[参与维护](#欢迎一起维护)　[特别致谢](#特别致谢)　[作者和联系方式](#关于作者)

## 最快试用

把[发行包](https://github.com/Terry0918/written-rigor-zh/releases/tag/v1.11.0)解压，将含 `SKILL.md` 的目录命名为 `written-rigor-zh`，放进使用工具的技能目录，重新加载后调用。也可以在支持 Skills CLI 的环境运行以下命令。

```sh
npx skills add Terry0918/written-rigor-zh
```

```text
$written-rigor-zh 请把这句话改成可供审核的通知底稿，缺少的信息单列。
相关部门要高度重视，尽快把整改情况报一下。现在有些材料还不齐，后面再看。
```

预期能看到一份明确报送事项的底稿，以及责任部门、期限、接收渠道等缺项。若凭空出现某个确定日期，就需要退回修改。详见[全过程示例](references/examples.md)。没有技能加载器时，可直接使用[短提示词](references/compact-prompt.md)。

## 八步流程

以下八步按顺序执行，前一步稳定后再进入下一步。每一步的输入、输出、回退条件，以及技能和参考项目的介入时点，见[工作流说明](references/workflow.md)。

```mermaid
flowchart TD
    S0["0 读个人素材库<br/>本人文稿、词库、回避词"] --> A["1 搭架构<br/>读者、用途、争点、条件"]
    A --> B["2 填内容<br/>事实、依据、义务、例外"]
    B --> B2["2a 初稿回读<br/>一句话主张、因果链、段落桥"]
    B2 --> B3["2b 原意还原与重构扩写<br/>核来源、分立场、补全信息"]
    B3 -->|原意或事实不成立| B
    B3 --> C["3 首轮去 AI 味<br/>熟悉套话与过度压缩"]
    C --> D["4 补完整句<br/>主干、配价、句内连接、句间承接"]
    D --> E["4a 朗读、flow_check 复扫"]
    E --> F["5 同义去重与限缩<br/>只删同一意思的重复，不同信息不合并"]
    F --> G["6 加法言法语<br/>从表达池按功能选型"]
    G --> H["7 统一公文格式及措辞"]
    H --> I["8 交付前终检<br/>再次去 AI 味、复核承接、读回"]
```

开工前，如果技能目录下存在 `personal/` 个人素材库，先读取其中的文风档案和句例（见[个人素材库](#个人素材库)）；没有素材库时按公共规范处理。

1. **搭架构**。借鉴王泽鉴分析民法问题的方法，先定谁读、用途是什么、要办什么事，再分清争点、概念、层次、条件、例外和结论，列段落骨架。
2. **填内容与初稿回读**。填清主体、事实、金额、工时、期限、义务、条件、例外、证据和缺项。初稿写成后先不润色，提炼一句话主张、三至六步因果或决定链、每段结论和段间承接，写入[主旨与承接提纲](templates/argument-outline.md)。说不清就先补查材料或调整结构。
2b. **原意还原与重构扩写**。在去 AI 味、补句、压缩和套公文格式之前，对关键句和待改句先抄原句和来源，用平实的话还原完整意思，分清来源认定、当事人主张、作者推论和行动建议，回来源核主体、行为、条件、结果和结论。原句与来源冲突时先改正或列待核，不能顺着错误原句润色。核清后写一段完整直白、允许比原句长的扩写稿，再用[原意重构卡](templates/meaning-card.md)逐项回核。方法与示例见[原意还原与重构扩写](references/meaning-reconstruction.md)。
3. **首轮去 AI 味**。在原意和事实已核清的前提下，同时处理两类成因：反复抓取熟悉套话；追求最短路径而删掉必要主语、条件、连接词和限定。在补句子、压缩和套公文格式之前，对照[反例库](references/anti-patterns.md)、[模式表](references/patterns.json)、[词表](references/lexicon.json)、[标签表](references/labels.json)和[承接与压缩规则](references/flow-and-compression.md)清理空泛拔高、虚假对立、机械排比、同义轮换、模糊归因、聊天腔和口语标签。
4. **补全主谓宾定状补并复扫**。先立主干，核对动词要求的必选角色，分清话题和主语，再按动作顺序补齐成分、拆开长定语。一句承载多个不同意思时，拆成能独立读懂的完整句；同一主语连续完成多个动作时可以共用主语，但每个谓语、宾语、条件和结果都要写全。检查句内原因、结果、条件、转折、限定和顺序是否用对连接词；句间接住上句交出的对象、结论或问题，代词有唯一指向，例子后补推论。朗读后用 `lint_text.py` 和 `flow_check.py` 复扫。方法见[句子成形](references/sentence-craft.md)和[承接、压缩与表达轮换](references/flow-and-compression.md)。
5. **同义去重与限缩**。只删同一主体、同一动作、同一对象、同一条件、同一结果或同一评价的重复表达。不同事实、不同条件、不同对象、不同动作、不同理由、不同证据和不同法律后果都是新增信息，应写完整，哪怕篇幅因此变长；不得用“一个词覆盖八成”或“两项已经够用”删去其他事项。同一句承载多个不同意思时，拆为完整句；主语或条件变化时写回主语。压缩前后比较“一 + 量词”、连接词、对象、条件和逗号变化：表示数量、个体、次数、程度或义务条件的成分必须保留，只起语法填充作用的量词可以删。目的、结论、课程目标、章节小结和段末收束必须展开成完整句，写清想要达到的目的、依据和下一步，不写“本课收束”“收口收束”这类短标签。
6. **加法言法语**。按文种选择 30%、50% 或 70% 档，从[规范表达池](references/phrase-bank.json)按功能取两至三个候选，核对后择一。重点用于定义、前提、条件、例外和结论。核心术语保持统一，句式在全文内轮换，不堆文言，不造法条。模型来源和取法边界见[文体模型](references/style-models.md)。
7. **统一公文格式及措辞**。按文种和模板统一标题、层次、序号、称谓、日期、数字、单位、表头、表注、页眉页脚和落款；按[载体规范](references/document-profiles.md)的矩阵处理课件、逐字稿、大纲、资料包和交付说明。未知的发文要素不补造。
8. **交付前终检**。拿原意重构稿回核来源和定稿，确认事实、条件、义务强度、否定和立场没有漂移；再全载体扫描，比对 AI 味词库，运行 `flow_check.py` 复核连接词、段落承接、回指、压缩变化和重复起句，做模板复检和接缝复核，朗读并对照来源和原稿，重开实际文件。处理必须修改、建议修改和人工确认项，保留未覆盖范围。确认有效的改法记入本地表达库。

轻校、标准改写和深改由写作助手按授权选择。扫描器只在本地提出疑点，不判断作者身份，也不改动待检文件。调用技能时，请将含敏感信息的材料留在获准使用的环境中。

## 不同载体与长稿两遍制

同一套方法落到不同载体上，事实和判断标准不变，变的是篇幅、句子密度和标签用法。约五千字以上或同时交付三种以上载体的长稿，第一遍完成回读、原意还原、重构扩写、去 AI 味、补完整句和复扫；第二遍只删同义重复，再加法言法语、统一格式和终检。

| 载体 | 正文形态 | 关键规则 |
| --- | --- | --- |
| PPT 课件 | 标题写判断；正文短句仍须成句；底栏写结论或下一步 | 一页一主张；表格属于标签轨；备注写本页独有的提醒，不复读正文 |
| 逐字稿 | 讲述体，一页一段 | 判决原文、数字、罪名和刑期不改；每页开头不套同一句模板 |
| 大纲、报告 | 完整段落 | 目的—依据—适用条件—下一步；单独外发时不只剩小标题 |
| 资料包、清单 | 以表格为主 | 表头用名词；单元格可短；同一列语法一致；不为工整删条件 |
| 交付说明 | 事项—改动—验证—未验证 | 只写可核对的事实、版本、检查口径和未测项 |

模板复检覆盖上一轮修正留下的固定句式。增页、删页或调序后，还要核对部分号、章节号、目录、页码区间和前后页指代。

## 个人素材库

每个使用者都可以在技能目录下建一个只属于自己的 `personal/` 素材库。把本人旧稿放进 `personal/corpus/`，把自备词库放进 `personal/databases/`，同步后技能会先读个人文风档案，在去 AI 味、补句、选词和终检时使用你的常用表述、术语与回避表述。这个目录已写入 `.gitignore`，不随仓库提交或推送。

| 路径 | 内容 |
| --- | --- |
| `personal/corpus/` | 本人文稿：TXT、Markdown、HTML、CSV、TSV、DOCX、PPTX、XLSX |
| `personal/databases/` | 自备词库：常用表述、回避表述、术语、连接与承接、例句；Markdown、TXT、JSON、CSV、TSV |
| `personal/style-profile.md` | 同步生成的文风档案：语料统计、词库、高频表达、连接习惯、回避词命中 |
| `personal/voice-samples.md` | 从本人文稿选出的句例，用于体会句长、连接和措辞 |
| `personal/expression-library.local.md` | 确认有效的改法记录 |

```sh
python scripts/personal_corpus.py init
# 放入本人文稿和词库后同步
python scripts/personal_corpus.py sync
python scripts/personal_corpus.py status
python scripts/personal_corpus.py search "关键词"
python scripts/personal_corpus.py check 待查文稿.docx
```

自动提取的高频词只作候选，跨两篇以上出现或经使用者确认后才按稳定偏好使用；旧稿句例只学表达习惯，不照抄其中的人名、金额和案情。词库格式、优先级和隐私边界见[个人素材库说明](references/personal-corpus.md)，可直接复制的词库模板见[个人词库模板](templates/personal-database.md)。

## 本地检查

进入技能目录，使用 Python 3.10 或更高版本，仅需标准库。路径换成实际文件。把报告放在被扫描目录之外。

```sh
python scripts/lint_text.py --self-test
python scripts/lint_text.py original.docx --stage draft --output original.md
python scripts/lint_text.py draft.txt --stage draft --format json --output draft.json
python scripts/lint_text.py final.docx --baseline original.docx --strict-coverage --output limits.md
python scripts/lint_text.py final.docx final.xlsx final.html --stage final --strict-coverage --output review.md
python scripts/flow_check.py final.docx --before original.docx --outline outline.md --output flow.md
python scripts/log_expression.py --stats
python scripts/personal_corpus.py --help
python scripts/personal_corpus.py status --json
python -m unittest discover -s tests -v
```

`lint_text.py` 从[40 种模式与 121 组对照](references/anti-patterns.md)、[标签表](references/labels.json)及[基准词表](references/lexicon.json)读取规则，覆盖表述、错字、口语、符号、标签、压缩和部分概念混用。同一片段可能有多项提示，不能把提示条数当作错误数。带待核标记的示例须另补事实。

`flow_check.py` 读取 TXT、Markdown 和 DOCX 的正文段落，列出连接词分布、句首重复、相邻段落结论与开头、回指候选、导航式开头和重复长起句，以及 `--before` 对照下的“一 + 量词”、连接词和逗号变化。它只列人工复核线索；没有字面重合可能衔接清楚，重复同一个词也可能推理不成立。DOCX 表格单元格不参与此项分析。

`log_expression.py` 把确认有效的改法记入 `personal/expression-library.local.md`（可用 `--library` 或 `WRITTEN_RIGOR_HOME` 指定），并可按类别统计。该文件只留本地，不上传客户材料、金额和案情。

`personal_corpus.py` 读取 `personal/corpus/` 与 `personal/databases/`，生成 `style-profile.md`、`voice-samples.md` 和 `corpus-index.json`；`check` 用个人回避表述检查待交付文稿。全部在本地运行。

| 参数 | 效果 |
| --- | --- |
| `--stage draft` | 初稿优先看内容和已有表头。 |
| `--stage final` | 默认。另核对所有推断为标签的短语。 |
| `--labels headers`、`all` 或 `off` | 选择未核准标签的检查范围。关闭新词提示不会关闭错字或基准规则。 |
| `--allow-labels local.txt` | 读取本地 UTF-8 词表，每行一个已核准标签。按完整标签匹配，不可用来消除基准硬错误。 |
| `--fail-on error`、`warn`、`review` 或 `never` | 默认只因必须修改项返回 1。warn 包含建议修改，review 再包含人工确认，never 仅生成报告。 |
| `--strict-coverage` | 有未支持、无法读取或未提取到文字的输入时返回 2。输入错误也返回 2。其余满足阈值要求时返回 0。 |
| `--baseline original.docx` | 将一个原件与一份改稿对照，提示“不得”“未经”“可以”等限定词出现次数的变化。次数相同仍可能发生错位或语义变化，须逐项核对。 |
| `--ignore-rules` | 逗号分隔规则编号，仅限排查。忽略项记入 JSON。正式报告应核对全部规则。 |

- 支持 TXT、Markdown、CSV、TSV、静态 HTML、DOCX、PPTX、XLSX。读取支持的正文、表格、部分批注、备注、文档属性和替代文本。HTML 跳过脚本、样式和代码等区域。表格首行、工作表第 1 行、HTML 表头和按钮等按结构识别，其他短句为推断，须人工纠正误分。
- PDF、扫描图、复杂图表、动态界面、运行时提示及公式逻辑需另查。能解析文档不代表没有遗漏。文稿引用、必要否定、姓名、单位、公式及新术语由经办人按原件判断。
- 原件和改稿各留一次检查记录。涉及批注的审阅稿和无批注的净稿应分开核对。原文反例保留在审阅记录中，不计为净稿缺陷。

规范表达池现含[18 类、102 条自拟句式](references/phrase-bank.md)，按功能、适用文种和 30% / 50% / 70% 密度组织。先从语义关系选功能组，再核对主体、动作、对象、条件、期限和后果后择一。涉及权利义务、现行法或证据判断时，另查权威文本和原件。

## 欢迎一起维护

欢迎把你在改稿时碰到的难题带到这里。哪怕只有一句话，能说清它用在哪里、为什么要改，或者为什么应当保留原文，就能帮我们改进一条规则。

- **[提交例句或反馈误报](https://github.com/Terry0918/written-rigor-zh/issues/new?title=%E4%BE%8B%E5%8F%A5%E6%88%96%E8%AF%AF%E6%8A%A5%EF%BD%9C&body=%E8%AF%B7%E5%8F%AA%E5%A1%AB%E5%86%99%E5%8F%AF%E5%85%AC%E5%BC%80%E7%9A%84%E5%86%85%E5%AE%B9%E3%80%82%0A%0A%E4%BD%BF%E7%94%A8%E5%9C%BA%E5%90%88%EF%BC%9A%0A%E5%8E%9F%E5%8F%A5%E6%88%96%E6%A3%80%E6%9F%A5%E6%8F%90%E7%A4%BA%EF%BC%9A%0A%E5%BB%BA%E8%AE%AE%E6%94%B9%E6%B3%95%E6%88%96%E4%BF%9D%E7%95%99%E7%90%86%E7%94%B1%EF%BC%9A%0A)**。可以贴出原句和建议改法。如果检查器把一个惯用说法标成了错误，请告诉我们它在哪种文书里用得恰当。
- **[推荐数据库或词表](https://github.com/Terry0918/written-rigor-zh/issues/new?title=%E6%8E%A8%E8%8D%90%E8%B5%84%E6%96%99%EF%BD%9C&body=%E5%90%8D%E7%A7%B0%E5%92%8C%E5%85%AC%E5%BC%80%E9%93%BE%E6%8E%A5%EF%BC%9A%0A%E6%9D%A5%E6%BA%90%E5%92%8C%E4%BD%BF%E7%94%A8%E8%AE%B8%E5%8F%AF%EF%BC%88%E4%B8%8D%E8%AF%A6%E5%8F%AF%E6%B3%A8%E6%98%8E%EF%BC%89%EF%BC%9A%0A%E9%80%82%E7%94%A8%E5%9C%BA%E5%90%88%EF%BC%9A%0A%E7%A4%BA%E4%BE%8B%EF%BC%88%E9%80%89%E5%A1%AB%EF%BC%8C%E8%AF%B7%E5%85%88%E8%84%B1%E6%95%8F%EF%BC%89%EF%BC%9A%0A)**。欢迎分享公文用语库、法律术语库、行业词表和中文校对语料。请注明来源、使用许可和适用场合。授权范围不清楚时，只提供公开链接。
- **提交修改**。可以从修订一条例句开始。先[创建仓库副本](https://github.com/Terry0918/written-rigor-zh/fork)，在副本中修改，再[发起 Pull Request](https://github.com/Terry0918/written-rigor-zh/compare)。调整检查规则时，请分别给出应当提示和无需提示的例句，并补充[回归测试](tests/)。

这里的讨论和提交记录对公众可见。请用自拟例句或充分脱敏的片段，勿上传客户原件、未公开案情或含个人信息的检查报告。

修改前可查阅[工作流说明](references/workflow.md)、[句子成形](references/sentence-craft.md)、[承接、压缩与表达轮换](references/flow-and-compression.md)、[规范表达池](references/phrase-bank.md)、[写作总则](STANDARD.md)和[技能说明](SKILL.md)。[公文示例](references/drafting.md)和[交付清单](references/annotation-and-delivery.md)可供复核时对照。

## 特别致谢

感谢以下项目的作者和贡献者。你们把许多写作者凭经验判断的问题讲清楚了，也让我们知道一条检查规则应当在哪些地方留有例外。

| 参考项目 | 对这套写作规范的具体启发 |
| --- | --- |
| [wocessade/gongwen-writing-skill](https://github.com/wocessade/gongwen-writing-skill) | 动笔前先选对文种，想清楚收件人读完要办什么事。 |
| [maoningwood/gongwen](https://github.com/maoningwood/gongwen) | 打开成品逐页查看中文字体和版面，检查模板在实际文件中的显示效果。 |
| [blader/humanizer](https://github.com/blader/humanizer) | 把原句和改句放在一起，辨认刻意制造的对立、机械排比和夸大的结论。 |
| [ai-zixun/humanizer-zh](https://github.com/ai-zixun/humanizer-zh) | 通读整段中文，找出翻译腔和反复出现的套话。 |
| [syydaniel/renwei](https://github.com/syydaniel/renwei) | 初稿先回读主旨和因果链；辨认熟悉套话与最短路径压缩；比较改稿前后的量词、连接词和逗号；积累本地表达库并防止改过头。只借流程和核对方法，不搬口播规则。 |
| [geekjourneyx/md2wechat-skill](https://github.com/geekjourneyx/md2wechat-skill) | 让使用者选择修改幅度，并能对照原文查看改动。 |
| [Youchu-lawhub/gutachten-civil-case](https://github.com/Youchu-lawhub/gutachten-civil-case) | 从一项具体请求出发，逐项核对成立条件、已知事实和可能的异议。 |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | 回到原始记录核对引文，判断证据能支持多大范围的结论。 |
| [AiverAiva/zhlinter](https://github.com/AiverAiva/zhlinter) | 校对标点和符号时，先分清正文、专名、单位和公式。 |
| [KKKKhazix/khazix-skills](https://github.com/KKKKhazix/khazix-skills) | `khazix-writer` 用作者原文和 AI 初稿对照，说明改了什么，并在读到卡顿时回看改稿。只借对照与复查方法。 |
| [KKKKhazix/human-writing](https://github.com/KKKKhazix/human-writing) | 把主干放到前面，让动作顺着前句往后走，拆开长定语，读出声检查哪里需要回看主语。只借句法工艺。 |

在民法分析上，我尤其受益于王泽鉴先生的《民法学说与判例研究》。书中辨明概念、逐项检验理由的分析方法，也适用于日常改稿。

各项目的许可、参考篇目和公文依据见[参考资料](references/sources.md)。本项目自有内容按 [MIT 许可](LICENSE)发布，未收录上述项目的代码、提示词或语料库。

## 关于作者

我是**黄泰瑜**，一名有软件工程背景的律师。我从事企业数据合规工作，也为律师和企业团队讲授 AI 在实务中的应用。

审稿时，我会问自己，手里的材料能支持这句话吗？比如，查阅卷宗时没找到签收单，可以写“现有卷宗中未见签收单”。仅凭这一点，还不能写成“对方未签收”。

我把这类审稿经验整理成了 `written-rigor-zh`。希望你在用 AI 起草文书时，也能一眼看出哪些话有材料支持，哪些地方还要向当事人核实。

欢迎加我微信，聊聊你在写作或使用这个项目时遇到的问题。添加时可备注 `written-rigor-zh`。

**电话（微信同号）**　`13580920607`

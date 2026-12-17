# written-rigor-zh

中文书面材料的起草、改写和审校 Skill。先判断读者需要知道什么，在初稿阶段去掉套话，再按公文要求起草，核对专业论证，最后逐处检查交付文件。适用于中文法律文书、业务说明、报价、报告、表格、课程和网页。

[最快试用](#最快试用)　[参与维护](#欢迎一起维护)　[特别致谢](#特别致谢)　[作者和联系方式](#关于作者)

## 最快试用

把[发行包](https://github.com/Terry0918/written-rigor-zh/releases/tag/v1.4.0)解压，将含 `SKILL.md` 的目录命名为 `written-rigor-zh`，放进使用工具的技能目录，重新加载后调用。也可以在支持 Skills CLI 的环境运行以下命令。

```sh
npx skills add Terry0918/written-rigor-zh
```

```text
$written-rigor-zh 请把这句话改成可供审核的通知底稿，缺少的信息单列。
相关部门要高度重视，尽快把整改情况报一下。现在有些材料还不齐，后面再看。
```

预期能看到一份明确报送事项的底稿，以及责任部门、期限、接收渠道等缺项。若凭空出现某个确定日期，就需要退回修改。详见[全过程示例](references/examples.md)。没有技能加载器时，可直接使用[短提示词](references/compact-prompt.md)。

## 每一步解决什么问题

1. **列出争点**。辨明概念、条件、事实和反证，找到原件位置。
2. **写清、写简练**。初稿即删套话、重复否定和同义堆叠，能用一句说清的不拆两句。同类事项可用概括词或“典型项＋等”收束，涉及义务、例外和穷尽清单的逐项保留。
3. **起草正式文本**。按文种交代要办的事。正文要完整，表头要准确，按钮要能指导操作。
4. **复核论证**。查依据是否支持结论，限定专业判断。法言法语约用于三至四成关键句，按需要取舍。
5. **交付前复查**。保留原稿，逐项核对修改前后内容。复扫后打开文件，检查实际使用效果。

轻校、标准改写和深改由写作助手按授权选择。扫描器只在本地提出疑点，不计算所谓的 AI 概率，也不改动待检文件。调用技能时，请将含敏感信息的材料留在获准使用的环境中。

## 本地检查

进入技能目录，使用 Python 3.10 或更高版本，仅需标准库。路径换成实际文件。把报告放在被扫描目录之外。

```sh
python scripts/lint_text.py --self-test
python scripts/lint_text.py original.docx --stage draft --output original.md
python scripts/lint_text.py draft.txt --stage draft --format json --output draft.json
python scripts/lint_text.py final.docx --baseline original.docx --strict-coverage --output limits.md
python scripts/lint_text.py final.docx final.xlsx final.html --stage final --strict-coverage --output review.md
python -m unittest discover -s tests -v
```

检查器从[39 种模式与 118 组对照](references/anti-patterns.md)、[标签表](references/labels.json)及[基准词表](references/lexicon.json)读取规则。覆盖表述、错字、口语、符号、标签、压缩和部分概念混用。同一片段可能有多项提示，不能把提示条数当作错误数。带待核标记的示例须另补事实。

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

## 欢迎一起维护

欢迎把你在改稿时碰到的难题带到这里。哪怕只有一句话，能说清它用在哪里、为什么要改，或者为什么应当保留原文，就能帮我们改进一条规则。

- **[提交例句或反馈误报](https://github.com/Terry0918/written-rigor-zh/issues/new?title=%E4%BE%8B%E5%8F%A5%E6%88%96%E8%AF%AF%E6%8A%A5%EF%BD%9C&body=%E8%AF%B7%E5%8F%AA%E5%A1%AB%E5%86%99%E5%8F%AF%E5%85%AC%E5%BC%80%E7%9A%84%E5%86%85%E5%AE%B9%E3%80%82%0A%0A%E4%BD%BF%E7%94%A8%E5%9C%BA%E5%90%88%EF%BC%9A%0A%E5%8E%9F%E5%8F%A5%E6%88%96%E6%A3%80%E6%9F%A5%E6%8F%90%E7%A4%BA%EF%BC%9A%0A%E5%BB%BA%E8%AE%AE%E6%94%B9%E6%B3%95%E6%88%96%E4%BF%9D%E7%95%99%E7%90%86%E7%94%B1%EF%BC%9A%0A)**。可以贴出原句和建议改法。如果检查器把一个惯用说法标成了错误，请告诉我们它在哪种文书里用得恰当。
- **[推荐数据库或词表](https://github.com/Terry0918/written-rigor-zh/issues/new?title=%E6%8E%A8%E8%8D%90%E8%B5%84%E6%96%99%EF%BD%9C&body=%E5%90%8D%E7%A7%B0%E5%92%8C%E5%85%AC%E5%BC%80%E9%93%BE%E6%8E%A5%EF%BC%9A%0A%E6%9D%A5%E6%BA%90%E5%92%8C%E4%BD%BF%E7%94%A8%E8%AE%B8%E5%8F%AF%EF%BC%88%E4%B8%8D%E8%AF%A6%E5%8F%AF%E6%B3%A8%E6%98%8E%EF%BC%89%EF%BC%9A%0A%E9%80%82%E7%94%A8%E5%9C%BA%E5%90%88%EF%BC%9A%0A%E7%A4%BA%E4%BE%8B%EF%BC%88%E9%80%89%E5%A1%AB%EF%BC%8C%E8%AF%B7%E5%85%88%E8%84%B1%E6%95%8F%EF%BC%89%EF%BC%9A%0A)**。欢迎分享公文用语库、法律术语库、行业词表和中文校对语料。请注明来源、使用许可和适用场合。授权范围不清楚时，只提供公开链接。
- **提交修改**。可以从修订一条例句开始。先[创建仓库副本](https://github.com/Terry0918/written-rigor-zh/fork)，在副本中修改，再[发起 Pull Request](https://github.com/Terry0918/written-rigor-zh/compare)。调整检查规则时，请分别给出应当提示和无需提示的例句，并补充[回归测试](tests/)。

这里的讨论和提交记录对公众可见。请用自拟例句或充分脱敏的片段，勿上传客户原件、未公开案情或含个人信息的检查报告。

修改前可查阅[写作总则](STANDARD.md)和[技能说明](SKILL.md)。[公文示例](references/drafting.md)和[交付清单](references/annotation-and-delivery.md)可供复核时对照。

## 特别致谢

感谢以下项目的作者和贡献者。你们把许多写作者凭经验判断的问题讲清楚了，也让我们知道一条检查规则应当在哪些地方留有例外。

| 参考项目 | 对这套写作规范的具体启发 |
| --- | --- |
| [wocessade/gongwen-writing-skill](https://github.com/wocessade/gongwen-writing-skill) | 动笔前先选对文种，想清楚收件人读完要办什么事。 |
| [maoningwood/gongwen](https://github.com/maoningwood/gongwen) | 打开成品逐页查看中文字体和版面，检查模板在实际文件中的显示效果。 |
| [blader/humanizer](https://github.com/blader/humanizer) | 把原句和改句放在一起，辨认刻意制造的对立、机械排比和夸大的结论。 |
| [ai-zixun/humanizer-zh](https://github.com/ai-zixun/humanizer-zh) | 通读整段中文，找出翻译腔和反复出现的套话。 |
| [geekjourneyx/md2wechat-skill](https://github.com/geekjourneyx/md2wechat-skill) | 让使用者选择修改幅度，并能对照原文查看改动。 |
| [Youchu-lawhub/gutachten-civil-case](https://github.com/Youchu-lawhub/gutachten-civil-case) | 从一项具体请求出发，逐项核对成立条件、已知事实和可能的异议。 |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | 回到原始记录核对引文，判断证据能支持多大范围的结论。 |
| [AiverAiva/zhlinter](https://github.com/AiverAiva/zhlinter) | 校对标点和符号时，先分清正文、专名、单位和公式。 |

在民法分析上，我尤其受益于王泽鉴先生的《民法学说与判例研究》。书中辨明概念、逐项检验理由的分析方法，也适用于日常改稿。

各项目的许可、参考篇目和公文依据见[参考资料](references/sources.md)。本项目自有内容按 [MIT 许可](LICENSE)发布，未收录上述项目的代码、提示词或语料库。

## 关于作者

我是**黄泰瑜**，一名有软件工程背景的律师。我从事企业数据合规工作，也为律师和企业团队讲授 AI 在实务中的应用。

审稿时，我会问自己，手里的材料能支持这句话吗？比如，查阅卷宗时没找到签收单，可以写“现有卷宗中未见签收单”。仅凭这一点，还不能写成“对方未签收”。

我把这类审稿经验整理成了 `written-rigor-zh`。希望你在用 AI 起草文书时，也能一眼看出哪些话有材料支持，哪些地方还要向当事人核实。

欢迎加我微信，聊聊你在写作或使用这个项目时遇到的问题。添加时可备注 `written-rigor-zh`。

**电话（微信同号）**　`13580920607`

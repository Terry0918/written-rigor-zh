# written-rigor-zh

中文书面材料的起草、改写和审校 Skill。先判断读者需要知道什么，在初稿阶段去掉套话，再按公文要求起草，核对专业论证，最后逐处检查交付文件。适用于中文法律文书、业务说明、报价、报告、表格、课程和网页。

## 最快试用

把[发行包](https://github.com/Terry0918/written-rigor-zh/releases/tag/v1.3.1)解压，将含 `SKILL.md` 的目录命名为 `written-rigor-zh`，放进使用工具的技能目录，重新加载后调用。也可以在支持 Skills CLI 的环境运行以下命令。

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
2. **先写清楚**。初稿即删套话和重复否定，保留“未经同意不得披露”等必要条件。先核对原稿和初稿。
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

检查器从[38 种模式与 114 组对照](references/anti-patterns.md)、[标签表](references/labels.json)及[基准词表](references/lexicon.json)读取规则。覆盖表述、错字、口语、符号、标签和部分概念混用。同一片段可能有多项提示，不能把提示条数当作错误数。带待核标记的示例须另补事实。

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

## 维护与致谢

[人用总则](STANDARD.md)和[技能入口](SKILL.md)说明适用范围。[公文示例](references/drafting.md)与[交付清单](references/annotation-and-delivery.md)说明怎样复核。更新规则时同步调整中文示例、例外条件和回归测试。提交前删除测试样本中的真实名称和业务数值。

感谢中文公文写作项目、Humanizer、中文校对、鉴定式案例研习与科研写作项目提供方法参考。详见[逐项来源、许可及取舍](references/sources.md)。本项目自有内容按 [MIT](LICENSE) 发布，不包含第三方技能包或私有语料。

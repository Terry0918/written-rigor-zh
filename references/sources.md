# 参考资料、许可与取舍

2026 年 12 月 18 日核对。以下是写作方法和检查设计的参考。程序、表达式、中文例句和项目测试自行编写。未把第三方代码、提示词、语料库或客户文件打入发布包。表中日期为所核对版本的提交日或 GitHub 仓库元数据所示最近推送日，不代表该项功能的更新日期。

## 规范和中文写作

- 依[《党政机关公文处理工作条例》](https://www.miit.gov.cn/xwdt/szyw/art/2020/art_6afb8ee6d07540dcacccbeb47dbc0fd4.html)第八、十五、十九、二十条区分文种、行文目的、起草和审核。商业文件借鉴其表达要求。
- [国家标准信息页](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=F3CC9BEF482524C895FDA7A08BB4A70E)用于查标准状态，[《党政机关公文格式》公开文本](https://www.nanyang.gov.cn/2021/05-08/53205.html)用于核格式内容。脚本检查文字，文件版式另行验看。
- [财政部办公厅征求意见函](https://m.mof.gov.cn/tzgg/202509/t20250905_3971710.htm)示范了怎样在很短的正文中交代原因、受文对象、反馈期限、接收机关和附带要求。示例中的日期、机构和事项不移入业务稿。
- [上海档案信息网对王永鉴《公文写作点津》的介绍](https://www.shda.gov.cn/dawh/slby/202509/t20250919_75116.html)展示了按差错类型讲清理由和改法的教学方式。本次查到的是书评和举例，未将其作为全书引文。[梁衡的文章](https://paper.people.com.cn/rmwz/html/2015-01/01/content_1524169.htm)提醒起草人兼顾公文的平实和可读性。
- [人味 renwei](https://github.com/syydaniel/renwei) 用于参考改稿流程：初稿先定一句话主张和因果链，区分熟悉套话与最短路径压缩，对照改稿前后的“一 + 量词”、连接词和逗号变化，并把确认有效的改法积累到个人表达库。该项目面向口播稿，单字动词、语气词、转折词、配音和声音规则不进入正式文书；本项目只采流程与核对方法，不复制代码或语料。
- 简·奥斯汀的英文小说属于公有领域，用于观察克制判断、条件限定和句式控制。中文译本可能另有著作权，本项目不抄录译本，[文体模型](style-models.md)中的中文示例均为自拟。
- 数字生命卡兹克的 `khazix-writer` 和 `human-writing` 用于参考改稿方法。前者提供原文与作者修改稿的对照，以及分层自查、读到卡顿回改的做法；后者讲主干先出现、动作顺着前句往后长、长定语拆开、读出声回看。两套项目面向公众号和个人写作，公文、合同和业务说明只借句法工艺，不采用其口语、情绪和个人经历写法。详见下表。
- 王泽鉴《民法学说与判例研究》中的问题分析方法和精炼表述是本项目的教学参照。文内示范均为自拟，未收录书稿。涉及权利义务时，另查适用的法律、合同和证据。

## 项目致谢

| 参考项目 | 推送日 | 许可文件 | 采用的思路及限制 |
| --- | --- | --- | --- |
| [wocessade 公文写作](https://github.com/wocessade/gongwen-writing-skill/blob/main/SKILL.md) | 2026-07-05 | [MIT](https://github.com/wocessade/gongwen-writing-skill/blob/main/LICENSE) | 先选文种，再起草与核版。文种和机关权限由经办人核实。 |
| [maoningwood 公文排版](https://github.com/maoningwood/gongwen) | 2026-09-03 | [MIT 文本](https://github.com/maoningwood/gongwen/blob/main/LICENSE) | 查看字体与实际排版。其通用模板参数不能直接视为国标。 |
| [blader Humanizer](https://github.com/blader/humanizer/blob/main/SKILL.md) | 2026-12-13 | [MIT](https://github.com/blader/humanizer/blob/main/LICENSE) | 按问题分类对读原句和改句，留意虚假对立、限定叠加和意义夸大。保留必要的证据限定。 |
| [ai-zixun 中文写作](https://github.com/ai-zixun/humanizer-zh) | 2026-05-22 | [MIT](https://github.com/ai-zixun/humanizer-zh/blob/main/LICENSE) | 在段落层面复核翻译腔和机械结尾。正式文件不强加个人经历或闲谈。 |
| [md2wechat 使用说明](https://github.com/geekjourneyx/md2wechat-skill/blob/main/docs/HUMANIZE.md) | 2026-12-04 | [自定义 Source Available 许可](https://github.com/geekjourneyx/md2wechat-skill/blob/main/LICENSE) | 仅比较编辑强度与对照方式。独立定义轻校、标准、深改三档，无代码、提示词或词库移植。 |
| [人味 renwei](https://github.com/syydaniel/renwei) | 2026-11-30（提交 `cc0005b`） | [MIT](https://github.com/syydaniel/renwei/blob/main/LICENSE) | 借初稿回读、主旨与因果链、熟悉感与压缩分析、前后对照、本地表达库和防止改过头的经验。该项目面向口播稿，单字动词、语气词、转折词、配音规则不用于公文和法律文书。 |
| [鉴定式民法案例研习](https://github.com/Youchu-lawhub/gutachten-civil-case) | 2026-08-01 | [Apache 2.0 文本及附注](https://github.com/Youchu-lawhub/gutachten-civil-case/blob/main/LICENSE) | 把请求分解为可查明的条件。工具给出的推演不能代替现行法核查。 |
| [K-Dense 科研写作](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/scientific-writing/SKILL.md) | 2026-12-14 | [根目录 MIT](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/LICENSE.md) | 核查主张和原始证据是否相称，按原始记录校对引文。 |
| [AiverAiva 中文校对](https://github.com/AiverAiva/zhlinter) | 2025-11-03 | [MIT](https://github.com/AiverAiva/zhlinter/blob/main/LICENSE) | 按语境区分中英文标点、单位、符号和专名。仅提示，不全局改标点。 |
| [卡兹克写作 skill 集](https://github.com/KKKKhazix/khazix-skills/blob/main/khazix-writer/SKILL.md) | 2026-12-09 | [MIT](https://github.com/KKKKhazix/khazix-skills/blob/main/LICENSE) | 借原文与修改稿对照、分层自查和“读到卡顿回改”的复查方法。`khazix-writer` 是公众号个人文风，不把个人口吻、情绪标点、短句断裂和口语转场移入公文或合同。 |
| [Human Writing](https://github.com/KKKKhazix/human-writing/blob/main/human-writing/SKILL.md) | 2026-11-15 | [MIT](https://github.com/KKKKhazix/human-writing/blob/main/LICENSE) | 借主干先出现、动作顺势承接、长定语拆开、朗读回看和“先保留成立部分”的改稿方法。该项目明确排除公文、合同和技术文档，本项目只取其句法工艺。 |

许可栏只标明所查文件。各项目另行使用时请核对所用版本及具体文件的授权范围。

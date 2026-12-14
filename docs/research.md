# 专题分析、证据与综述 / Studies, evidence and review

Gem 按研究项目冻结 OpenAlex 样本。专题研究复用该样本，另行请求的数据只用于对应专题，不改变纳入篇数。图表中的文献标识可回到原文记录，每个项目最多列出 50 个示例标识。空表通常表示缺少适用数据，请先看计算方法与覆盖率。

## 十个专题的口径

| 工具 | 计算与解释 |
| --- | --- |
| 科研资助 | 每篇按资助机构去重构造联合资助网络。按关联篇数取前 100 个项目补查 [Awards](https://help.openalex.org/data/awards/)。时差取首篇样本成果年份减去立项年，日期不全或差值为负时留空。项目金额是估算美元值，父子项目不求和。有无资助记录的 FWCI 对比只描述关联。 |
| 人才与团队 | 分开计数第一作者、通讯作者和[明确的贡献角色](https://help.openalex.org/data/contributor-roles/)。对高产作者比较相邻观测年份的机构集合，无交集记一次变动。团队稳定性取相邻有合作年份的合作者集合 Jaccard 均值，排除超过 100 人的大型合著。多重署名与空缺年份都可能影响结果。 |
| 跨学科 | 每篇至少有两条已归类的参考文献。令各学科占比为 p，Shannon 为 −Σ p ln p，Simpson 为 1−Σ p²，Rao–Stirling 为 Σᵢⱼ pᵢpⱼdᵢⱼ。距离按相同学科、同领域不同学科、不同领域分别取 0、0.5、1。RTA 用机构内学科占比除以样本内该学科占比。已补齐的参考文献若偏向高被引论文，结果也会偏向这些来源。 |
| 开放科学 | [OA 类型](https://help.openalex.org/data/works/open-access/)按作品计数。版本、许可和开放存储位置逐一去重，同一论文可出现于多个类别。另列样本中的软件、数据集、数据论文及预印本。 |
| 学术出版 | 主要来源按现有出版集团归属汇总。年度 HHI 为集团份额平方和，CR4 为前四家份额之和。只计已知出版集团的记录。APC 估计可能沿用目录价，不能视作真实支付凭证。[数据库交集](https://help.openalex.org/data/indexes/)按单篇收录记录计算。 |
| 科研诚信 | 复核已知撤稿、撤回和移除记录，再补查至多 300 条高频参考文献，按样本施引年和最早已知通知年区分前、当、后。查看最多 5 篇已有评审记录的作品，每篇取前 100 条[登记评审关系](https://help.openalex.org/data/links/)。来源身份标记只供复核，不能直接推断不端或质量。 |
| AI 与科研 | [披露率](https://help.openalex.org/data/works/ai-disclosures/)采用 2023 年起有可检索全文和披露字段的样本。未找到披露不表示未使用。用途与工具名采用字面匹配，需核对原始披露。 |
| 可持续发展 | [SDG 标引](https://help.openalex.org/data/sdgs/)按作品和目标去重，统计目标共现、年度分布和置信度。置信度不能解释成实际社会效益。 |
| 理论与方法 | 分别展示 OpenAlex [研究设计标签](https://help.openalex.org/data/study-designs/)、题名或正文的术语提及，以及最多 12 篇代表作的模型变量证据。每个非空提取字段必须存在于同一条原文片段中。变量边只提示待复核的方向。 |
| 科学突破 | 按已识别的参考文献学科组合计算平均信息量 −log₂(包含该学科对的样本数 / 至少涉及两个学科的样本数)。和结构变异、五年颠覆性指数分别呈现。组合稀少本身不能证明创新。 |

### 五年颠覆性指数

扩展检索针对最多 5 篇代表作，每篇须有 1–99 条已匹配参考文献，且发表后的五个完整自然年均已结束。以焦点文献及其参考文献为目标，按施引年份查询其并集。只在能完整获取不超过 500 条施引记录、去重数量与查询总量一致且未发现截断时报告 DI。

- NF 只引焦点论文。
- NB 同时引用焦点论文和至少一条参考文献。
- NR 引用至少一条参考文献但未引焦点论文。

DI = (NF − NB) / (NF + NB + NR)。零分母、超限或记录缺失时不计算。结果只覆盖 OpenAlex 能匹配的引文，不能排除数据库缺漏。

### 引文语境与不确定性

科研诚信专题只分析已获取的 TEI 结构化正文。每条引文标记须有指向该文件文后唯一书目条目的本地标识。若该条目的 DOI 又能与当前文献的参考文献列表唯一对应，可以继续查看目标论文。每篇最多取前 40 条已定位语境，保留章节、段落序号、引文标记和前后各 160 个字符。该窗口中出现的 may、might、可能、尚不明确等词只作复核提示，不能据此认定论文支持或质疑某一观点。PDF 或摘要没有可靠标记时不补造引文语境。

## 从证据生成报告

1. 基础报告由样本和分析结果生成，记录检索式、年度和来源计数、团队、引文、主题与局限。未归类的文献保留在总体统计中，在局限中单列比例，不参与主题排名。示例项目使用随附数据，不会伪造缺失的正文。
2. 代表文献在不同主题间轮选，兼顾影响力和近期成果。默认最多尝试读取 20 篇具有明确 CC BY、CC BY-SA、CC0 或公有领域标记的开放作品。若配置 OpenAlex Key，优先请求[按量计费的缓存全文](https://help.openalex.org/access/fulltext/)，优先 TEI，其次 PDF。没有可用缓存时只访问白名单中的 HTTPS 直链。拒绝重定向，不向出版商传递密钥。
3. 单次下载上限 16 MiB。独立进程限时解析正文，PDF 最多处理 60 页，每篇保留最多 6 个带段落或页码的短片段，图像扫描件不做 OCR。取不到正文时保留题摘证据。正文提取数不代表人工通读篇数。
4. 有对话模型与文本证据时，最多选择 20 篇代表作。六个解释性章节分别抽取至多 8 条证据记录发送到所配置的模型。候选段落须带本批存在的作品编号及能在对应摘要或片段中定位的原文，无法核对的数字与编号会导致该段被舍弃。定量段落直接使用计算结果。
5. 复核时点击文内标识，核对原文与页码。技术校验只能确认编号与字面证据对应。推论、样本偏差、研究设计、效应方向及因果解释仍需研究者核实。用户手动写入的文字不经过模型证据校验。

## 导出

Markdown、Word 和 PDF 报告仅附列文中实际引用的作品。中文采用顺序编码，英文采用作者年份。外文姓名拆分和缺失卷期页等题录可能需要手动校订。RIS 与 BibTeX 导出整个纳入样本。

PDF 优先嵌入本机字体子集。Linux 可安装 `fonts-wqy-zenhei`。也可通过 `GEM_PDF_FONT` 指向允许嵌入并覆盖所需文字的 TTF 或 TTC 文件。找不到兼容字体时回退到阅读器提供的 STSong-Light，部分阅读器需另装中文字体。

## English usage notes

Each of the ten studies uses the frozen set of works. Optional calls for awards, pulled references, reviews and five-year citing sets can improve coverage without changing the sample. Read the method and coverage of each chart before interpreting a result. A blank measure can indicate a missing field or incomplete citation window.

Reports always contain a computed descriptive baseline. A configured chat service additionally receives selected abstracts and licensed passages. Model-proposed paragraphs must supply matching evidence from an eligible work. These checks cannot establish entailment. Verify the interpretation, sampling assumptions and citations against the papers. A selective review is not a systematic review with independent human screening.

OpenAlex cached content requires a personal key and is metered separately. Without a key only direct links from the permitted hosts are used. The local parser retains up to six passages per work with their page or paragraph locations. PDF, Word and Markdown include cited records. BibTeX and RIS contain the whole sample. Set `GEM_PDF_FONT` to an embeddable TTF or TTC file if the local PDF renderer lacks glyph coverage.

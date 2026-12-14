# Gem Research

[English](README.en.md) · [下载 v1.0.0](https://github.com/ulinwang/Gem/releases/download/v1.0.0/Gem-1.0.0.zip) · [版本说明](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md) · [OpenAlex 字段与分析边界](docs/openalex.md)

Gem 是一款在本机运行的中英文文献研究工具。输入研究问题，在 OpenAlex 预览检索结果，从同一批文献生成合作网络、引文图谱、主题演化和可编辑的综述初稿。点击图表或文内引用，可以回到相关文献核对证据。

![Gem 研究概览与分析图表](docs/images/overview.png)

## 第一次使用

1. 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，下载并解压 [Gem-1.0.0.zip](https://github.com/ulinwang/Gem/releases/download/v1.0.0/Gem-1.0.0.zip)。这个发行包已经包含构建好的前端，首次启动需联网安装 Python 3.12 和依赖。
2. 在 macOS 双击 `Start Gem.command`，或在 macOS、Linux 的解压目录中执行 `./start_server.sh`。打开 [127.0.0.1:8765](http://127.0.0.1:8765/)。使用期间保持终端运行，结束时按 `Ctrl+C`。
3. 在「示例研究」中选择「信息检索」，打开共被引网络，选中节点查看哪些论文引用了它。也可以试试「数字化转型」和「微小 RNA」。每个示例包含 72 篇来自 OpenAlex 的高被引文献，安装后可离线运行，无需密钥。样例偏向高被引成果，不宜据此判断整个领域的增长趋势。

![研究首页、检索入口和示例研究](docs/images/home.png)

## 做一次自己的研究

**配置服务。** 在「模型设置」中分别填写兼容 OpenAI 接口的对话模型和嵌入模型，测试连接后保存。填写服务商提供的 Base URL（如 `https://api.openai.com/v1`）、模型名和所需密钥。Gem 会自动追加 `/chat/completions` 或 `/embeddings`。更换服务地址时需重新填写密钥。

| 服务 | 启用后 | 留空时 |
| --- | --- | --- |
| 对话模型 | 辅助拟定检索式、命名主题，并根据所选原文撰写综述 | 按统计结果生成基础报告 |
| 嵌入模型 | 用题名和摘要的语义向量辅助聚类 | 本地计算 TF-IDF 特征 |
| [OpenAlex 密钥](https://openalex.org/settings/api) | 提升调用额度，可读取缓存的开放全文 | 可在匿名额度内检索，全文仅尝试符合条件的直链 |

**检索与分析。** 例如，输入「企业数字化转型研究如何衡量绩效？」，在「高级设置」填写检索式 `"digital transformation" AND ("firm performance" OR "business performance")`，选择 2015–2025 年。先「预览」核对题名，再「开始研究」。默认上限为 1,000 篇，可调至 10,000 篇。超过上限默认按年份比例抽样，也可选择高被引或最新优先。

**复核与导出。** 先比较检索总体与入样分布，查看各图的覆盖率，再核对代表论文、摘要或可定位的正文片段。报告支持中英文、分章重写和版本保存。Word、PDF 和 Markdown 只列正文引用的文献，BibTeX、RIS、CSV 和 Parquet 导出纳入样本。另可保存研究快照 JSON 和图表 SVG、PNG。

## 能回答哪些问题

| 研究问题 | 方法与视图 |
| --- | --- |
| 谁在合作，哪些团队跨机构或跨地区？ | 作者、机构与国家或地区合作网络，中心性、社群和地图 |
| 哪些论文连接了不同研究传统？ | 直接引文、文献耦合、文献与作者及来源共被引、主路径、学科双图叠加 |
| 哪些议题正在兴起或分化？ | 共词、语义与引文联合聚类、突现检测、时间线、主题演化 |
| 发文和影响力如何分布？ | Bradford、Lotka、Price、Zipf 定律，样本内被引、全库被引和 FWCI |
| 还可以追问什么？ | 按需运行科研资助、人才与团队、跨学科、开放科学、学术出版、科研诚信、AI 与科研、可持续发展、理论与方法、科学突破十个专题 |

Gem 提供多种 CiteSpace 常见分析方法。数据来源、时间切片、剪枝和聚类实现都会改变结果。图谱指标以展示网络为准，缺失的机构、参考文献和学科标记会影响覆盖率。计算口径与上限见[计量与主题分析](docs/algorithms.md)和[专题、证据与综述](docs/research.md)。

**综述的证据范围有限。** 默认最多尝试补读 20 篇许可符合条件的开放文献，可将上限设为 0 关闭。模型只接收选出的证据，程序核验引用编号和原文片段能否对应。请人工核对论证、因果关系与参考文献，系统综述还需独立筛选和质量评价。

## 运行环境与源码

从源码启动需要 [uv](https://docs.astral.sh/uv/) 和 [Node.js 24](https://nodejs.org/)。在仓库根目录运行下方命令，脚本会调用 `npx --yes pnpm@10.15.1` 安装依赖并构建界面。

```sh
GEM_REBUILD=1 ./start_server.sh
```

也可以在仓库根目录运行 `docker compose up --build`。默认访问 [本机工作区](http://127.0.0.1:8765/)。本机启动可用 `GEM_PORT` 修改端口，用 `GEM_HOME` 修改数据目录（默认 `~/.gem-research`）。同一目录只运行一个服务。Docker 版使用挂载到 `/data` 的 `workspace` 卷，与本机目录分开。

- **前端**使用 React、TypeScript 和 Vite，以 ECharts、D3 和 Sigma 展示图表与网络。
- **后端**由 FastAPI 提供本地接口，独立工作进程执行检索、计算与报告任务。SQLite 管理项目与版本，本地文件保存样本快照和分析结果。
- **隐私**方面，服务面向单机单用户，请勿开放到公网。密钥优先存入系统凭据库，无法使用时采用本地密钥文件加密，解密密钥与设置保存在同一数据目录。请勿分享整个目录。在线检索会将查询发给 OpenAlex，启用模型后，所选服务商可能收到研究问题、题录、摘要和证据片段。

## 数据、费用与许可

[OpenAlex API](https://help.openalex.org/api/) 提供 CC0 元数据。参阅[字段说明](https://help.openalex.org/data/works/attributes/)、[认证与限额](https://help.openalex.org/api/authentication/)和[计费规则](https://help.openalex.org/access/pricing/)。[缓存全文下载](https://help.openalex.org/access/fulltext/)按量计入 OpenAlex 额度，模型服务另行计费。论文正文和插图各有授权条件，分享或再利用前请核对[具体版本的许可](https://help.openalex.org/data/works/open-access/)。

Gem 源码采用 [MIT 许可证](LICENSE)。欢迎[报告问题](https://github.com/ulinwang/Gem/issues)或[参与开发](CONTRIBUTING.md)。

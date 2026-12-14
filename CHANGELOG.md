# Gem Research · v1.0.0

2026-12-15 · [下载发行包 / Download](https://github.com/ulinwang/Gem/releases/download/v1.0.0/Gem-1.0.0.zip) · [中文指南](https://github.com/ulinwang/Gem/blob/v1.0.0/README.md) · [English guide](https://github.com/ulinwang/Gem/blob/v1.0.0/README.en.md)

## 首个正式版本

Gem 在本机将 OpenAlex 检索、文献计量分析和综述写作串联起来。同一项目保留检索快照、分析结果和报告版本，方便从结论回到文献。

- **检索与选样**支持检索式预览、种子文献扩展、年份分层抽样和数据覆盖率检查。默认纳入上限为 1,000 篇，最多 10,000 篇。
- **知识图谱**涵盖作者和机构合作、直接引文、共被引、文献耦合、主路径、共词、主题聚类、演化和突现。图表可切换数据视图，支持导出。
- **十个专题**按需补充资助、团队、跨学科、开放科学、出版、科研诚信、AI 披露、可持续发展、理论与方法和科学突破分析。
- **证据与综述**支持独立配置对话与嵌入模型、选取开放全文片段、核对模型引用、分章重写和版本保存。未配置模型时可用本地统计报告和三组离线示例。
- **成果导出**支持 Word、PDF、Markdown、BibTeX、RIS、CSV、Parquet、JSON，以及 SVG 和 PNG 图表。

### 安装及使用边界

下载上方 `Gem-1.0.0.zip`，安装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后解压运行。macOS 双击 `Start Gem.command`，Linux 或 macOS 可执行 `./start_server.sh`。首次启动需联网安装 Python 依赖。源码构建需要 Node.js 24，也可使用 Docker Compose。

[OpenAlex 缓存全文](https://help.openalex.org/access/fulltext/)占用 API 额度，模型服务可能另行收费。默认最多尝试补读 20 篇符合许可要求的开放文献。样本和字段覆盖率影响各项指标，引用校验无法判断推论是否成立。详见[算法说明](https://github.com/ulinwang/Gem/blob/v1.0.0/docs/algorithms.md)及[证据与综述](https://github.com/ulinwang/Gem/blob/v1.0.0/docs/research.md)。

## English release notes

This release brings OpenAlex search, science mapping and editable literature reviews into a local bilingual workspace. Explore three offline studies, or preview a query and analyze up to 10,000 works. Trace collaboration, citation and topic networks to the papers behind them, run ten optional studies and export figures, records and versioned reports.

Download `Gem-1.0.0.zip` above for the prebuilt web app. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and launch `Start Gem.command` on macOS or `./start_server.sh` on Linux or macOS. Initial setup needs internet access. Model services are optional. OpenAlex cached full texts count toward API usage, and providers may charge for model requests. Review the sample, evidence and interpretations before publication.

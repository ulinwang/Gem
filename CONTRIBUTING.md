# 参与 Gem Research / Contributing

欢迎用中文或英文[提交问题](https://github.com/ulinwang/Gem/issues)或发起 Pull Request。修复问题时，优先提供其他人可以离线复现的最小例子。可从内置的「信息检索」研究开始。

Issues and pull requests are welcome in English or Chinese. A small reproducible case using an offline example is especially helpful. Remove keys, private prompts and unpublished work from reports and screenshots. Keep security-sensitive details out of public issues.

## 报告问题

- 说明 Gem 版本、系统、浏览器和启动方式，以及预期和实际结果。
- 涉及统计差异时，附上可公开的检索式、日期范围、样本选择、随机种子、图表名与计算口径。若是单条题录的问题，提供 OpenAlex ID 即可。
- 请移除 API 密钥、私人研究问题、未发表材料和带凭据的链接。不要上传整个 `GEM_HOME`、账户截图或论文全文。安全敏感细节请勿发到公开讨论区。

## 开发环境 / Development

需要 [uv](https://docs.astral.sh/uv/getting-started/installation/)、Python 3.12（可由 uv 安装）和 [Node.js 24](https://nodejs.org/)。在仓库根目录执行。以下设置会将开发项目与日常研究数据隔离。

```sh
export GEM_HOME="$PWD/.gem"
uv sync --frozen --python 3.12
GEM_REBUILD=1 ./start_server.sh
```

打开 [本机应用](http://127.0.0.1:8765/)。前端热更新可在另一个终端执行 `cd web && npx --yes pnpm@10.15.1 run dev`，使用 Vite 输出的地址。代理默认连接 8765 端口。重启后端前先结束旧进程，同一数据目录只运行一个实例。

| 改动范围 | 入口 |
| --- | --- |
| 接口、任务队列和存储 | `gem/api.py`、`gem/worker.py`、`gem/storage.py` |
| 数据获取与模型调用 | `gem/openalex.py`、`gem/models.py` |
| 计量、聚类与图谱 | `gem/analysis/`、[算法说明](docs/algorithms.md) |
| 专题、正文证据、综述与导出 | `gem/research/`、[专题方法](docs/research.md) |
| 界面、类型与图表 | `web/src/`、`web/src/types.ts`、`web/src/explore/` |

## 本地验证 / Local checks

```sh
bash -n start_server.sh
bash -n "Start Gem.command"
uv run --frozen ruff check gem scripts tests
uv run --frozen pytest -q
(cd web && npx --yes pnpm@10.15.1 run build)
```

默认测试使用本地数据或模拟服务，不需要密钥。性能相关改动还可执行 `GEM_SCALE=10000 uv run --frozen pytest -s tests/test_analysis_scale.py`。这项检查使用合成样本，常规测试会跳过它。打包与容器检查见 [CI 工作流](.github/workflows/ci.yml)。

## 提交修改 / Pull requests

1. 从最新主分支创建主题分支，让每次提交围绕一个可说明的改动。只有依赖发生变化时才更新对应的锁文件。
2. 为错误修复补上回归测试。新增指标请注明分母、缺失值、时间窗口和计算上限，附上可手算的小样本并同步更新方法文档。自动化测试请模拟外部调用。
3. 界面改动请检查中文和英文、窄屏、空数据及错误状态。用示例项目验证图表与原文记录的关联和导出。
4. 在 Pull Request 中说明动机、用户可见变化、验证命令和已知限制。界面改动可附经过脱敏的截图。请勿提交构建产物、工作区或密钥。

Keep each pull request focused. Include the reason for the change, user-visible effects, tests run and known limitations. For research methods, document denominators, missing data, time windows and limits alongside a hand-checkable fixture. For interface changes, check both languages, small screens and empty states. Mock external calls in tests.

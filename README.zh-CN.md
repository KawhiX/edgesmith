# 砺策 · EdgeSmith

面向策略研究与自动化模拟交易的本地框架。以可复现的实验打磨策略，用扣费后的收益与回撤检验交易优势。

[English](README.md) · [MIT 许可证](LICENSE) · [更新记录](CHANGELOG.md)

## 第一次运行

先装好 Python 3.11。离线演示不用安装任何 pip 包，不需要 AI 账号、API Key、富途、行情权限或私人账本。终端运行以下命令。

```sh
git clone --branch master https://github.com/KawhiX/edgesmith.git
cd edgesmith
python3 --version
python3 -m apps.lab --report
```

没有 Git 可以[下载 ZIP](https://github.com/KawhiX/edgesmith/archive/refs/heads/master.zip)，解压后在包含 README.md 和 apps 的目录打开终端，仅执行最后两行。Windows 可将 python3 换为 py -3.11。所有命令都从项目根目录执行。

**成功标志**是终端出现六行实验结果。用浏览器打开 local/reports/m5-demo.html，对比两种仓位在理想、标准和压力场景下的净损益、费用和回撤。同目录保存 JSON。只想看终端可去掉 --report。样例只有三个合成周期，不能据此评价实际收益。

需要交互页面时，另运行 `python3 -m apps.dashboard`，打开 http://127.0.0.1:8765/ ，保持终端运行，按 Ctrl+C 退出。新安装没有账户数据是正常现象。端口占用时先检查是否已启动，也可以直接看 HTML 报告。

## 交给本地 AI Agent

用 Codex、TRAE 或具备本地目录与终端权限的豆包等工具打开项目，复制下面这段任务。项目无专属插件依赖。仅能聊天的客户端可以解释命令，需手动执行。各客户端未逐一实测。

> 先读 README.zh-CN.md、AGENTS.md、docs/rules.md 和 docs/boundaries.md。在项目根目录确认 Python 3.11 可用，运行 python3 -m apps.lab --report 和 python3 -m apps.lab --json（Windows 用 py -3.11）。检查 runs 共六组，确认 local/reports/m5-demo.html 存在。对比两种仓位在标准、压力场景下的净损益、费用和回撤，返回本地报告路径。只用合成数据。不要读取私人账本、联网、安装软件、连接券商、下单或上传文件。遇到错误请停止并说明原因。

建议使用全新副本。使用云端模型前确认客户端的上下文上传设置，不向模型发送私人文件或查询结果。

## 按需安装依赖

| 用途 | 依赖 |
|---|---|
| 离线实验、回放、工作台 | Python 3.11 标准库（含 sqlite3），查看页面需要现代浏览器 |
| 回归检查 | Git，系统需有 Asia/Hong_Kong 时区数据。缺失时在虚拟环境安装 tzdata |
| 页面渲染测试 | Node.js 20 已验证，无需 npm install，缺失时跳过该项 |
| 可选只读查询 | 本机 OpenD、独立安装的 futu-api 10.14.7408、已登录的港股股票模拟账户及对应权限 |

参考环境为 macOS。提示找不到 apps 时检查当前目录。如果只有 python3.11 命令，替换上述 python3 即可。可选富途环境在 macOS 或 Linux 下用 `python3 -m venv .venv` 创建，再执行 `.venv/bin/python -m pip install futu-api==10.14.7408`。离线体验直接跳过这一步。

目标是检验一个策略在计入可实现的交易成本、控制亏损和风险暴露后，能否在未参与调参的时期持续创造净收益。港股隔夜是第一个案例，当前范围仅限模拟。

[v0.1.0 发布清单与离线验收](docs/release-0.1.0.md)

## 先读项目规则

[项目演进规则 v1.2](docs/rules.md) 是长期约束与验收入口。[决策记录](docs/decisions.md) 解释取舍。[参数配置约定](docs/configuration.md) 说明限额如何共同生效。运行 `python3 check.py` 做离线检查，检查通过不代表可以开启自动模拟。

[数据使用与发布边界](docs/boundaries.md) 仅允许离线研究访问历史数据。

## 离线体验

运行 `python3 -m apps.preview` 查看两个合成策略如何分配同一笔资金，追加 `--json` 导出决策记录。详见 [M2 使用说明](docs/preview.md)。

## 当前可用

本地 Python 账本与静态看板。运行 `python3 test_ledger.py` 做基础自测。已有私人账本的本机可运行 `python3 build.py` 生成 index.html。当前代码假设单账户，并有港币固定额度和时段常量。运行 `python3 build.py --demo` 在 local/ledger-demo.html 生成独立合成演示，不读写私人账本。另有独立的 OpenD 只读工具，不写账本。未启用自动交易或后台调度。

## 富途模拟账户只读检查

默认运行 `python3 -m apps.observe` 不联网。已登录本机 OpenD 时，用装有 futu-api 10.14.7408 的虚拟环境运行 `.venv/bin/python -m apps.observe --connect HK.00001`（示例代码，可指定 1–3 个不同港股代码）。单次查询指定证券和唯一有效港股股票模拟账户，结束即断开。行情时间差超过 30 秒标记过期，仅供诊断，不代表链路时延或交易许可。SDK 可能输出连接日志，勿公开原始输出。

## 开发入口

- [引擎接口与依赖方向](docs/architecture.md) 定义可替换的策略、市场和执行端口。

- [系统约束与迭代规则](docs/design.md) 规定模块边界、风控、验收和发布条件。
- [实验登记表](docs/experiment.md) 每个可比较的策略版本复制一份，先填计划再跑。
- [首轮实验设计](docs/pilot.md) 说明双平台如何比较及哪些条件尚待定义。
- [开发协作约定](AGENTS.md) 供维护者和编程助手在修改前查阅。

设计文档描述后续建设目标。只有通过对应测试并记录证据的能力才能标为可用。本项目采用 MIT 许可证。

- [开源框架调研与八项验收案例](docs/open-source-review.md) 说明优先借鉴的机制与验证顺序。

- [富途适配器与订单核对](docs/futu.md) 说明只读命令、验证结果和限制。

- [M3 历史数据与离线回放](docs/history.md) 运行 `python3 -m apps.replay`，仅用内存和合成数据。

- [M4 策略中心](docs/center.md) 运行 `python3 -m apps.center`，预览合成盘口排名、风险限制和研究需求。

- [M5 离线撮合实验室](docs/lab.md) 运行 `python3 -m apps.lab --report` 生成仅本地可见的合成实验报告。

## M7 本地工作台

双击 Start.command 启动[本地可视化工作台](docs/dashboard.md)。默认离线，平台查询仅手动触发。

## 迭代优先级

优先实现无需打开工作台的自动化运行、异常恢复与本地验收报告。工作台保留查询和操作入口，随底层变更同步维护。安装 Node.js 后，python3 check.py 会额外验证页面渲染。当前自动交易仍关闭，工作台暂停仅作用于 M4 预演。

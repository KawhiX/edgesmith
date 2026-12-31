# 项目协作约定

- 改动前读 README.md 和 docs/rules.md，按任务查阅对应细则。遵守 R01–R14，架构、风险或统计口径变化追加 docs/decisions.md。说明本次影响的模块、验证方法和遗留风险。
- 仅模拟。禁止实盘通道、交易解锁、真实账户回退和无明确目标的下单。默认离线，联网集成测试与产生模拟订单的测试分开。
- 未经明确要求，不重置账户、不覆盖账本、不发布仓库、不发送外部消息。测试一律使用合成数据，真实截图、密钥和账户信息不得进入代码、测试或日志。
- 策略逻辑、参数、数据处理或成本口径变动须登记新版本与对照组。修复影响损益的错误要保留旧报告并标明受影响区间。
- 运行 python3 check.py 及本次新增的测试。未执行的验证明确注明。更改行为须同步文档。

- 必读 docs/boundaries.md。不得启用真实采集、外传用户数据或将历史行情用于交易。发布仅限已审核源码、框架模板和文档。新增公开路径须逐项列入 .gitignore 并运行 python3 check.py，禁止强制添加。

- 迭代优先实现无需打开工作台的自动化流程。用户主要负责紧急止损和数据验收。每次评估工作台影响，相关改动同步修复并验证。渲染测试如因缺少 Node 跳过，须明确说明。自动化目标不扩大当前授权。

## Local agent entry point

Read README.md, docs/rules.md and docs/boundaries.md before making changes. For a first run use `python3 -m apps.lab --report` at the repository root. Verify six synthetic scenarios. Stay offline and do not inspect private files, call a broker, publish outputs or change account settings. The default branch is master.

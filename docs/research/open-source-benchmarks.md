# Open-source Benchmarks

## 使用原则

开源项目是证据与反例来源，不是功能清单。每次对标都必须固定 commit、核验许可证、阅读关键实现，并回答三件事：

1. 它解决了哪个真实用户问题？
2. 公开代码能证明什么，不能证明什么？
3. 当前真人训练是否真的暴露了同一个缺口？

只有第三个问题为“是”时，才允许在下一版本独立实现一个最小能力。Star、题目数、页面数和 Agent 数不能直接进入 Roadmap。

## RezaSi/go-interview-practice

审计快照：[`cd81382`](https://github.com/RezaSi/go-interview-practice/commit/cd813828bd4d04acb988033fe3db86d7f450920b)，核验日期 2026-07-14。

当日 GitHub 元数据显示 2,411 stars、1,152 forks；这些只能说明社区可见度，不能证明教学效果或执行安全。仓库 README 公开列出 30 个经典挑战、26 个 package 挑战、浏览器编辑器、测试、排行榜、AI Review、动态追问和 4 级提示。本轮只做固定快照静态核验，没有把 README 声明当运行时实测结果。

### 可以证明的结构

| 能力 | 固定证据 | 对 Algorithm Coach 的意义 |
|---|---|---|
| 代码先运行再反馈 | [`execution.go:30-109`](https://github.com/RezaSi/go-interview-practice/blob/cd813828bd4d04acb988033fe3db86d7f450920b/web-ui/internal/services/execution.go#L30-L109) | 正确性事实和 LLM 评价必须分层；本项目已经这样做 |
| 题目材料按包组织 | [`challenge-1/`](https://github.com/RezaSi/go-interview-practice/tree/cd813828bd4d04acb988033fe3db86d7f450920b/challenge-1) | prompt、模板、测试、提示和学习材料应有稳定版本与来源 |
| 代码相关的 AI Review | [`ai.go:125-160,260-309`](https://github.com/RezaSi/go-interview-practice/blob/cd813828bd4d04acb988033fe3db86d7f450920b/web-ui/internal/services/ai.go#L125-L309) | 追问应结合用户的真实代码，而不是只复述通用 rubric |
| 动态追问与渐进提示 | [`ai.go:311-433`](https://github.com/RezaSi/go-interview-practice/blob/cd813828bd4d04acb988033fe3db86d7f450920b/web-ui/internal/services/ai.go#L311-L433) | 可作为真实训练后“反馈是否过于通用”的对照样本 |
| 社区提交可重判 | [`pr-tests.yml`](https://github.com/RezaSi/go-interview-practice/blob/cd813828bd4d04acb988033fe3db86d7f450920b/.github/workflows/pr-tests.yml) | 题库贡献最终应具备来源、测试和自动复验门，而不是只收 Markdown |

其测试文件公开在每个 challenge 中；`executionMs` 又包含临时目录、模块初始化、依赖下载、编译和测试，不能称为隐藏测试或算法性能实测。进度模型主要来自提交目录、测试结果和 scoreboard；[`user.go:28-59,129-170`](https://github.com/RezaSi/go-interview-practice/blob/cd813828bd4d04acb988033fe3db86d7f450920b/web-ui/internal/services/user.go#L28-L170) 没有提供延迟保持、提示暴露、错误模式或近迁移掌握证据。因此“完成百分比”不能迁移成 Algorithm Coach 的 mastery。

### 不能照搬的边界

1. **许可证不是标准 MIT。** 根 [`LICENSE`](https://github.com/RezaSi/go-interview-practice/blob/cd813828bd4d04acb988033fe3db86d7f450920b/LICENSE) 在 MIT 文本后增加了商业网站排他限制，GitHub API 也识别为 `Other`。本项目只研究公开行为与架构，不复制其代码、题面、测试、提示或资产。
2. **临时目录不是沙箱。** Web runner 使用普通 `exec.Command("go", "test", "-v")`，没有 `CommandContext` 超时、CPU/内存限制或文件/网络隔离；还会根据用户 import 执行 `go get`。其 SECURITY 文档中的隔离声明不能由这段实现支持。
3. **提示允许直接点到完整代码。** 静态提示前进不要求新的用户思考，最后一级会给一行解答；本项目继续保留 reflection gate 和 assistance flags。
4. **公开答案排行榜不适合个人掌握证据。** 提交 PR 与徽章能形成社区循环，但也会暴露答案并鼓励“完成数”；本项目默认让 attempt、答案和画像留在本机。
5. **AI 分数不能成为正确性或 mastery。** Review prompt 只接收标题、代码和自由文本 context，没有 runner 结果与测试输出；解析失败还可能回退成中性 50 分。模型分数只能作为追问素材，不能覆盖 runner 和真人迁移证据。

### 有条件借鉴队列

| 候选能力 | 当前状态 | 真实触发条件 | 最早版本 |
|---|---|---|---|
| 基于用户代码生成追问 | Skill 已能读代码，但未形成专门 schema | v0.2 复盘证明通用追问无法定位思维漏洞 | v0.5，只修这一项 |
| Provider 无关的行为合同 | v0.4 已定义归一化字段 | 两个 Agent 的自然语言不同，需要判断契约是否一致 | v0.4，只比较事实字段 |
| 题目包的来源与版本契约 | 已有稳定 ID、version、原创 MIT 声明 | 真实题目/测试变更导致旧 outcome 无法解释 | v0.5，只修这一项 |
| 贡献题目的自动复验 | 当前仅 6 道内置题 | 首个外部贡献者提交原创题目 | v1.x |
| 公开进度展示 | 当前刻意保持本地私有 | v1 页面只展示脱敏、可核验的聚合证据 | v1.0 页面门 |
| 浏览器 Judge / 多语言执行 | 不在当前产品定位 | direct-skill 工作流经真人验证后仍因本地 runner 无法训练 | 重新立项，不塞入 v0.x |

## 当前对标地图

| 项目 | 本轮用途 | 状态 |
|---|---|---|
| TechSpar | 长期画像、到期复习及其数据一致性反例 | 已固定 commit 并精读 |
| go-interview-practice | 可执行测试、代码相关反馈、社区自动复验及安全反例 | 已固定 commit 并精读 |
| intervyu | 实时面试状态机候选 | 未在本轮重新核验，不进入实现 |
| aural-oss | 平台壳层与未来页面信息架构候选 | 未在本轮重新核验，不进入实现 |
| swe-interview-coach / algo-sensei | Agent 原生训练协议候选 | 未在本轮重新核验，不进入实现 |

后续只有当某个版本门出现对应真实缺口时，才新增一个固定快照；不能为了“持续迭代”无限收集项目。

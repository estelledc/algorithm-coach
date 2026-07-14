# GitHub Pages Brief

## 双轨版本策略

页面版本与产品版本独立：

- `Site 0.0.x`：公开安装入口、工程证据与限制说明。允许在产品验证完成前发布，但必须显示 `Product Prototype v0.1.0` 和 `Learning outcome pending`。
- `Site 1.0.0`：证据完整展示。只有 [`roadmap.md`](roadmap.md) 的 v0.1-v0.5 全部通过后才能发布。

页面服务于一个判断：Algorithm Coach 是否保护独立思考，并留下可迁移的掌握证据。早期站点只能说明设计目标和可复验工程事实，不是“AI 解题器”宣传页，也不能提前回答真人效果问题。

## 与 Jason Hub 的关系

参考 [Jason Hub](https://estelledc.github.io/) 当前的暖色 editorial 语言和 “Evidence over adjectives” 原则。`Site 0.0.1` 固定复用 Jason DS v2.2.0，来源提交为 `981a5b3d9273f874e30b5bcdc4f71a7201b55aed`，并保留 `← Jason Hub` 返回入口；本轮不修改 Jason Hub。

建议视觉约束：

- 暖白纸张背景、白色卡片、深墨色正文、克制的蓝色强调。
- 衬线大标题，中文系统无衬线正文，等宽字体呈现状态、证据编号和命令。
- 内容宽度约 1160px，长文阅读宽度不超过 62ch。
- 以 hairline、留白和轻层级建立秩序；避免荧光 AI 渐变、玻璃卡片和无证据动画。
- 明暗主题共享同一语义 token，不另造一套视觉语言。

## 信息架构

1. **Hero**：中文价值主张、英文短摘要、真实状态标签、安装与 GitHub 入口。
2. **Proof rail**：CI、测试、公开许可证与安装入口的可点击证据；真人 session、隔日迁移和跨 Agent 一致性在获得证据前明确标记为 pending。
3. **Core loop**：`独立尝试 → 分级提示 → 自我解释 → 代码验证 → 错因复盘 → 掌握更新 → 延迟迁移`。
4. **Agent support**：Codex、Claude Code 与 TRAE CN 的安装、调用、共享状态契约与隐私边界。
5. **Product decisions**：默认不直接给答案、提示逐级解锁、代码正确与思维掌握分开评价、LLM 自评不替代 runner。
6. **Evidence**：直达源码、测试、schema、CI 与公开脱敏训练证据。
7. **Limitations**：样本量、题目与语言覆盖、runner 边界、Agent 评价误差和“一题成功不等于掌握”。
8. **Roadmap**：只展示当前版本门和下一条可验收证据。
9. **Footer**：Jason Hub、GitHub、MIT、最后页面审阅日期和 AI 协作说明。

## 证据词汇

- `Prototype`：功能可运行，产品假设仍在验证。
- `Verified`：构建、测试或确定性检查已经通过。
- `Observed`：真实训练中观察到，但不能外推。
- `Maintained`：持续维护，不代表学习效果已证明。
- `Shipped`：公开可用，不表示用户已经掌握算法。

每个数字都要给范围、分母和证据链接。学习效果必须区分当场解出、当场解释、延迟回忆和相似题迁移。状态同时使用文字与视觉，不只依赖颜色。

AI 协作说明：用户负责目标、真实训练和最终判断；Agent 负责提问、结构化反馈、工具执行与状态维护。

## Site 0.0.1 发布内容

- 单页静态 HTML/CSS，不增加前端框架或运行时依赖。
- 页面展示 `Site 0.0.1`、`Product Prototype v0.1.0` 与 `Learning outcome pending`。
- 公开完整安装步骤、三种 Agent 的启动方式、45–60 分钟训练方法与隔日迁移要求。
- 公开 6 道原创题、Python runner、非沙箱、状态不支持并发写入等限制。
- Git 标签使用 `site-v0.0.1`，与产品标签隔离；线上验收成功后才创建 prerelease。

## 可访问性与上线门

- `lang="zh-CN"`、唯一 `h1`、skip link 与语义化 `header/nav/main/footer`。
- 交互目标至少 44px；明确 `:focus-visible`；移动导航有可读 label。
- 支持 `prefers-reduced-motion`、`prefers-reduced-transparency` 与 `prefers-contrast: more`。
- 不使用 `transition: all`、全局极短动画清零或只靠颜色表达状态。
- 检查 760px 与 440px 两级响应式。
- canonical、description、Open Graph、Twitter Card 与 JSON-LD 完整。
- 自动可访问性扫描无 serious/critical 问题，Lighthouse accessibility 至少 95。
- 公开扫描禁止凭证、公司标识、个人训练数据和本机绝对路径。
- Pages workflow 成功且 live URL、资源、主要 CTA 真实可访问后才算发布完成。

# TechSpar 深入研究与迁移决策

## 结论

TechSpar 最值得研究的不是页面或 Agent 数量，而是“训练证据 → 双轴画像 → 到期复习 → 下一轮训练”的闭环。固定审计版本为 [`63b30ba`](https://github.com/AnnaSuSu/TechSpar/commit/63b30baeb5b672c883d113b81443d6b75f36ec21)。

更准确的定位是“较完整的产品化原型”。公开仓库的核心记忆、向量、SM-2 与 LangGraph 路径缺少专项测试，CI 也没有运行现有 unittest，因此不能仅凭代码规模称为“生产级、经生产验证”。

## 许可与独立实现边界

审计 commit 的 [`LICENSE`](https://github.com/AnnaSuSu/TechSpar/blob/63b30baeb5b672c883d113b81443d6b75f36ec21/LICENSE) 是 CC BY-NC 4.0。Algorithm Coach 没有复制 TechSpar 的代码、题库、提示词、测试或资产；下文“研究/改造”只表示从公开架构中提炼问题和设计约束，再以自己的数据模型、实现和测试独立完成。Algorithm Coach 自身代码与原创内容按 MIT 发布。

## 已核验、可以独立借鉴

| 模式 | TechSpar 证据 | 本地 A0 的改造 |
|---|---|---|
| 知识与表现双轴分离 | [`memory.py:28-33,72-124,145-168`](https://github.com/AnnaSuSu/TechSpar/blob/63b30baeb5b672c883d113b81443d6b75f36ec21/backend/memory.py#L28-L168) | `profile.knowledge` 与 `profile.thinking` 物理分离 |
| 先抽取，再对事实做操作 | [`memory.py:647-903,1403-1484`](https://github.com/AnnaSuSu/TechSpar/blob/63b30baeb5b672c883d113b81443d6b75f36ec21/backend/memory.py#L647-L903) | A0 不接 LLM，直接从 judge 和 rubric 产生稳定的 ADD/UPDATE/IMPROVE 事件 |
| 薄弱点与到期复习驱动选题 | [`topic_drill.py:43-151`](https://github.com/AnnaSuSu/TechSpar/blob/63b30baeb5b672c883d113b81443d6b75f36ec21/backend/graphs/topic_drill.py#L43-L151) | `next` 先选到期 skill，再选未见近迁移题 |
| 简单批处理不需要状态机 | [`topic_drill.py:1,43-50,176-178`](https://github.com/AnnaSuSu/TechSpar/blob/63b30baeb5b672c883d113b81443d6b75f36ec21/backend/graphs/topic_drill.py#L1-L50) | A0 使用普通函数；只有跨天可恢复模拟面试才考虑 LangGraph |
| 向量索引只是加速层 | [`vector_memory.py:1-7`](https://github.com/AnnaSuSu/TechSpar/blob/63b30baeb5b672c883d113b81443d6b75f36ec21/backend/vector_memory.py#L1-L7) | A0 数据量很小，直接用稳定 ID；不引入 embedding |

## 不能照搬

1. **画像写入不够稳。** `profile.json` 使用普通 `write_text`，锁只在单进程内；本地 A0 用同目录临时文件、`fsync` 和 `os.replace` 原子替换。
2. **fallback 范围有限。** 确定性 fallback 只覆盖 Stage 2 的部分解析失败，不能把它描述成整个记忆链路的兜底。
3. **向量维度保护并不完整。** 查询维度不匹配能返回 no-match，但混合维度行可能先在 `np.stack` 失败；小规模本地画像无需承担这类复杂度。
4. **向量缓存并非完全可重建。** 模型切换后部分历史 session/insight 不会从 profile 恢复；A0 的 profile 必须能从每个 attempt 的 `outcome.json` 完整重建。
5. **算法正确性缺少事实层。** TechSpar 的专项训练主要是自然语言问答；算法教练必须先看代码执行和测试，再看思维解释。
6. **掌握度混入题目难度。** TechSpar 用难度乘正确度形成当轮 mastery，导致简单题全对仍可能只有低分；A0 将阶段、调度置信度与 difficulty frontier 分开。
7. **SM-2 正向闭环缺稳定锚点。** 到期 weak point 被注入出题 prompt，但生成题没有稳定的 target weak-point ID；答对时评估常返回 `weak_point=null`，写回便不会推进复习。A0 在题目生成时固定 `target_skills`，无论答对或答错都按同一 ID 更新。

TechSpar 的 SM-2 还是一个变体：0-10 到 quality 的映射跳过 1，前两次成功间隔是 1/3 天而不是经典 1/6 天。本项目也把具体间隔视为工程启发式，后续只能用个人训练数据校准。

## 为什么训练协议必须多于“写出 AC 代码”

像健身时只记录“杠铃举起来了”，无法知道动作是否变形；算法 AC 也无法证明你能在新题中重建方法。因此每题必须留下：

1. 题意与约束复述。
2. 暴力解和重复工作。
3. 不变量或状态定义。
4. 正确性论证与反例。
5. 代码测试、修复次数与 bug。
6. 复杂度和替代方案。
7. 延迟后的变式迁移。

检索练习通常比重复阅读更利于延迟保持，间隔效果又依赖目标保持时长；完整样例逐步渐隐到独立练习有助于近迁移。把这些研究迁移到算法训练是设计推论，不代表 1/3/7/14 天或提示权重已经得到本项目实证：

- [Roediger & Karpicke：检索练习与延迟保持](https://pubmed.ncbi.nlm.nih.gov/16507066/)
- [Cepeda 等：间隔练习元分析](https://pubmed.ncbi.nlm.nih.gov/16719566/)
- [Renkl 等：worked-example fading](https://doi.org/10.1080/00220970209599510)
- [Ericsson 等：刻意练习](https://doi.org/10.1037/0033-295X.100.3.363)
- [IES 学习实践指南](https://ies.ed.gov/ncee/wwc/Docs/PracticeGuide/20072004.pdf)

## A0 数据流

```text
题库中的稳定 problem/skill ID
             ↓
        attempt.md + solution.py
             ↓
  本地 runner 的事实结果 + 人工 rubric
             ↓
       immutable outcome.json
             ↓
 profile.knowledge / profile.thinking / review_queue
             ↓
     到期 skill 对应的未见变式题
```

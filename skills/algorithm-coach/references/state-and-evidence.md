# 状态与证据

## 目录

1. [源真相](#源真相)
2. [知识轴](#知识轴)
3. [思维轴](#思维轴)
4. [阶段门](#阶段门)
5. [复习调度](#复习调度)
6. [Debrief 字段](#debrief-字段)

## 源真相

每个 `.coach/attempts/<attempt-id>/` 包含：

- `attempt.md`：用户手写推理、反例、复杂度和 teach-back。
- `solution.py`：本次代码。
- `session.json`：提示、提交次数和过程状态。
- `judge-*.json`：每次 runner 的代码哈希与测试事实。
- `evidence.json`：最终人工 rubric 的快照。
- `outcome.json`：完成事件，不再修改。

`profile.json` 是派生视图，可由所有 `outcome.json` 重建。若 outcome 已写而 profile 更新失败，执行 `rebuild`。

## 知识轴

`profile.knowledge[skill_id]` 只描述“会不会”：

- `stage`：阶段门。
- `confidence`：调度启发式，不是真实掌握率。
- `difficulty_frontier`：独立成功过的最高难度，和 mastery 分开。
- `evidence`：支持当前判断的 attempt ID。
- `unstable`：最近是否失败，失败不会抹去历史阶段。

题目在生成时携带稳定 `target_skills`。无论答对或答错，都用这些 ID 更新复习，不用评估后的自由文本或 embedding 猜回去。

## 思维轴

`profile.thinking` 只描述“怎么思考和表达”，固定四个 namespace：

- `reasoning`：推导、瓶颈、不变量和正确性论证。
- `verification`：反例、边界测试和诊断。
- `communication`：结构与清晰度。
- `metacognition`：自评校准和是否如实标记帮助。

稳定模式使用 `<namespace>.<snake_case>` ID，并执行 `ADD/UPDATE/IMPROVE`。每条例子必须引用 attempt ID；描述首次创建后不被新措辞覆盖。

## 阶段门

```text
unseen → exposed → scaffolded → independent → retained → transferable
```

- `exposed`：做过或看过完整思路。
- `scaffolded`：借助 L3/L4 结构提示完成。
- `independent`：L0/L1、未补码、测试通过，且不变量/正确性 rubric 达标。
- `retained`：已有 independent 后，至少隔 1 天再次闭卷独立成功。
- `transferable`：至少隔 1 天，在 near/mixed/far transfer 中独立成功。

完整思路、AI 补码、外部答案、同题紧邻重做只能增加 exposure；即时复述不能提升 retained。

## 复习调度

调度使用 SM-2-inspired 启发式：失败回到 1 天；成功从 1、3 天逐步增长。它不是认知真相，也不是经典算法的严格复现。

质量由 runner 和过程证据共同决定：

- 测试失败最多 quality 2。
- L3/L4 最多 quality 3。
- L5、完整题解或 AI 补码最多 quality 2。
- 无提示测试通过且 reasoning 达标，才可能 quality 4-5。

时间流逝只让条目“到期”，不会自动降低 mastery。一次失败把技能标成 unstable，但不清零既有独立或迁移证据。

## Debrief 字段

使用 attempt 目录中的 `debrief.example.json`。必须填写：

- `confidence_before/after`：0.0-1.0。
- `full_solution_seen`、`ai_code_inserted`、`external_resource_used`：如实标记帮助。
- `self_generated_tests`：至少一个用户先想到的边界测试。
- `scores`：0-4，覆盖 framing、brute force、invariant、correctness、complexity、edge cases、communication。
- `reflection.root_cause`：失败或修复的根因；无失败时写最险的误区。
- `reflection.next_rule`：下次可执行的提醒。
- `reflection.transfer_plan`：准备如何在变式中验证。

Agent 只能根据用户实际回答填写。没有回答时保持低分或继续追问，不能为了完成流程补造证据。

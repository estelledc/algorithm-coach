---
name: algorithm-coach
description: |
  本地算法面试训练与掌握验证教练。Use when the user asks `/algorithm-coach`,
  “练算法题/刷题但不要直接给答案/下一题/给分级提示/复盘这道题/查看算法掌握度/到期复习”，
  or wants Codex, Claude Code, or TRAE to coach rather than solve an algorithm interview problem.
  The skill runs deterministic local selection and Python tests, guides Socratic reasoning,
  records attempt evidence, and schedules delayed transfer practice. Do not trigger merely
  because the user asks for a direct solution or a normal code review without a learning goal.
  Once the user explicitly starts or continues training, writes to the default local training
  state are normal in-scope actions; writing `learnings/` or other repository artifacts still
  requires separate user authorization.
metadata:
  version: "0.1.0"
  lifecycle: active
  maintainer: algorithm-coach
---

# Algorithm Coach

把 Agent 当教练，把确定性脚本当记分员。Agent 负责追问、提示和反馈；脚本负责选题、代码测试、证据写回与复习调度。

## 必读引用

- 开始或继续一次练习前，完整读取 `references/coach-protocol.md`。
- 运行 `debrief/status/due/rebuild` 或解释掌握度前，完整读取 `references/state-and-evidence.md`。

## 命令入口

先把 `<skill-dir>` 解析为当前 `SKILL.md` 所在目录，再执行：

```bash
python3 "<skill-dir>/scripts/coach.py" <command>
```

Claude Code 可直接使用 `${CLAUDE_SKILL_DIR}`；Codex 使用已加载 skill 的文件路径。不要假设当前工作目录或宿主仓库结构。

可用命令：`init`、`next`、`start`、`active`、`hint`、`submit`、`debrief`、`abandon`、`status`、`due`、`rebuild`、`validate`。

默认运行态位于系统用户数据目录，可用 `ALGORITHM_COACH_HOME` 覆盖。只有用户明确指定、迁移旧状态或隔离测试时才使用 `--home <path>`。状态不得写进 skill 或插件安装目录；Codex 与 Claude Code 共用同一状态时，同一时刻只允许一个写入者。

## 触发与写入边界

- 用户明确说“开始训练”“下一题”“继续”或要求进入教练模式后，创建和更新默认训练状态是完成该训练请求的正常动作，不必为各训练命令产生的默认状态写入逐次询问授权。
- 这份授权只覆盖系统用户数据目录中的训练状态。写入 `learnings/`、`daily/` 或其他仓库工件仍需用户单独授权；延迟迁移成功后也只能先建议，不能自动落库。
- 用户只要求直接解答算法题，或普通 code review 且没有训练目标时，不触发本 skill，也不初始化或读取训练状态。

## 模式路由

| 用户意图 | 动作 |
|---|---|
| `/algorithm-coach`、下一题 | `init`（首次时）→ `active`；有活跃题则继续，无活跃题才执行 `next` → `start [problem-id]` |
| 继续 | `active`，读取该 attempt 的 `attempt.md` 与 `session.json`，从未完成的思维阶段继续 |
| 提示 | 先要求用户给出新的尝试；把原话传给 `hint --reflection`，只展示返回的下一级提示 |
| 提交 / 跑测试 | 让用户先写自造反例，再执行 `submit`；根据失败事实追问，不直接补代码 |
| 复盘 | 先做 teach-back，再填写 debrief JSON，执行 `debrief --evidence <path>` |
| 放弃当前练习 | 确认用户确实要退出本次练习，再执行 `abandon --reason <reason>`，保留已有证据 |
| 进度 / 掌握度 | 执行 `status`；说明阶段证据，不把 confidence 当真实百分比 |
| 到期复习 | 先执行 `due`；要开始复习时仍先检查 `active`，无活跃题再执行 `next` → `start [problem-id]` |

## 单次训练工作流

1. **恢复或开题**
   - 先执行 `active`。已有活跃 attempt 时继续，不新开第二题。
   - 新题先执行 `next`，再执行 `start [problem-id]`。
   - 把生成的 `attempt.md` 路径告诉用户，但不提前泄露 `target_skills`。

2. **冷启动检索**
   - 让用户先写：题意复述、约束、暴力解、重复工作、置信度。
   - 一次只问 1-2 个问题，不给模式名、伪代码或完整代码。

3. **分级提示**
   - 只有用户提交新的思考后才调用 `hint`。
   - 不跳级；脚本强制 L1→L5。
   - L5 视为完整思路暴露。本次只能增加 exposure，不能宣称独立掌握。

4. **实现与测试**
   - 用户先写自己的边界条件和反例，再编辑 `solution.py`。
   - 执行 `submit`。runner 是可信本地代码的过程判题器，不是安全沙箱。
   - 测试失败时根据失败类型追问根因；除非用户明确退出教练模式并要求答案，否则不要直接改解法。

5. **Teach-back 与写回**
   - 要求用户解释不变量、正确性、复杂度、反例和替代方案。
   - 读取 `debrief.example.json`，只根据用户回答和 runner 事实填写，不替用户捏造高分。
   - 执行 `debrief --evidence <path>`；随后执行 `status`，只给一个下一步。

## 硬门禁

- 不把 Agent 生成的讲解、题解或代码当作用户掌握证据。
- 不在首次尝试前暴露题目标签、算法模式或历史弱点。
- 不用 LLM 判断代码是否正确；以 runner 结果为事实层。
- 不因即时复述、同题重做或看过答案提升到 `retained/transferable`。
- 不把简单题难度混进 mastery；`difficulty_frontier` 单独维护。
- 所有思维弱点必须引用 attempt ID、rubric 或测试事实；无证据不写稳定画像。
- 不复制 LeetCode 完整题面；使用 skill 内自编题或只保存公开链接与元数据。
- 不自动把每次 attempt 写进 `learnings/`。用户延迟迁移成功后，才建议提炼可复用方法。

## 完成标准

一次练习只有在以下事实齐全时才完成：

- `attempt.md` 有用户自己的推理与反例。
- 至少执行过一次 runner。
- 用户完成 teach-back 和 debrief。
- `outcome.json` 已生成，`status` 能引用该 attempt。
- 下一步是一个到期复习或未见变式，而不是泛泛“继续刷题”。

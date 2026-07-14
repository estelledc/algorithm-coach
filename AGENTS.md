# Algorithm Coach Agent Guide

- 中文环境；结论先行，列表优先，不用装饰性表达。
- 唯一 skill 源码是 `skills/algorithm-coach/`；两个 plugin manifest 只做分发。
- 开始写入前检查工作树，保留用户改动，不宽泛暂存。
- 不提交个人训练状态、attempt、答案代码或画像；默认状态位于系统用户数据目录。
- 不复制 LeetCode 完整题面、隐藏测试或第三方受限内容；题库只收原创或明确可再分发内容。
- 不把 Agent 生成的答案、讲解或代码记作用户掌握证据。
- runner 不是安全沙箱，只运行可信的本地 Python。
- 修改 skill、脚本、题库或 manifest 后运行 `make check`。
- 修改阶段门、调度或证据 schema 时补测试，并在 `docs/roadmap.md` 记录迁移影响。

# Changelog

本项目遵循 [Semantic Versioning](https://semver.org/)。学习效果证据与工程版本分开记录；版本号不等于掌握度。

## [Site 0.0.1] - 2026-07-14

### Added

- 发布无框架 GitHub Pages 单页站点，提供安装、训练闭环、Agent 调用方式、工程证据与已知限制。
- 固定复用 Jason DS v2.2.0，并记录来源提交与二级样式命名空间。
- 增加标准库站点验证器、`make site-check` 与固定 SHA 的 GitHub Pages workflow。
- 页面明确区分 `Site 0.0.1`、`Product Prototype v0.1.0` 和 `Learning outcome pending`。

### Verification

- 本地与线上 Lighthouse Accessibility 均为 100。
- Python 3.10 / 3.13 CI、23 项 pytest、仓库契约、站点契约和 CLI smoke 全部通过。
- 正式页面、CSS 资源、canonical、GitHub 与 Jason Hub 入口完成 live smoke。

## [0.1.0] - 2026-07-14

### Added

- 面向 Codex 与 Claude Code 的同源 `algorithm-coach` skill。
- 6 道原创算法练习、5 级提示、本地 Python runner 与复盘模板。
- 知识阶段、思维证据、到期复习和画像重建。
- direct-skill 安装器、双插件清单、CI、可移植性与行为门禁测试。
- TechSpar 与 go-interview-practice 的固定快照研究和独立实现边界。

### Known limitations

- 学习效果仍待真人训练和隔日近迁移验证。
- runner 不是安全沙箱，只能执行可信的本地 Python。
- 安装器当前主要在 macOS 与 Linux 的 symlink 工作流中验证。
- 同一状态目录不支持多个 Agent 并发写入。

[0.1.0]: https://github.com/estelledc/algorithm-coach/releases/tag/v0.1.0
[Site 0.0.1]: https://github.com/estelledc/algorithm-coach/releases/tag/site-v0.0.1

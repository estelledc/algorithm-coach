# Security Policy

## Supported version

当前只维护最新发布版本。

## Runner boundary

Algorithm Coach 的 runner 使用超时子进程执行 Python，但它不是安全沙箱：

- 只运行你自己编写并信任的代码。
- 不要用它执行来自 issue、pull request 或陌生来源的解答。
- runner 不能阻止文件、网络、进程或其他系统资源访问。
- 个人 attempt、代码与画像默认只保存在本机状态目录，不应提交到公开仓库。

发现安全问题时，请使用仓库的私密漏洞报告入口；不要在公开 issue 中附带可利用细节或个人训练数据。

# vls-patches

ValleyServer 3.1.3 累积补丁与自动更新仓库（非官方发行）。

- [正式补丁下载（Releases）](https://github.com/Lazy0721/vls-patches/releases)
- [安装及使用说明](UPDATER.md)
- [更新日志](CHANGELOG.md)
- [最新版本清单与 SHA256](latest.json)
- [最新自动更新脚本](vls-update.py)
- [许可证](LICENSE)

每个 ZIP 仅包含 ValleyServer.dll、版本 patch、ProtocolTests.cs。ZIP 仅作为正式 Release 附件发布，不纳入 Git 文件树或提交历史。公开仓库使用 `setup --public` 无需令牌；私有仓库仍支持只读令牌。启动器读取版本清单并下载对应 Release 附件，校验 ZIP / DLL SHA256。

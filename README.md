# vls-patches

ValleyServer 3.1.3 累积补丁与自动更新仓库（非官方发行）。

- [正式补丁下载（Releases）](https://github.com/Lazy0721/vls-patches/releases)
- [安装及使用说明](UPDATER.md)
- [更新日志](CHANGELOG.md)
- [最新版本清单与 SHA256](latest.json)
- [最新自动更新脚本](vls-update.py)
- [许可证](LICENSE)

每个服务端 ZIP 仅包含 ValleyServer.dll、版本 patch、ProtocolTests.cs。ZIP 仅作为正式 Release 附件发布，不纳入 Git 文件树或提交历史。公开仓库使用 `setup --public` 无需令牌；私有仓库仍支持只读令牌。启动器读取版本清单并下载对应 Release 附件，校验 ZIP / DLL SHA256。

## 可选客户端 Mod

[下载 VLS Client 1.1.4](https://github.com/Lazy0721/vls-patches/releases/tag/client-v1.1.4)（SMAPI 4.5.1 或以上，游戏 1.6.15）。解压到游戏的 `Mods/VLS.Client/`，移除旧 VLS AccountLink 和 VLS Client Enhancements 文件夹并保留原配置。无需手动填写服务器 IP；连接支持 VLS 的服务器时自动识别，后续已签名更新通过游戏连接接收，正常退出游戏后替换，下次启动生效。无法直接访问 GitHub 的客户端也可通过服务器接收。旧服务器仍可用指定 IP 兼容模式。

- [客户端签名更新清单](client-latest.json)（与服务端 latest.json 独立）
- `vls_id`：本地显示平台账号标识；`vls_update`：查看更新状态或请求再次检查。
- 客户端账号标识不是密码学认证，只连接可信服务器；可在配置中关闭 AutoAccountLink/AutoDetectServer/AutoUpdate。原版客户端仍然可以联机。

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

[下载 VLS Client 1.1.11](https://github.com/Lazy0721/vls-patches/releases/tag/client-v1.1.11)（SMAPI 4.5.1 或以上，游戏 1.6.15）。解压到游戏的 `Mods/VLSClient/`，移除旧 VLS AccountLink 和 VLS Client Enhancements 文件夹并保留原配置。无需手动填写服务器 IP；连接支持 VLS 的服务器时自动识别，1.1.11 需要手动替换（关闭游戏、移除旧 VLSClient 或 VLS.Client，保留 config.json），后续已签名更新通过游戏连接接收，正常退出游戏后替换，下次启动生效。无法直接访问 GitHub 的客户端也可通过服务器接收。旧服务器仍可用指定 IP 兼容模式。

- [客户端签名更新清单](client-latest.json)（与服务端 latest.json 独立）
- `vls_id`：本地显示平台账号标识；`vls_update`：查看更新状态或请求再次检查。
- 客户端账号标识不是密码学认证，只连接可信服务器；可在配置中关闭 AutoAccountLink/AutoDetectServer/AutoUpdate。原版客户端仍然可以联机。

## Web 观战（R18）

控制台输入 `webspectate on` 获取仅用于管理员的临时链接，使用 SSH 本地转发 `ssh -N -L 127.0.0.1:24643:127.0.0.1:24643 用户@服务器`，在本地打开该链接。不要公开端口或分享令牌；`webspectate off` 撤销访问。精确工具动作、进食、举物、菜单/箱子和本地小动物观战建议安装 VLS Client 1.1.11；普通玩家无需安装。网页显示为服务器游戏状态的重建，并非客户端屏幕录制。

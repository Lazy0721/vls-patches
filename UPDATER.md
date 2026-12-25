# VLS 3.1.3-r7 — 安全自动更新

同一份 DLL 包含 r1–r3（say、addcabin、npcmap）和 r4（hostadmin、hostaction、游戏聊天栏 !joja / !community）。适用于 ValleyServer 3.1.3 / Stardew Valley 1.6.15。自定义补丁，不是官方发行；r4 调整了构建版本显示，不再显示默认 v1.0.0。

## r7 新增：公开或私人仓库自动更新

自动更新器与 VLS 本体之间使用本地文件握手，不开放新的公网端口。不覆盖存档、config.json、Content 或其它 DLL，每一轮只替换 ValleyServer.dll。直接从旧版启动 r7 需要一次手动安装，之后才会自动更新。

### 初次安装（正式 Release 附件）

先让所有玩家退出、VLS 控制台 stop。下载 [正式 r7 ZIP](https://github.com/Lazy0721/vls-patches/releases/tag/v3.1.3-r7) 和仓库根目录最新 [vls-update.py](vls-update.py)，以 valley 用户上传到家目录。ZIP 只有 DLL、patch、CS，更新器单独下载。执行：

```bash
mkdir -p ~/vls-r7
unzip ~/VLS-3.1.3-r7.zip -d ~/vls-r7
cd ~/vls-r7
sha256sum ValleyServer.dll
cd ~/valleyserver
cp -a ValleyServer.dll "ValleyServer.dll.before-r7-$(date +%Y%m%d-%H%M%S)"
cp ~/vls-r7/ValleyServer.dll .
cp ~/vls-update.py .
```

确保文件属于 valley，停止运行后才替换。

公开仓库无需令牌，进入 Linux 终端（替换 owner/name 和存档名）：

```bash
cd ~/valleyserver
python3 vls-update.py setup --public --repo owner/name --save '实际存档文件夹名称'
```

如果使用私有仓库，去掉 `--public` 并按提示输入仅限该仓库 Contents: Read-only 的 fine-grained token；令牌保存在 ~/.config/vls-updater/token，权限 600。首次 setup 自动检查正式 Release 与本地 DLL，无需 bootstrap.json。验证连接：

```bash
python3 vls-update.py check
```

以后在原来的 tmux 会话启动，但使用新命令：

```bash
cd ~/valleyserver
python3 vls-update.py run
```

VLS 控制台仍然可以照常输入 help、status、save、stop，以及游戏聊天栏指令。Ctrl+B、D 离开 tmux 保持运行。手动 stop 会正常退出更新器，不会自动重启。

### 如何自动更新

1. GitHub Releases 发布 ZIP 附件；仓库只保存文本清单 latest.json（同一上游 3.1.3，revision 严格递增，附件名 VLS-3.1.3-rN.zip）。启动器按版本标签查询 Release，随后下载并校验对应附件。
2. 启动器每 300 秒查一次清单，检测到更新后下载 ZIP，核对 ZIP 和 DLL 两份 SHA256。
3. 服务器确认所有玩家下线、无过夜或剧情和待处理的社区工程申请，正常保存并创建 pre-update 存档备份，关闭网络。
4. 启动器确认安全停机握手后备份旧 DLL、原子替换并启动原存档；新版本必须回报版本和真实加载的世界，验证后才开始处理客户端连接。
5. 启动失败恢复旧 DLL，尝试重启；旧版也失败则停服报告。保存或备份失败时不会替换。如果下载失败，继续运行旧版。
6. 更新期间不会回退存档；备份保存在原 VLS backups 下，旧 DLL 放在 ~/.local/state/vls-updater/dll-backups。

该脚本信任用户指定的仓库，校验哈希用于防止误传与下载损坏，并不代替发布账号的安全。服务器只读令牌不会传入游戏进程。每次以后升级只安装 DLL，启动器协议需要保持兼容，脚本自身更新需单独操作。

测试：真实源码编译无警告；通过自动更新版本及存档握手参数测试；Python 模拟完整升级与故障回退、ZIP/DLL 校验、事务恢复。尚未在用户真实 ECS 上自动升级，先安装 r7 并确认启动与连接，等下一次实际补丁再验证升级。不会用假的新版本触发正式服更新。


## r11 可选 AccountLink 客户端自动绑定

- 使用另行提供的 VLS AccountLink SMAPI 客户端，解压到本机游戏 Mods，配置指定 IP 地址与 UDP 端口。
- Mod 只在连接该端点时读取本机原版 SDK 的非零数字用户标识，并通过原版 PlayerIntroduction 发送；本地控制台 vls_id 可查询自己的标识。
- 首次加入未绑定且已经创建的角色时自动绑定；新建角色待角色创建完毕才绑定。取消建角不占号。
- 已有绑定不能被自动覆盖，不匹配会拒绝加入。请确保未绑定的旧角色由其真实持有者首次连接；管理员可使用 r9 的 account clear/bind。
- 新自动绑定随正常存档保存；当服务器无人在线且仍未保存时自动保存一次，不启用周期存档。
- 这是客户端声明而非平台服务端认证，不能抵抗恶意改造客户端。没有该 Mod 的客户端继续兼容。

## r10 保存与恢复游戏时间

- 每次正常存档将当天时刻写入同一原版存档 CustomData，不另外定时存档。
- 自动更新或重启读取同一世界、同一日期的快照，恢复游戏时刻；过夜仍从 06:00 开始。
- 旧版本第一次升级到 r10 时没有时钟快照，建议先记录 status 的日期与时刻，升级后如需修正使用 setdate 当前季节 当前日 时间，并执行 save。
- 后续保存会将时刻一同写入存档与备份。导入无快照的原版旧档、错误或不匹配快照仍正常以 06:00 启动。

## r9 原版账号标识（不需要客户端插件）

在 VLS 控制台：

```text
account list
account show 123456789
account bind 123456789 Steam_123456 --confirm
account clear 123456789 --confirm
```

示例编号和账号标识均为虚拟值，以实际输出为准。使用 `account list` 列出人物与绑定状态；`account show` 查看保存的原版标识。绑定须使用该玩家真实的原版 Steam/GOG SDK 用户标识，而不是角色 ID、昵称或随意猜测的 SteamID 格式。直连无法自动获取可验证的账号标识，空值需管理员手动绑定。

去掉 `--confirm` 可预览。修改前全部玩家下线、自动存档及备份，修改后自动保存。clear 不删除人物、物品、进度、小屋或角色权限。隐藏服务端房主不在农工账号操作范围。玩家重新连接后看到最新绑定状态。

校验在玩家加入之前进行，只允许已绑定的角色报送同样标识，并保持会话中的标识不被同步数据覆盖。原版客户端自身会锁定不属于当前 SDK 账号的角色；但 IP 直连数据不是平台签名身份，不能防止修改客户端的伪造。仅适用于可信私人联机，切勿将其当作真正账号认证。

## r6 新增

- 游戏聊天栏 !help 改成短行，权限集中展示，指令与动作分开。
- 每次成功进入游戏后，约 3.5 秒仅向该玩家发送一次：在聊天输入 !help 查看指令。重连时重新提示，断开会取消待发送提醒。
- 新增超级管理员，继承 joja 和 community 权限，但不是游戏真实房主，也没有 Linux 或任意 VLS 控制台权限。
- 只允许在 VLS 控制台授予、撤销 super；普通 all 仍仅 joja + community，不会自动获得超管。

### 授权超级管理员（服务器控制台）

例：授权某个角色（将示例编号换成真实编号）：

```text
hostadmin grant 123456789 super
hostadmin list
```

撤销：hostadmin revoke 123456789 super。

其他角色请按实际 status 输出的 ID 授权，默认没有超级管理员。角色 ID 不是账户认证；仍然只适合可信私人服务器。

### 超管游戏内指令

| 指令 | 用途 |
|---|---|
| !admin | 查看超管帮助 |
| !admin status | 当前存档、时间、在线人数、天气 |
| !admin players | 当前在线角色名称与 ID（不显示公网 IP） |
| !admin save | 手动存档 |
| !admin backup | 存档并生成压缩备份 |
| !admin announce 消息 | 全服聊天栏公告（最多160字符） |
| !admin kick 人物ID | 预览踢人 |
| !admin kick 人物ID confirm | 30秒内确认踢人；可重连，不可踢自己或其他超管 |
| !admin grants | 查看当前世界角色委托权限 |
| !admin grant 人物ID joja或community或all | 授权普通委托权限 |
| !admin revoke 人物ID joja或community或all | 撤销普通委托权限 |

超管也可使用 !joja、!community 及对应确认、查询、取消指令。未授权玩家不能运行 !admin 操作，游戏内不允许授予或撤销 super，也没有刷物品、改钱、删档、停服或任意控制台命令转发。保存/备份操作至少间隔30秒；公告至少间隔5秒。

实际加入者欢迎提示、帮助排版、超管命令的最终客户端显示仍需玩家联机验证。编译和权限继承、禁止越权、踢人限制、欢迎队列及历史协议回归测试通过。

## r5 新增

- 游戏内输入 !help：任何玩家都能查看中文命令列表、各自权限、确认与取消方法；只向请求者发送。重复请求有 3 秒间隔。
- NPC Map Locations 悬停名称默认简体中文。优先读取游戏 Content 自带 zh-CN 的角色显示名；如果缺少中文资源，常见原版 NPC 使用中文回退名称。内部 NPC ID 完全保留，不影响头像和地图位置。
- VLS 控制台 npcmap language zh / npcmap language en 可切换中文或英文名字；该设置保存到 config.json 的 World.NpcMapLanguage。切换后自动刷新名字。旧配置默认 zh。
- 用户已确认 r3 的 NPC 位置同步实机可用；此次仅修复显示名。全部前版功能继续保留。

## 安装

参见本页顶部的初次安装步骤。先使用复制的测试档，不要在唯一正式世界首次试验 Joja 路线切换。

## 权限（VLS 控制台）

默认无人有委托权限。根据当前世界 ID 和已有农工角色 ID 授权，不按昵称。它不把角色变成真正房主，也不允许随意作弊、踢人或删档。VLS 原有角色登录认证不因本补丁变强；仅用于可信私人服务器，确保角色不被陌生连接占用。

人物编号示例：123456789（使用 status 确认自己实际的角色 ID）。

```text
hostadmin grant 123456789 all
hostadmin list
```

权限：joja（会员）、community（潘姆新房及小镇捷径）、all（以上两项，不是超级管理员）。可对任意已有农工分别授权。

仅授权 Joja：hostadmin grant 123456789 joja。
撤销：hostadmin revoke 123456789 all。
角色和世界不匹配时拒绝；授权保存到 config.json 的 HostDelegates。

## 游戏聊天栏

```text
!joja
!joja confirm

!community
!community confirm
!community status
!community cancel
```

第一条预览，60 秒内确认才执行。不是原版 NPC 对话按钮，需要用聊天栏；后续若要恢复原版交互，需要另做 SMAPI 客户端插件。

Joja 条件：原版社区中心前置事件、社区中心未完成、未购买或待生效、付款人余额达到 5000g。通过原生队伍钱包扣费并派发 JojaMember 邮件，过夜生效。全农场永久切换 Joja 路线，不是个人会员。不够钱不会购买，不会重复扣费。

社区升级：
- 主农舍需达到最高升级等级（3），小屋升级不等于主农舍升级。
- 原版社区中心完成或 Joja 会员生效，罗宾其他工程不在施工中。
- 先潘姆新房（500000g + 950 木材），再小镇捷径（300000g），均为三天施工。
- 材料必须在申请人的背包内，不扫描公共箱子；共享钱包扣团队金币，独立钱包只扣申请人。
- 潘姆新房确认后进入队列：10 分钟内所有人下线，服务器从断开连接后保存的角色背包安全扣除木材、启动工程。期间不要消耗木材和钱。
- 小镇捷径没有木材，确认后可在线购买。排队期间 status 查询，cancel 取消，未扣费。过期、改权限、重启进程或条件不满足时，不办理。排队状态仅在内存中。
- 购买前自动存档并备份，成功自动保存。异常时停服保护购买前状态，必要时恢复备份。

所有玩家退出后，也可由 VLS 控制台操作：

```text
hostaction joja 123456789
hostaction joja 123456789 --confirm
hostaction community 123456789
hostaction community 123456789 --confirm
```

要求付款角色已获授权，使用该角色的资金/物品。原版条件不满足则拒绝。

## 主屋

隐藏房主继续使用主农舍；可作为公共仓库或公共客厅。本补丁不修改主屋归属、家具布局或角色 homeLocation，也不主动修改任何正式档。

## 测试边界

.NET 8 编译 0 警告、0 错误；通过现有 r3 指令、SMAPI 协议回归、聊天命令解析、默认未授权、世界/角色/动作权限匹配、原版共享及独立钱包实际 API 的扣费测试（隔离最小对象）。已从游戏程序集核对 Joja、社区升级原版流程。

新增 !help 权限列表和中文名称解析测试也通过；尚未在实际服务器及客户端完成 Joja 过夜、社区升级三天施工、聊天确认与离线队列实机验证。先用测试档，如失败保留日志并检查购买前备份。DLL 回退不会自动撤销已经发生的世界变化。

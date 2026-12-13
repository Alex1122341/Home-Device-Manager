# HDM / OneControl · 双入口隔离候选

**[台灯 Matter 实验](docs/matter-lamp.md)** · MatterLamp.cmd · 仅本机单台设备。

**家庭设备档案**　完成基础安装后，把 onecontrol/deployment/lab_example.json 复制到 %LOCALAPPDATA%\HDM-Lab\household-lab.json（如已有档案不要覆盖）。样例数据为合成数据，可在本机替换。运行 HouseholdLab.cmd，输入本机临时代码。该独立入口只读本地记录，使用带时区的时间戳，不查询厂商、不控制设备。关闭窗口结束服务。

**局域网只读发现**　运行 LanDemo.cmd，按编号选择已授权的本机网卡，等待约 12 秒后打开「接入」。普通 Demo.cmd 仍只加载模拟家庭。局域网模式使用临时数据库，每次启动重新观察，关闭后不保留。只查询 mDNS、指定 WeMo 和 UPnP 摄像头类型的 SSDP，以及 ONVIF 视频发送端公告。不会打开公告中的链接、视频流或尝试控制。公告数量不等于设备数量。仅云端、网关下挂、禁用发现、隔离网络或只支持其他协议的设备可能不可见。
**[当前安装、手机与 AI 演示、验证边界](docs/dual-candidate.md)** · [360 像素触控截图](docs/mobile-dual.png) · STATUS.md 保留原 RC 证据。

家庭设备管理本地原型。控制台可管理模拟设备、试装和回滚智能灯字段映射、授权 Agent、核对回读和操作日志。真实 iPhone 仅支持已信任的 Windows USB 只读检查。尚未完成真实家庭网关验收。

**[安装与运行](onecontrol/deployment/README.md) · [兼容性和验收证据](STATUS.md) · [手机宽度截图](docs/dashboard-390.png)**

![一次性模拟家庭，包含耳机、电脑和电视](docs/demo-home.png)

## 三分钟演示

1. Windows 安装 Python 3.12 和 Node 24 后，在已解压的仓库根目录双击 Demo.cmd。首次启动下载依赖。Linux 参见安装说明。
2. 打开「设备」，选择「客厅」和预置的模拟智能灯。
3. 在「设备」将亮度设为 76，点击「应用」，确认读数。展开「档案与维护」设置房间。
4. 在「驱动」试装调光映射并回滚。在「授权」创建测试身份，授予单项权限再撤销，在「记录」检查操作。
5. 在终端按 Ctrl+C 结束临时演示。持久运行请按 [Core 说明](onecontrol/core/README.md) 初始化独立账户。

The temporary demo is local and disposable. Existing Apple inventory utilities remain separate. The npm package version belongs to the legacy demo. See [roadmap](docs/roadmap.md), [acceptance](docs/ACCEPTANCE.md), [architecture](docs/architecture.md), [discovery](docs/discovery.md), [MCP](onecontrol/integrations/README.md) and [bridge](onecontrol/firmware/README.md).

Local core, basic drivers, local API/MCP and automation are intended to stay free without device caps, mandatory cloud accounts or proprietary hardware. Never commit household data, credentials or real device identifiers.

### TP-Link 定向发现（Windows 可选）

完成基础安装后运行 `.venv\Scripts\python.exe -m pip install python-kasa==0.13.0`。仅在自己的电脑上创建 `%LOCALAPPDATA%\HDM-Lab\tapo.json`，内容为 JSON 数组，每行格式如 `[["10.0.0.3","KP125M","02-00-00-00-00-01"]]`。替换为 Tapo 中本人设备的当前地址、型号和大写 MAC，支持 KP125M、C200、C210。不要提交此文件。仅在确认连接自己的家庭网络后运行 TapoDemo.cmd，在「接入」查看结果。仅对清单中的本地地址发起发现。地址和型号匹配只作识别参考，不授予控制权。地址变动需在 App 复核后更新清单。普通 Demo.cmd 和 LanDemo.cmd 不读取清单。

### 真实家庭设备（Windows）

基础安装后安装 python-kasa==0.13.0。在自己的家庭网络运行 TapoHome.cmd，选本机 Wi-Fi 编号。启动时向所选 IPv4 子网发送 TP-Link 发现请求，无需手填 IP。支持 KP125M、C200 和 C210。复用现有 tapo.json 的型号与 MAC，忽略旧 IP。新设备只展示，在本机核对 App 中的完整 MAC 后可登记到 %LOCALAPPDATA%/HDM-Lab/enrolled.json。删除对应登记可取消下次识别授权。仅在可信家庭网络使用，发现结果不提供密码学身份保证。

浏览器输入终端显示的临时 Owner 令牌。若驱动支持插座的认证方式，启动时可在本机输入 TP-Link 账户，留空跳过。不要把密码或令牌发到聊天。TPAP 被阻止时不尝试登录。摄像头只读取发现公告中的硬件和固件版本。

在设备页读取开关、功率 W、今日和本月 kWh。缺值显示横线。监测每 30 秒尝试读取，保留最近 120 条，切页或后台可能停止。停止监测后重新读取，核对实际负载，30 秒内可确认一次通电或断电。超时或回读不符先核查设备，不自动重发。仅 Owner，可操作期一小时。Ctrl+C 关闭并清除临时会话、用电记录和日志。原来的 Demo.cmd 不连接实物，TapoDemo.cmd 保留旧的定向发现。

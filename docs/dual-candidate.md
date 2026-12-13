# OneControl 双入口候选

基于 306e574，保留 49ecc33 RC。仅本机回环。使用独立目录和 ~/.onecontrol-dual/home.sqlite，不复制原数据库。退出时按 Ctrl+C。不要转发端口。

## Windows 本地复现

安装 Git、Python 3.12 和 Node 24.24.0。普通用户 PowerShell 在空工作目录运行。下列提交锁定已测代码，后续文档提交不影响运行。

~~~powershell
git clone -b candidate/dual-control-01 https://github.com/Alex1122341/Home-Device-Manager.git dual-01
cd dual-01
git checkout --detach 1192096df4fe9c89d4e888f6abbe805029435ba1
.\onecontrol\deployment\setup.cmd
.\Demo.cmd
~~~

### 手机界面演示

临时家庭有四台模拟设备。浏览器开发者工具设为 360 × 780、触控模式。选「客厅」→「智能灯」→ 亮度 61 →「应用」。检查回读、时间和「记录」。切到「授权」，创建身份，选 light-1 / brightness / get，授予 15 分钟后撤销。关闭演示会丢弃临时家庭。实际手机不能访问电脑回环地址。

![触控视口实测](mobile-dual.png)

### AI 与手动共用家庭

关闭临时演示。持久模式首次执行 init，私下保存一次性 Owner 令牌，以后只运行 serve。

~~~powershell
.\.venv\Scripts\python.exe -m onecontrol.core.api init
.\.venv\Scripts\python.exe -m onecontrol.core.api serve
~~~

打开 http://127.0.0.1:8876 登录。「接入」中确认模拟智能灯。给灯设置客厅，手动调至 61。「授权」创建 home-mcp 和 home-cli，各自保存令牌。分别只授予 light-1 的 brightness get。身份最长 24 小时，授权可选 15 分钟、1 小时、24 小时，受身份到期时间限制。最近活动不能证明仍在线。

1. 按 [stdio 配置](../onecontrol/integrations/README.md) 在客户端私有环境注入 home-mcp 的 HDM_AGENT_TOKEN。只把工具提供给模型。调用 list_devices，再调用 read_status，参数为 device=light-1、capability=brightness、request_id=r1。预期 61。写入应拒绝。
2. 单独授予 home-mcp 的 brightness set。调用 set_value，目标同上，value=40、request_id=w1。核对 verified、回读 40 和 result(w1)。原样重发应返回 replayed，改值复用编号应冲突。
3. 独立 PowerShell 终端在仓库根目录用下列命令输入 home-cli 的令牌。应读到 40，不能取得另一身份的回执。关闭该终端清除进程环境。令牌不得放入聊天、命令行参数或版本库。

~~~powershell
$env:HDM_AGENT_TOKEN = [Net.NetworkCredential]::new('',(Read-Host 'CLI token' -AsSecureString)).Password
.\.venv\Scripts\python.exe -m onecontrol.integrations.cli list
.\.venv\Scripts\python.exe -m onecontrol.integrations.cli get light-1 brightness cli1
~~~

4. 撤销 home-mcp 写权限，再发 w1 或新编号均拒绝。CLI 仍可读。单独给 CLI 写权限后用 CLI 子命令 set light-1 brightness 50 cli2。开关另需 power set 和一次审批，120 秒内批准后原样重发。暂停全部 AI 会清除待批请求，手动仍能操作。恢复后有效授权继续生效。超时先核对状态，不自动换编号重试。
5. 「记录」按身份、目标、请求和回读核对。Windows 普通用户可单独授权 CLI 的 diagnostic core 或 diagnostic storage，仅查 Core 响应与程序盘剩余空间。拒绝额外参数，超时 4 秒。无自由命令入口。

## 证据与限制

| 环境 | 实测与复现 |
| --- | --- |
| Linux / Chromium | deployment.browser 覆盖 390 和 1280 宽，deployment.dual 覆盖 360 触控、Python MCP SDK stdio 与独立 CLI 子进程。模拟灯手动 61 → MCP 40 → CLI 50 → 暂停后手动 66。覆盖撤权、回执隔离、拒绝与批准、恢复及记录。 |
| 软件异常 | test_api 和 test_dual 注入回读不符、超时、权限失败及到期。重复提交用同一请求号。无法证明实物掉线恢复。 |
| Windows 实机 | WindowsLab.cmd 普通桌面用户 5/5，含两项真实读取和撤权，超时由测试注入。审计不存诊断读数。 |
| Codex | Windows codex-cli 0.157.0，ClientLab.cmd 启动临时 app-server，直接调用 MCP 工具，模拟灯 30 → 40 → 撤权 → 81 被拒 → 仍为 40。临时缓存锁修复后复测清理成功。无模型对话。客户端可能自行刷新插件缓存。Linux 客户端受沙箱限制未过，Claude 未测。 |
| 私有传输实验 | private_lab 使用临时证书在回环测试双向 TLS、缺证书拒绝、缺令牌 401、新连接重放、撤销和到期拒绝。未实现跨网部署或远程 MCP。 |

[CI 配置](../.github/workflows/ci.yml) 给出 Linux 依赖与完整命令。安装后在已激活的环境中运行下列专项测试，浏览器需安装 Playwright 及 Chromium。Windows 专项日志在本地 data 目录。原 RC 的历史证据见 [STATUS](../STATUS.md)。

~~~sh
python -m unittest onecontrol.deployment.test_dual -v
python -m onecontrol.deployment.dual
python -m onecontrol.deployment.private_lab
~~~

下一次实物验收按顺序进行。先在明确授权的私网验证手机 Safari、断线重连及撤权，再分别验证已获授权的兼容灯或插座、第二类设备、ESP32。每项需记录设备型号、配对途径和独立状态回读。当前没有这些实物控制证据。

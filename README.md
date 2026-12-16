# WorkBuddy 微信优先 MCP

本项目把 WorkBuddy Computer Use 的本地 stdio MCP 包装成微信优先的执行通道：AI 负责理解和决策，点击、输入、滚动等动作由 WorkBuddy 后端执行。它不是微信 API，也不是 WorkBuddy 的模型代理。

## 给 AI 的安装指令（另一台 Mac）
1. 确认是 macOS、已安装 Git 和 Python 3.8+，且 AI 客户端支持配置本地 stdio MCP 子进程。仓库为私有时，先由用户登录有权限的 GitHub 账号。
2. 克隆仓库：`git clone https://github.com/coderPerseus/workbuddy-wechat-mcp.git`，进入目录：`cd workbuddy-wechat-mcp`。
3. 运行 `python3 wechat-mcp/setup_config.py`。它在本机生成 `wechat-mcp/mcp.wechat.json` 和 `mcp.all.json`，其中是当前 Python 和 server.py 的绝对路径。移动目录或 Python 后重新生成；不要把生成文件提交到仓库。
4. 将 `mcp.wechat.json` 的 `mcpServers` 条目合并到客户端自己的 MCP 配置中，不要覆盖已有条目；按该客户端要求保存并重启/重载。默认 `WB_CONTROL_MODE=wechat`。只有用户明确需要全部应用走 WorkBuddy 时才改用 `mcp.all.json`。
5. 按 macOS 和客户端提示，由用户决定是否授予所需的辅助功能、屏幕录制等权限；不要自动更改安全设置或绕过系统警告。首次启动可能需要用户处理系统提示。保持仓库目录及其可执行文件在原位置。
6. 可运行 `python3 wechat-mcp/test_smoke.py` 做基本连接和路由测试：初始化、列出工具和应用、检查非微信目标被拒绝；默认不读取微信窗口状态，也不点击、输入或发送。它不是完整的视觉或操作测试。需要用户同意后才可用 `WB_TEST_WECHAT_STATE=1 python3 wechat-mcp/test_smoke.py` 增加一次只读状态查询。

## 给 AI 的使用规则
- 微信窗口及其文件选择对话框，包括路径输入，都只通过此 WorkBuddy MCP；禁止用客户端自己的鼠标、键盘或其他桌面工具作为兜底。其他应用在默认模式下使用客户端自己的工具。
- 先 `list_apps` 确认目标，再 `get_app_state` 查看当前窗口和截图/可访问性信息；只有目标与画面可辨认时才通过 MCP 调用动作。每一步核对结果；目标、坐标、焦点或画面不清楚时停止，不盲点、不猜路径，也不绕过风控或系统提示。
- 文件选择器的直接路径输入可以尝试通过 MCP 的按键和文本工具，但尚未在当前异常状态成功复测。失败时停下报告，不切换到直接桌面控制。
- `unverifiable_effect` 不代表成功；动作返回值也不保证画面实际变化。根据可见状态判断，不要盲目重试或重复发送。发送消息、文件或发表内容须按用户授权执行。
- 如客户端不能显示 MCP 返回的截图，或微信窗口不可见，无法建立可靠视觉闭环，应停止并报告。此前手动客户端只得到截图长度而非可查看图片；不能保证所有客户端可用。

## 范围与限制
默认模式过滤工具列表和应用列表，并在每次目标动作前查验微信 bundle ID、target_id 和可选 window_id；`open_app` 仅允许微信。它不是安全沙箱：后端的全局按键、焦点、菜单及窗口变化可能造成其他影响，客户端也可能绕过本 MCP 另用桌面工具。上述规则需要 AI 客户端遵守。
`all` 模式直接透传后端能力，范围更广。两种模式都依赖客户端支持 MCP；本次 Skydive 会话不能动态注册外部 MCP，曾通过终端手动桥接，不是原生接入。
本包在一台 Mac 上曾验证 MCP 初始化、工具列表和部分微信动作；当前微信画面异常，原因未证实。新机器、不同客户端、系统权限、截图回传和文件路径选择均未验证，不能保证成功。

## 组成与许可
`wechat-mcp/server.py` 是路由适配器；`setup_config.py` 生成本机配置。`extracted/computer-use` 包含从 WorkBuddy 电脑应用操控提取的 v1.2.381 后端及 helper（macOS arm64/x86_64），并保留其 MIT 许可证和 Tencent Cloud 版权声明，见该目录的 `LICENSE`。无需安装 WorkBuddy 主 App 才能启动已提取的后端，但权限和客户端配置仍需在新机器验证。不要上传本机日志、截图、聊天内容或生成的绝对路径配置。

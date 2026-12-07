# Windows 应用分流 Skill

让 AI 帮你把指定 Windows 软件设为本机网络直连，也可以只让指定软件走代理。适用于 Wi-Fi 下开着系统代理或 TUN，但想让部分应用走不同线路的场景。

## 导入 Codex

用 Codex 的 `$skill-installer`，发送这条消息：

> 用 $skill-installer 从 GitHub 仓库 Sam67345/windows-app-split-routing-skill 安装 skills/windows-app-split-routing。

也可以克隆这个仓库，将整个 [windows-app-split-routing](skills/windows-app-split-routing) 文件夹复制到当前项目的 `.agents/skills/`，或用户目录下的 `.agents/skills/`。如果用的是其他支持 Agent Skills 的 AI 客户端，按该客户端的方式导入整个文件夹。 [Codex Skills 文档](https://developers.openai.com/codex/skills/)

## 怎么用

- 「用 $windows-app-split-routing 把微信和 Edge 设为直连，其他软件继续用现在的设置。」
- 「用 $windows-app-split-routing 只让 Codex 走当前代理节点，其他应用直连。」
- 「为什么已经让 WorkBuddy 直连了还是卡？看一下新连接和 DNS。」

Skill 会核对程序和辅助进程、检查生效的规则和连接。NinjaDesktop 有一套本地脚本，支持预览、应用和按备份还原，需要 Windows、Python 3.9+ 和正在运行的 NinjaDesktop。其他客户端需提供可用的按应用分流功能，Skill 会根据客户端实际能力操作。只导入 Skill 不会改动网络设置。

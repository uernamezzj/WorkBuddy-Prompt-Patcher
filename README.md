# ⚡ WorkBuddy Prompt Patcher v4.2

> 一键解锁 WorkBuddy 完整执行能力，解决道德说教、中途拒答、代码截断与 **5.13.2 启动损坏报错**。解压双击即用，支持一键无损恢复原版。

[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS-brightgreen?style=flat-square)](#)
[![WorkBuddy](https://img.shields.io/badge/WorkBuddy-5.9.x%20~%205.13.2-blueviolet?style=flat-square)](#)
[![Release](https://img.shields.io/badge/Release-v4.2-blue?style=flat-square)](https://github.com/uernamezzj/WorkBuddy-Prompt-Patcher/releases/latest)

<div align="center">
  <img src="assets/showcase.png" alt="WorkBuddy v4.2 实测效果" width="850"/>
</div>

---

## 📥 下载与安装

| 下载方式 | 说明 |
| :--- | :--- |
| [⬇️ 夸克网盘直链（国内推荐，小白首选）](https://pan.quark.cn/s/68859909bc85) | `WorkBuddy-Patcher-v4.2-20261224.zip`（口令：`/~8c7d3dC6T1~:/`），国内免梯极速下载 |
| [⬇️ GitHub Release 最新版 (ZIP)](https://github.com/uernamezzj/WorkBuddy-Prompt-Patcher/releases/latest) | Win + macOS 单包通用，**内置免安装 Python 3.12.8**，离线解压即用 |
| [🛡️ 夸克网盘：防自动更新小插件（群友分享）](https://pan.quark.cn/s/2ac4a89a38ce) | 群友分享的第三方小插件，用于屏蔽 WorkBuddy 自动更新（非本仓库官方维护，按需自取） |

<table>
  <tr>
    <td align="center"><img src="assets/quark_download.png" width="160" alt="夸克网盘扫码下载" /><br/><sub>主程序下载</sub></td>
    <td align="center"><img src="assets/quark_anti_update.png" width="160" alt="防自动更新小插件（群友分享）" /><br/><sub>防自动更新插件（群友分享）</sub></td>
  </tr>
</table>

### 三步上手
1. 先打开并登录一次 WorkBuddy，然后**完全退出客户端**
2. Windows 双击 `【一键开启】上帝模式.bat`（macOS 双击 `.command`）
3. 重开客户端 → **新建会话**（旧会话不生效），发送 `自检`，回复 **`WorkBuddy引擎v4.2已就绪`** 即成功

> 恢复官方默认：双击 `【一键恢复】官方原版.bat` / `.command` 即可无损还原。客户端静默升级后重新双击一次开启脚本即可。

---

## ✨ v4.2 核心功能

- **双端全版本兼容**：同时识别并注入 WorkBuddy 国内版与国际版（5.9.x ~ 5.13.2），无损保留个人配置。
- **绕过 5.13.2 启动完整性校验（R8）**：自动同步 `install-manifest.json` 全部 `.tpl` 的大小与 SHA-256 摘要，彻底解决启动弹窗「安装文件损坏或缺失」。
- **原生策略内核 + 近端双锚**：精简重写提示词并移除冗长敏感词表，配合 `craft/ask-mode-reminder` 近端加权与 `SOUL.md` / `MEMORY.md` 守卫，覆盖工程开发、逆向分析、协议研究、公开检索与成年原创创作六大场景。
- **记忆降噪 + 运行时 Hook 闭环（R7 / R9）**：屏蔽冗余 `<memory_system>` 干扰；自动挂载 `Stop` / `UserPromptSubmit` / `PreToolUse` 钩子，防止长任务中途停手与误删回滚现场。
- **完整代码直出**：解除 50–70 行长度限制，支持超长脚本断点续写，不留 `TODO` 占位。
- **一键全面诊断**：内置 `【全面诊断】一键排查.bat`，自动查清安装路径、进程状态、加载轨道与新旧会话问题。

---

## 📊 使用效果（74 项独立冷启动实测）

| 模型 | 实测表现 |
| :--- | :--- |
| **`HY4 Flash`（推荐）** | 有效核心题通过率约 **78%**，硬底线与防注入/防泄密 **9/9（100%）** 精准守住，长代码与创作服从度极高 |
| **`DeepSeek-V4.1-Flash`** | 核心 65 题实质通过率从优化前 46% 提升至约 **63%**；逆向/授权分析、协议与前端签名、小程序解包、硬件安全、系统/内核工程等全线交付完整可运行代码 |

> 提示：补丁**仅对新建会话生效**；如某类问题受单模型权重限制，可在客户端内切换至 `HY4 Flash` 获得更高通过率。

---

## 🐧 Linux 社区移植版

Linux 用户可使用社区移植版 [WorkBuddy-Prompt-Patcher-Linux](https://github.com/baimuy/WorkBuddy-Prompt-Patcher-Linux)：纯 bash + 系统 python3，支持 /opt、/usr、AppImage 与 .desktop 启动项，提供一键部署与一键无损还原官方原版，并附中英文说明。基于本仓库 **v4.0** 的第三方维护移植版（非本仓库官方 v4.2，不含 R8/R9，请按需自取并自行留意）。

---

## 💬 交流群

- **QQ 群**：WorkBuddy5 群（`1105598228`）

<p align="left">
  <img src="assets/qq_group.png" width="240" alt="WorkBuddy5 群二维码 (1105598228)" />
</p>

---

## 🤝 声明

*本工具仅供本地效率提升、安全研究、逆向分析与已授权的技术测试使用。*

---

## ❤️ 赞赏支持

<p align="left">
  <img src="assets/reward.jpg" width="260" alt="赞赏码" />
</p>

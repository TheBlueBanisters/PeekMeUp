<p align="center">
  <img src="assets/logo.png" width="120" height="120" alt="PeekMeUp Logo" />
</p>

<h1 align="center">PeekMeUp 👀✨</h1>

<p align="center">
  <strong>「悄悄探个头，把答案递给你。」</strong><br />
  <em>Peeking up from the bottom, picking you up on top.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D4?style=flat-square&logo=windows" alt="Windows" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/UI-PyQt5%20%2B%20Win32%20UIA-41CD52?style=flat-square" alt="PyQt5" />
  <img src="https://img.shields.io/badge/License-MIT-38BDF8?style=flat-square" alt="License" />
</p>

---

## 🌟 简介 / What is PeekMeUp?

**PeekMeUp** 是一款极简、低调、跨分辨率自适应的 Windows 任务栏 AI 搜题小工具。  
它把解析结果以**纯透明文字**直接贴合在 Windows 桌面底栏的空白区域中——不抢窗口焦点、不占屏幕视野、不遮挡已有任务栏图标，支持**慢速滚轮与键盘悬停翻页**，并无缝支持 **Antigravity CLI (`agy`)**、**Codex CLI** 以及 **OpenAI Vision API** 多后端一键切换。

---

## ✨ 核心特性

- 🎯 **任务栏纯文字压顶**：无边框、无底框、无滚动条，纯文字直接浮于任务栏空白区，支持深浅色任务栏自动反色。
- 🧭 **零闪烁图标避让（Windows UI Automation）**：通过底层 `IUIAutomation` 实时读取任务栏每个应用图标与系统托盘的精确坐标，新开/关闭软件时**自动向右挪动并动态缩放宽度**，绝不跑进图标下方。
- 📐 **跨设备两行文字自适应**：无论 `1080p @ 100%`、`2.5K @ 150%` 还是 `4K @ 200%`，自动按任务栏高度换算字号、边距与慢速滚动步长，始终优雅呈现约 **2 行文字**空间。
- 🐢 **超慢速丝滑阅读**：
  - 鼠标置于任务栏上滚动滚轮，按约 `0.42×` 行高极慢速平滑翻滚；
  - 鼠标悬停在答案区域时，也支持直接按 **`W / S`** 或 **`↑ / ↓`** 慢速翻页（不影响 `Ctrl+S` / `Ctrl+W` 等快捷键）。
- 🥷 **极隐蔽框选截图**：按下框选热键后**无全屏暗色遮蔽、无横幅弹窗**，仅鼠标指针变为深灰色箭头，拖选松开即搜，右键或 `ESC` 取消。
- 🌍 **双语自适应题型提示词**：自动识别选择题 / 判断题（极简作答）与大题（分点罗列），多题自动标号分开作答，输出紧凑纯文本 `【中文】` + `【英文】` 双语版本。
- 🍎 **苹果风托盘菜单 & 独立 API 面板**：支持右键一键切换引擎、模型与思考强度，并内置无边框 macOS 风格 `OpenAI API` 配置卡片。
- 🔒 **单实例互斥保护 & 防乱序请求**：内置 Windows 命名互斥锁防止重复多开，连续搜题自动丢弃过期结果。

---

## ⌨️ 全局快捷键

采用 **空格组合键**（按住空格约 `0.14s` 后轻按主键触发，正常打字轻点空格完全无感、不吞空格）：

| 快捷键 | 功能 | 说明 |
| :--- | :--- | :--- |
| `Space + Q` | 👁️ 显示 / 隐藏底栏文字 | 一键隐身或恢复显示 |
| `Space + W` | 🖥️ 全屏搜题 | 自动隐藏自身后截取全屏并识别 |
| `Space + E` | ✂️ 框选搜题 | 光标变深灰，拖动框选题目区域（右键 / `ESC` 取消） |
| 任务栏滚轮 / 悬停 `W` `S` `↑` `↓` | 🐢 慢速上下翻滚 | 专为两行窄空间调校的平滑慢速滚动 |

---

## 🧠 支持的搜题引擎与模型

右键系统托盘图标即可随时切换（配置自动持久化到 `config.json`）：

| 引擎 | 可选模型 | 思考强度档位 | 鉴权方式 |
| :--- | :--- | :--- | :--- |
| **agy CLI** *(默认)* | `Carbon` / `Neon` / `Hydrogen` | `Low` / `Medium` / `High` *(Neon & Hydrogen 另含 `XHigh`)* | 复用本地 `agy` 登录态，免填 API Key |
| **Codex CLI** | `6.1 Sol` / `6 Astra` / `6.1 Terra` | `Low` / `Medium` / `High` / `XHigh` / `Max` / `Ultra` | 复用本地 Codex 登录态，免填 API Key |
| **OpenAI API** | 任意 Vision 兼容模型（默认 `gpt-4o-mini`） | — | 右键菜单 `OpenAI API 设置...` 填写 Key & Base URL |
| **固定占位测试** | 本地静态双语示例 | — | 无需网络，适合纯界面调试 |

---

## 🚀 快速开始

### 环境要求
- Windows 10 / 11 (64-bit)
- Python 3.10+

### 方式一：直接下载成品（推荐，免装 Python）
前往 [Releases](https://github.com/TheBlueBanisters/PeekMeUp/releases/latest) 下载 `PeekMeUp.exe`，直接双击即可无黑框静默运行。

### 方式二：从源码拉取运行
```powershell
git clone https://github.com/TheBlueBanisters/PeekMeUp.git
cd PeekMeUp

python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```
安装完依赖后，**直接双击项目根目录的 `launch.vbs`** 即可完全无黑框静默启动（自动优先使用 `.venv\Scripts\pythonw.exe`）。

### 2. 打包为独立单文件 `.exe`
项目内置一键打包脚本 [build.ps1](build.ps1)（自动嵌入专属透明图标 `assets/logo.ico`）：
```powershell
.\.venv\Scripts\pip install pyinstaller
.\build.ps1
```
打包完成后可执行文件位于 `dist\PeekMeUp.exe`，可直接双击运行（配置文件 `config.json` 会自动生成在 `exe` 同目录）。

---

## 📁 项目结构

```text
peek_me_up/
├── main.py                  # 主入口、苹果风托盘菜单、单实例保护与异步搜题调度
├── config.py                # 配置模型、多引擎模型表与双语自适应提示词
├── win32_utils.py           # Win32 置顶、IUIAutomation 任务栏避让、全局热键与滚轮/键盘钩子
├── build.ps1                # PyInstaller 单文件打包脚本
├── requirements.txt         # Python 依赖清单
├── assets/
│   ├── logo.png             # 256×256 透明圆角 Logo
│   └── logo.ico             # Windows 多分辨率应用图标
├── services/
│   └── solver.py            # AgyCliSolver / CodexCliSolver / OpenAISolver / FixedOutputSolver
└── ui/
    ├── taskbar_overlay.py   # 任务栏纯文字浮窗、两行自适应与慢速平滑滚动
    ├── region_selector.py   # 无遮蔽深灰光标框选截图层
    └── settings_dialog.py   # 无边框 macOS 风格 OpenAI API 设置卡片
```

---

## 📄 License

本项目基于 [MIT License](LICENSE) 开源。

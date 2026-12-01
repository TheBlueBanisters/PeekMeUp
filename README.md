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
  <img src="https://img.shields.io/badge/UI-PyQt5%20%2B%20Win32%20UIA-41CD52?style=flat-square&logo=qt&logoColor=white" alt="PyQt5" />
  <img src="https://img.shields.io/badge/License-MIT-38BDF8?style=flat-square" alt="License" />
</p>

---

## 🌟 简介

**PeekMeUp** 是一款为 Windows 任务栏设计的极简 AI 搜题工具。  
它以纯透明文字直接浮现于桌面底栏的留白处，随分辨率与图标布局自动调整空间，支持鼠标滚轮、触控板双指滑动与键盘慢速翻阅，并在托盘菜单中自由切换 **Antigravity CLI (`agy`)**、**Codex CLI** 与 **OpenAI Vision API**。

---

## ✨ 核心特性

- 🎯 **任务栏纯文字浮现**：透明文字直接融入底栏留白，随系统深浅色主题自动匹配字色。
- 🧭 **实时图标自适应**：基于 Windows `IUIAutomation` 感知任务栏图标与托盘位置，随应用增减动态调整显示宽度。
- 📐 **跨设备三行自适应**：针对 `1080p`、`2.5K`、`4K` 及各类缩放比例自动换算字号、紧凑行高、边距与滚动步长，始终清晰呈现约 **3 行**阅读视野。
- 🐢 **丝滑慢速翻页**：支持任务栏鼠标滚轮、笔记本精密触控板双指上下滑动，以及鼠标悬停时 **`W / S`** 与 **`↑ / ↓`** 慢速浏览。
- ✂️ **轻量化框选截图**：开启框选后指针切换为深灰色箭头，拖选松开即刻识题，右键或 `ESC` 退出。
- 🌍 **双语自适应解析**：自动区分选填/判断题与综合大题，多题逐题换行标号，输出紧凑的 `【中文】` + `【英文】` 双语解答。
- 🍎 **苹果风托盘交互**：圆角暗色托盘菜单一键切换引擎、模型与思考强度，配备独立无边框通用设置卡片（支持手动微调字号、行高与 OpenAI API）。

---

## ⌨️ 快捷键

按住空格约 `0.14s` 后配合主键即可触发：

| 快捷键 | 功能 |
| :--- | :--- |
| `Space + Q` | 👁️ 显示 / 隐藏底栏结果 |
| `Space + W` | 🖥️ 全屏搜题 |
| `Space + E` | ✂️ 框选搜题（右键或 `ESC` 取消） |
| `Space + R` | 📌 框选自定义悬浮显示位置（右键或 `ESC` 取消） |
| `Space + T` | ↩️ 复位显示位置回任务栏 |
| 滚轮 / 双指滑动 / 悬停 `W` `S` `↑` `↓` | 🐢 慢速上下翻页 |
| 拖选底栏文字 | 保留选区。拖到文字区上、下边缘时，以滚轮平均速度的 1.5 倍滚动，松手即停 |
| 鼠标停在答案区时按 `Ctrl+C` | 复制选中的文字 |
| 右键底栏文字 | 「复制」优先复制选中文字，无选区时复制整段。「全选」选中整段并保留当前位置 |
| 双击底栏文字 | 👁️ 快速隐藏 |

---

## 🧠 支持的引擎与模型

右键系统托盘图标即可实时切换，配置自动保存至 `config.json`：

| 引擎 | 可选模型 | 思考强度 | 鉴权方式 |
| :--- | :--- | :--- | :--- |
| **agy CLI** *(默认)* | `Carbon` / `Neon` / `Hydrogen` | `Low` / `Medium` / `High` *(Neon & Hydrogen 另含 `XHigh`)* | 复用本地 `agy` 登录态 |
| **Codex CLI** | `6.1 Sol` / `6 Astra` / `6.1 Terra` | `Low` / `Medium` / `High` / `XHigh` / `Max` / `Ultra` | 复用本地 Codex 登录态 |
| **OpenAI API** | 任意 Vision 兼容模型（默认 `gpt-4o-mini`） | — | 在托盘 `OpenAI API 设置...` 中配置 |
| **固定占位测试** | 本地双语示例文本 | — | 本地离线预览 |

---

## 🚀 快速开始

### 方式一：直接下载成品
前往 [Releases](https://github.com/TheBlueBanisters/PeekMeUp/releases/latest) 下载 `PeekMeUp.exe`，双击即可运行。

### 方式二：从源码运行
环境要求：Windows 10 / 11 (64-bit)、Python 3.10+。

```powershell
git clone https://github.com/TheBlueBanisters/PeekMeUp.git
cd PeekMeUp

python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

安装完成后，双击根目录的 `launch.vbs` 即可启动。

### 本地打包 `.exe`
使用内置的 [build.ps1](build.ps1) 一键打包为单文件可执行程序（自动嵌入 `assets/logo.ico`）：

```powershell
.\.venv\Scripts\pip install pyinstaller
.\build.ps1
```

产物将生成在 `dist\PeekMeUp.exe`，配置文件 `config.json` 会自动保存在同级目录。

---

## 📁 项目结构

```text
PeekMeUp/
├── main.py                  # 主入口、托盘菜单、异步搜题与浮层快捷键接线
├── config.py                # 配置模型、多引擎模型表与双语提示词
├── win32_utils.py           # Win32 置顶、UI Automation 任务栏布局、快捷键与 Ctrl+C 输入钩子
├── launch.vbs               # 静默启动脚本
├── build.ps1                # PyInstaller 单文件打包脚本
├── requirements.txt         # Python 依赖清单
├── assets/
│   ├── logo.png             # 256×256 透明圆角 Logo
│   └── logo.ico             # Windows 多分辨率应用图标
├── services/
│   └── solver.py            # AgyCliSolver / CodexCliSolver / OpenAISolver / FixedOutputSolver
└── ui/
    ├── taskbar_overlay.py   # 任务栏三行自适应浮层、文本选区、复制菜单与边缘滚动
    ├── region_selector.py   # 深灰光标框选截图层
    └── settings_dialog.py   # 设置窗口、OpenAI API 配置与字号和行高实时预览
```

---

## 📄 License

本项目基于 [MIT License](LICENSE) 开源。

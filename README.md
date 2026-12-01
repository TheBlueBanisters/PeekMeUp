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

**PeekMeUp** 是一款为 Windows 打造的极简 AI 搜题工具。  
默认以纯透明文字浮现于任务栏留白处，也支持随时在屏幕任意位置框选自定义悬浮区域；内置跨分辨率三行自适应、实时黑白灰文字色轴、外挂热加载提示词模板 `prompt.txt`，并在托盘菜单中一键切换 **Antigravity CLI (`agy`)**、**Codex CLI** 与 **OpenAI Vision API**。

---

## ✨ 核心特性

- 🎯 **任务栏纯文字浮现**：透明文字直接融入底栏留白，随系统深浅色主题自动匹配字色。
- 📌 **自定义悬浮显示区域**：按下 `Space + R` 可在屏幕任意位置拖出悬浮显示框，按下 `Space + T` 一键复位回任务栏。
- 🧭 **实时图标自适应**：基于 Windows `IUIAutomation` 感知任务栏图标与托盘位置，随应用增减动态调整显示宽度与左右空位。
- 📐 **跨设备三行自适应**：针对 `1080p`、`2.5K`、`4K` 及各类缩放比例自动换算字号、紧凑行高、边距与滚动步长，呈现清晰的 **3 行**阅读视野。
- 🐢 **多方式慢速翻页与复制**：支持鼠标滚轮、笔记本精密触控板双指上下滑动、悬停 **`W / S`** 与 **`↑ / ↓`** 慢速翻阅，并支持拖选文本、右键复制 / `Ctrl + C` 与双击隐藏。
- ✂️ **轻量化框选截图**：开启框选后指针切换为深灰色箭头，拖选松开即刻识题，右键或 `ESC` 退出。
- 📝 **外挂热加载提示词 (`prompt.txt`)**：提示词独立存放在 `prompt.txt`，支持从托盘菜单一键打开编辑并实时生效；默认按标准试卷答案结构输出（英文在前、中文在后），逻辑与数学符号使用 `Segoe UI Symbol` 清晰渲染。
- 🍎 **苹果风托盘与通用设置**：圆角暗色托盘菜单一键切换引擎、模型与思考强度；无边框「通用设置」卡片支持加减号微调字号/行高、纯黑到纯白实时文字色轴与 OpenAI API 配置。

---

## ⌨️ 快捷键

按住空格约 `0.14s` 后配合主键即可触发：

| 快捷键 | 功能 |
| :--- | :--- |
| `Space + Q` | 👁️ 显示 / 隐藏结果文字 |
| `Space + W` | 🖥️ 全屏搜题 |
| `Space + E` | ✂️ 框选搜题（右键或 `ESC` 取消） |
| `Space + R` | 📌 框选自定义悬浮显示位置（右键或 `ESC` 取消） |
| `Space + T` | ↩️ 复位显示位置回任务栏 |
| 滚轮 / 双指滑动 / 悬停 `W` `S` `↑` `↓` | 🐢 慢速上下翻页 |
| 拖选 + `Ctrl + C` / 右键菜单 / 双击 | 📋 复制选中内容 / 👁️ 双击快速隐藏 |

---

## 🧠 支持的引擎与模型

右键系统托盘图标即可实时切换，配置自动保存至 `config.json`：

| 引擎 | 可选模型 | 思考强度 | 鉴权方式 |
| :--- | :--- | :--- | :--- |
| **agy CLI** *(默认)* | `Carbon` / `Neon` / `Hydrogen` / `Claude Sonnet 5.5` / `Claude Opus 5.5` | `Low` / `Medium` / `High` *(Neon & Hydrogen 另含 `XHigh`)* | 复用本地 `agy` 登录态 |
| **Codex CLI** | `6.1 Sol` / `6 Astra` / `6.1 Terra` | `Low` / `Medium` / `High` / `XHigh` / `Max` / `Ultra` | 复用本地 Codex 登录态 |
| **OpenAI API** | 任意 Vision 兼容模型（默认 `gpt-4o-mini`） | — | 在托盘 `通用设置...` 中配置 |
| **固定占位测试** | 本地双语示例文本 | — | 本地离线预览 |

---

## 🚀 快速开始

### 方式一：直接下载成品
前往 [Releases](https://github.com/TheBlueBanisters/PeekMeUp/releases/latest) 下载 `PeekMeUp.exe`，双击即可运行（首次运行会在同级目录自动生成 `config.json` 与可编辑的 `prompt.txt`）。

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

产物将生成在 `dist\PeekMeUp.exe`。

---

## 📁 项目结构

```text
PeekMeUp/
├── main.py                  # 主入口、托盘菜单与异步搜题调度
├── config.py                # 配置模型、多引擎模型表与提示词热加载
├── prompt.txt               # 外挂可编辑提示词模板（修改保存即刻生效）
├── win32_utils.py           # Win32 置顶、IUIAutomation 任务栏布局、隐藏控制台与输入钩子
├── launch.vbs               # 静默启动脚本
├── build.ps1                # PyInstaller 单文件打包脚本
├── requirements.txt         # Python 依赖清单
├── assets/
│   ├── logo.png             # 256×256 透明圆角 Logo
│   └── logo.ico             # Windows 多分辨率应用图标
├── services/
│   └── solver.py            # AgyCliSolver / CodexCliSolver / OpenAISolver / FixedOutputSolver
└── ui/
    ├── taskbar_overlay.py   # 任务栏/自定义悬浮纯文字视图、Segoe UI Symbol 符号渲染与慢速滚动
    ├── region_selector.py   # 深灰光标框选截图与自定义位置选择器
    └── settings_dialog.py   # 无边框苹果风通用设置卡片（字号/行高/色轴/OpenAI API）
```

---

## 📄 License

本项目基于 [MIT License](LICENSE) 开源。

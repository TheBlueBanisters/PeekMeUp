from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional


def _app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


CONFIG_FILE = _app_dir() / "config.json"
PROMPT_FILE = _app_dir() / "prompt.txt"

# Supported CLI model catalogs & reasoning effort tiers
AGY_MODELS: Dict[str, Dict[str, object]] = {
    "Carbon": {
        "prefix": "gemini-4-carbon",
        "efforts": ["low", "medium", "high"],
    },
    "Neon": {
        "prefix": "gemini-4-neon",
        "efforts": ["low", "medium", "high", "xhigh"],
    },
    "Hydrogen": {
        "prefix": "gemini-4-hydrogen",
        "efforts": ["low", "medium", "high", "xhigh"],
    },
    "Claude Sonnet 5.5": {
        "prefix": "claude-sonnet-5-5",
        "efforts": ["low", "medium", "high"],
    },
    "Claude Opus 5.5": {
        "prefix": "claude-opus-5-5",
        "efforts": ["low", "medium", "high"],
    },
}

CODEX_MODELS: Dict[str, Dict[str, object]] = {
    "6.1 Sol": {
        "slug": "gpt-6.1-sol",
        "efforts": ["low", "medium", "high", "xhigh", "max", "ultra"],
    },
    "6 Astra": {
        "slug": "gpt-6-astra",
        "efforts": ["low", "medium", "high", "xhigh", "max", "ultra"],
    },
    "6.1 Terra": {
        "slug": "gpt-6.1-terra",
        "efforts": ["low", "medium", "high", "xhigh", "max", "ultra"],
    },
}

EFFORT_LABELS: Dict[str, str] = {
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "xhigh": "XHigh",
    "max": "Max",
    "ultra": "Ultra",
}

DEFAULT_SYSTEM_PROMPT = (
    "你是一个严格按试卷评分标准作答的考试助手。请直接阅读图片中的全部题目，只输出可以直接抄写到试卷上的正式答案内容，务必极简干练：\n\n"
    "1. 严禁冗余解释、前置定义表与一题多解：\n"
    "   - 只输出考试得分点本身，严禁输出任何辅助理解的说明、题干复述、背景介绍、思路分析、客套话或“值得注意的是/总结如下”等教学口吻文字。\n"
    "   - 每道题只给出唯一一种最标准、最简洁的解法，严禁给出“解法一/解法二”、“或等价写成...”等多版备选答案。\n"
    "   - 严禁在答案前单列“谓词定义 / 常量说明 / 符号表”等前置长段落；逻辑谓词直接使用见名知意的完整英文词（如 DoctoralResearcher(x)），不要使用生僻缩写，也无需另附定义表。\n\n"
    "2. 严格沿用试卷原题号，多题边界清晰：\n"
    "   - 必须严格按试卷原本的题号与子问编号（如 1(a) 下的 1. ~ 13.、1(b)、2(a)）一一对应作答，禁止自造 C1a / C14 等额外编号或双重编号。\n"
    "   - 不同大题之间用 -------- 隔开，确保界限分明、不遗漏。\n\n"
    "3. 按题型直出可抄写答案：\n"
    "   - 选择题 / 判断题：直接写最终选项或对/错，最多附 1 句极简核心依据（不超过 20 字）。\n"
    "   - 计算 / 逻辑归结 / 证明 / 简答 / 编程等大题：直接分条写出得分步骤（每步独立成行），只保留必要公式、子句、公理、关键推导与最终结论，删去一切过渡废话。\n\n"
    "4. 中英双语（英文在前，中文在后）：\n"
    "   - 先输出【英文】正式答案，再空一行输出【中文】正式答案，严格用【英文】和【中文】分隔，两版结构与结论一致。\n\n"
    "5. 纯文本与标准 Unicode 符号：\n"
    "   - 所有逻辑、数学与集合符号直接使用标准 Unicode（如 ¬、∨、∧、→、↔、∀、∃、⊑、≡、⊓、⊔、⊥、⊤、⊨、∈、⊆、≤、≥、≠、±、×、√、∫、∑、∞）；空子句/矛盾统一用 ⊥ 表示，不要用 □；\n"
    "   - 仅输出纯文本，严禁使用 LaTeX 代码（$...$、\\frac、\\sqsubseteq 等）或 Markdown 符号（**、#、```、链接等）。"
)


def ensure_prompt_file(path: Path = PROMPT_FILE) -> Path:
    """Create prompt.txt next to the app if it does not exist yet."""
    if not path.exists():
        path.write_text(DEFAULT_SYSTEM_PROMPT + "\n", encoding="utf-8")
    return path


def load_system_prompt(
    fallback: str = DEFAULT_SYSTEM_PROMPT, path: Path = PROMPT_FILE
) -> str:
    """Load the live prompt template from prompt.txt (hot-reloaded on every search)."""
    try:
        ensure_prompt_file(path)
        text = path.read_text(encoding="utf-8").strip()
        if text:
            return text
    except Exception:
        pass
    return fallback or DEFAULT_SYSTEM_PROMPT


@dataclass
class AppConfig:
    config_version: int = 4

    # Space-chord hotkeys (hold Space briefly + Q / W / E / R / T)
    hotkey_toggle: str = "Space+Q"
    hotkey_fullscreen: str = "Space+W"
    hotkey_region: str = "Space+E"
    hotkey_custom_pos: str = "Space+R"
    hotkey_reset_pos: str = "Space+T"

    # Taskbar overlay appearance & behavior
    custom_overlay_rect: Optional[List[int]] = None  # [x, y, w, h] when floating; None = taskbar mode
    overlay_width_ratio: float = 1.0  # 1.0 = auto-fill full available free width on taskbar
    overlay_align: str = "right"  # adaptive right-side placement away from icons
    overlay_opacity: float = 0.85  # 0.4 ~ 1.0 (subtle low-key text)
    text_gray_level: int = -1  # -1 = auto by background; 0 (pure black) ~ 255 (pure white)
    font_size: int = 0  # 0 = auto-fit 3 compact lines to current taskbar height across any DPI/resolution
    line_height_px: int = 0  # 0 = auto-fit 3 compact lines; >0 = manual fixed line height in px
    scroll_step_px: int = 0  # 0 = auto-scale slow scroll step (~0.42 line height per tick)
    smooth_scroll_ms: int = 120  # animation duration in ms

    # Solver backend: "agy", "codex", "openai", "mock"
    solver_backend: str = "agy"

    # agy CLI settings
    agy_model: str = "Neon"  # "Carbon", "Neon", "Hydrogen"
    agy_effort: str = "low"  # "low", "medium", "high", "xhigh"

    # Codex CLI settings
    codex_model: str = "6.1 Sol"  # "6.1 Sol", "6 Astra", "6.1 Terra"
    codex_effort: str = "low"  # "low", "medium", "high", "xhigh", "max", "ultra"

    # OpenAI API settings (optional)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # Prompt
    system_prompt: str = DEFAULT_SYSTEM_PROMPT

    def resolved_agy_model_id(self) -> str:
        spec = AGY_MODELS.get(self.agy_model, AGY_MODELS["Neon"])
        efforts: List[str] = list(spec["efforts"])  # type: ignore[arg-type]
        effort = self.agy_effort if self.agy_effort in efforts else efforts[0]
        return f"{spec['prefix']}-{effort}"

    def resolved_codex_model_and_effort(self) -> tuple[str, str]:
        spec = CODEX_MODELS.get(self.codex_model, CODEX_MODELS["6.1 Sol"])
        efforts: List[str] = list(spec["efforts"])  # type: ignore[arg-type]
        effort = self.codex_effort if self.codex_effort in efforts else efforts[0]
        return str(spec["slug"]), effort

    def backend_summary(self) -> str:
        if self.solver_backend == "agy":
            return f"agy · {self.agy_model} ({EFFORT_LABELS.get(self.agy_effort, self.agy_effort)})"
        if self.solver_backend == "codex":
            return f"Codex · {self.codex_model} ({EFFORT_LABELS.get(self.codex_effort, self.codex_effort)})"
        if self.solver_backend == "openai":
            return f"OpenAI API · {self.openai_model}"
        return "固定占位模式"

    @classmethod
    def load(cls, path: Path = CONFIG_FILE) -> "AppConfig":
        if not path.exists():
            cfg = cls()
            cfg.save(path)
            return cfg
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            valid_fields = {f for f in cls.__dataclass_fields__}
            filtered = {k: v for k, v in data.items() if k in valid_fields}
            # Migrate legacy v1 config files (old Alt+W/E/D hotkeys & old prompt) while preserving API key
            ver = int(data.get("config_version", 1))
            if ver < 2:
                migrated = cls(
                    openai_api_key=str(data.get("openai_api_key", "")),
                    openai_base_url=str(data.get("openai_base_url", "https://api.openai.com/v1")),
                    openai_model=str(data.get("openai_model", "gpt-4o-mini")),
                )
                migrated.save(path)
                return migrated
            cfg = cls(**filtered)
            if ver < 4:
                cfg.config_version = 4
                cfg.system_prompt = DEFAULT_SYSTEM_PROMPT
                cfg.save(path)
            return cfg
        except Exception:
            return cls()

    def save(self, path: Path = CONFIG_FILE) -> None:
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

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
    "你是一个精准、高效的双语搜题助手。请仔细阅读图片中的全部题目内容（含题干、选项、图表与公式），按以下规则直接输出答案：\n"
    "1. 多题处理：如果图片中包含多道题目，请务必按原题号（如 1. / 2. / Q1 / Q2，无题号则自编 1. 2.）逐题清晰分开作答，不要遗漏或混淆。\n"
    "2. 自动判断题型并控制篇幅：\n"
    "   - 选择题 / 判断题：极简作答，直接给出最终选项或对/错判断，并用 1 句话点明核心依据，不要冗长。\n"
    "   - 大题（简答、计算、证明、论述、综合、编程等）：有条理地分点罗列（如 (1) ... (2) ... (3) ...），给出核心结论、关键公式或步骤与最终结果。\n"
    "3. 中英双语：先输出【中文】完整作答，再输出【英文】完整作答，严格使用【中文】和【英文】分隔，两版核心结论一致。\n"
    "4. 紧凑排版（极其重要，适配窄底栏阅读）：仅输出纯文本，禁用任何 Markdown 符号（**、#、```、链接等）；多道题时每道题独占一行、每题结束务必换行；单道题内部的答案与解析写在同一行内，不要多余换行，也不要输出空行或客套话。"
)


@dataclass
class AppConfig:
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
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self, path: Path = CONFIG_FILE) -> None:
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

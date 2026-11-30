from __future__ import annotations

import base64
import glob
import os
import re
import shutil
import subprocess
import tempfile
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import httpx

from config import AppConfig

FIXED_API_OUTPUT = (
    "【中文】参考答案：C（当前为固定占位输出）。解析：先确定题干约束范围，化简原式并检验边界条件，排除干扰项 A、B、D，故唯一答案为 C。"
    "【英文】Answer: C (fixed placeholder output). Explanation: Identify the domain constraints, simplify the expression, and verify boundary values to eliminate A, B, and D, leaving C as the only valid answer."
)


def _clean_plain_text(text: str) -> str:
    """
    Strip markdown clutter and format for thin taskbar reading:
    - Each language section (【中文】/【英文】) starts on a new line.
    - When multiple questions exist, each question gets its own line (每题结束一换).
    - Within a single question, answer + explanation stay compact on one line.
    """
    # Convert markdown links [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Remove bold/italic/code/heading markers
    text = text.replace("**", "").replace("__", "").replace("`", "")

    # Ensure inline 【中文】/【英文】 markers always start a new line
    text = re.sub(r"\s*(【中文】|【英文】)\s*", r"\n\1\n", text)
    # Ensure inline question numbers (e.g. " 2. " / " 第2题" / " Q2.") split onto new lines
    text = re.sub(
        r"(?<=[。！？；\.\!\?\;])\s+(?=(?:第\s*\d+\s*题|Q\d+[\.:\s]|题\s*\d+|\d+[\.、\)）]\s*))",
        "\n",
        text,
    )

    raw_lines = [re.sub(r"^#+\s*", "", line).strip() for line in text.splitlines() if line.strip()]
    if not raw_lines:
        return ""

    break_pattern = re.compile(
        r"^(【中文】|【英文】|第\s*\d+\s*题|Q\d+[\.:\s]|题\s*\d+|\d+[\.、\)）]\s*)"
    )
    merged: list[str] = []
    for line in raw_lines:
        if not merged or break_pattern.match(line):
            merged.append(line)
        else:
            merged[-1] = f"{merged[-1]} {line}"
    return "\n".join(merged).strip()


def _hidden_subprocess_kwargs() -> dict:
    """Ensure child CLI processes never flash a black console window on Windows."""
    kwargs: dict = {
        "stdin": subprocess.DEVNULL,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
    }
    if hasattr(subprocess, "STARTUPINFO"):
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0  # SW_HIDE
        kwargs["startupinfo"] = si
    return kwargs


def find_agy_executable() -> Optional[str]:
    found = shutil.which("agy")
    if found:
        return found
    default_path = Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe"
    if default_path.exists():
        return str(default_path)
    return None


_CACHED_CODEX_EXE: Optional[str] = None


def find_codex_executable() -> Optional[str]:
    global _CACHED_CODEX_EXE
    if _CACHED_CODEX_EXE and os.path.exists(_CACHED_CODEX_EXE):
        return _CACHED_CODEX_EXE

    found = shutil.which("codex")
    if found:
        _CACHED_CODEX_EXE = found
        return found

    pattern = r"C:\Program Files\WindowsApps\OpenAI.Codex_*\app\resources\codex.exe"
    matches = sorted(glob.glob(pattern), reverse=True)
    if matches:
        _CACHED_CODEX_EXE = matches[0]
        return matches[0]

    # WindowsApps blocks directory listing, so query AppxPackage InstallLocation directly
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-AppxPackage OpenAI.Codex | Select-Object -First 1 -ExpandProperty InstallLocation)",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            **_hidden_subprocess_kwargs(),
        )
        loc = (proc.stdout or "").strip()
        if loc:
            candidate = Path(loc) / "app" / "resources" / "codex.exe"
            if candidate.exists():
                _CACHED_CODEX_EXE = str(candidate)
                return _CACHED_CODEX_EXE
    except Exception:
        pass

    return None


@dataclass
class SolverResult:
    answer: str
    mode_label: str
    elapsed_ms: int
    is_mock: bool = False
    error: str = ""


class BaseSolver(ABC):
    @abstractmethod
    def solve(self, image_bytes: bytes, mode_label: str) -> SolverResult:
        """Analyze the captured screenshot and return the answer."""


class FixedOutputSolver(BaseSolver):
    """固定占位输出（便于离线或纯 UI 调试）。"""

    def solve(self, image_bytes: bytes, mode_label: str) -> SolverResult:
        start = time.perf_counter()
        time.sleep(0.2)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return SolverResult(
            answer=FIXED_API_OUTPUT,
            mode_label=mode_label,
            elapsed_ms=elapsed_ms,
            is_mock=True,
        )


class AgyCliSolver(BaseSolver):
    """调用本地 Antigravity CLI (agy.exe) 读取截图并作答。"""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def solve(self, image_bytes: bytes, mode_label: str) -> SolverResult:
        start = time.perf_counter()
        exe = find_agy_executable()
        if not exe:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=0,
                error="未找到本地 agy.exe，请先安装 Antigravity CLI。",
            )

        model_id = self._config.resolved_agy_model_id()
        tmp_img = ""
        try:
            with tempfile.NamedTemporaryFile(
                prefix="peekmeup_", suffix=".png", delete=False
            ) as f:
                f.write(image_bytes)
                tmp_img = f.name

            prompt = (
                f"{self._config.system_prompt}\n\n"
                f"请使用文件读取工具查看本地截图文件：{tmp_img} ，识别其中题目并严格按上述规则作答。"
            )
            cmd = [
                exe,
                "--model",
                model_id,
                "--dangerously-skip-permissions",
                "--disable-slash-commands",
                "--output-format",
                "text",
                "--print-timeout",
                "90s",
                "-p",
                prompt,
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=95,
                **_hidden_subprocess_kwargs(),
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            stdout = _clean_plain_text(proc.stdout or "")
            if proc.returncode != 0 and not stdout:
                stderr = _clean_plain_text(proc.stderr or "")
                return SolverResult(
                    answer="",
                    mode_label=mode_label,
                    elapsed_ms=elapsed_ms,
                    error=f"agy CLI 调用失败 ({model_id})：{stderr or f'exit {proc.returncode}'}",
                )
            if not stdout:
                return SolverResult(
                    answer="",
                    mode_label=mode_label,
                    elapsed_ms=elapsed_ms,
                    error=f"agy CLI ({model_id}) 未返回有效内容。",
                )
            return SolverResult(
                answer=stdout,
                mode_label=mode_label,
                elapsed_ms=elapsed_ms,
                is_mock=False,
            )
        except subprocess.TimeoutExpired:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=int((time.perf_counter() - start) * 1000),
                error=f"agy CLI ({model_id}) 响应超时。",
            )
        except Exception as exc:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=int((time.perf_counter() - start) * 1000),
                error=f"agy CLI 执行异常：{exc}",
            )
        finally:
            if tmp_img:
                try:
                    os.remove(tmp_img)
                except OSError:
                    pass


class CodexCliSolver(BaseSolver):
    """调用本地 Codex CLI (codex.exe exec -i) 读取截图并作答。"""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def solve(self, image_bytes: bytes, mode_label: str) -> SolverResult:
        start = time.perf_counter()
        exe = find_codex_executable()
        if not exe:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=0,
                error="未找到本地 codex.exe，请确认已安装 Codex CLI / Codex 桌面端。",
            )

        model_slug, effort = self._config.resolved_codex_model_and_effort()
        tmp_img = ""
        tmp_out = ""
        try:
            with tempfile.NamedTemporaryFile(
                prefix="peekmeup_", suffix=".png", delete=False
            ) as f:
                f.write(image_bytes)
                tmp_img = f.name

            with tempfile.NamedTemporaryFile(
                prefix="peekmeup_out_", suffix=".txt", delete=False
            ) as f:
                tmp_out = f.name

            cmd = [
                exe,
                "exec",
                "-m",
                model_slug,
                "-c",
                f'model_reasoning_effort="{effort}"',
                "-i",
                tmp_img,
                "--ephemeral",
                "--skip-git-repo-check",
                "-o",
                tmp_out,
                self._config.system_prompt,
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=95,
                **_hidden_subprocess_kwargs(),
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            out_text = ""
            if os.path.exists(tmp_out):
                out_text = Path(tmp_out).read_text(encoding="utf-8", errors="replace")
            content = _clean_plain_text(out_text or proc.stdout or "")

            if proc.returncode != 0 and not content:
                stderr = _clean_plain_text(proc.stderr or "")
                return SolverResult(
                    answer="",
                    mode_label=mode_label,
                    elapsed_ms=elapsed_ms,
                    error=f"Codex CLI 调用失败 ({model_slug}/{effort})：{stderr or f'exit {proc.returncode}'}",
                )
            if not content:
                return SolverResult(
                    answer="",
                    mode_label=mode_label,
                    elapsed_ms=elapsed_ms,
                    error=f"Codex CLI ({model_slug}/{effort}) 未返回有效内容（可能额度不足）。",
                )
            return SolverResult(
                answer=content,
                mode_label=mode_label,
                elapsed_ms=elapsed_ms,
                is_mock=False,
            )
        except subprocess.TimeoutExpired:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=int((time.perf_counter() - start) * 1000),
                error=f"Codex CLI ({model_slug}/{effort}) 响应超时。",
            )
        except Exception as exc:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=int((time.perf_counter() - start) * 1000),
                error=f"Codex CLI 执行异常：{exc}",
            )
        finally:
            for p in (tmp_img, tmp_out):
                if p:
                    try:
                        os.remove(p)
                    except OSError:
                        pass


class OpenAISolver(BaseSolver):
    """OpenAI Vision API 直连实现。"""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def solve(self, image_bytes: bytes, mode_label: str) -> SolverResult:
        start = time.perf_counter()
        api_key = (self._config.openai_api_key or "").strip()
        if not api_key:
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=0,
                error="尚未配置 OpenAI API Key，请先在设置中填写，或切换为 agy / Codex CLI。",
            )

        b64_img = base64.b64encode(image_bytes).decode("ascii")
        base_url = self._config.openai_base_url.rstrip("/")
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._config.openai_model or "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": self._config.system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "请阅读图片中的题目并严格按规则作答："},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64_img}"},
                        },
                    ],
                },
            ],
            "max_tokens": 1000,
        }

        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            content = _clean_plain_text(data["choices"][0]["message"]["content"])
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return SolverResult(
                answer=content,
                mode_label=mode_label,
                elapsed_ms=elapsed_ms,
                is_mock=False,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return SolverResult(
                answer="",
                mode_label=mode_label,
                elapsed_ms=elapsed_ms,
                is_mock=False,
                error=f"OpenAI 接口调用失败：{exc}",
            )


def create_solver(config: AppConfig) -> BaseSolver:
    backend = (config.solver_backend or "agy").lower()
    if backend == "agy":
        return AgyCliSolver(config)
    if backend == "codex":
        return CodexCliSolver(config)
    if backend == "openai":
        return OpenAISolver(config)
    return FixedOutputSolver()

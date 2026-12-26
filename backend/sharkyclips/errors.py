"""Friendly errors and per-OS install hints for missing dependencies."""

from __future__ import annotations

import importlib
from types import ModuleType
import platform
import shutil


class SharkyClipsError(Exception):
    """An error meant to be shown to the user as-is, with an optional fix hint.

    user_fix (1.2.133): a step, a choice or an input of the user is missing ("Pick a time ..."), nothing is broken: the
    app shows it without "Report". Kinds with a code are listed in USER_FIX below instead."""

    def __init__(self, message: str, hint: str | None = None, code: str | None = None, user_fix: bool = False):
        super().__init__(message)
        if user_fix:
            self.user_fix = True
        self.message = message
        self.hint = hint
        if code:  # a machine-readable kind the UI can act on (1.2.78); left unset otherwise
            self.code = code


# Failures the user fixes (or simply waits out) themselves: no "Report" button, they are not bugs (issues #24, #28, #46, #53).
USER_FIX = frozenset({
    "quotaExceeded", "uploadLimitExceeded", "uploads_full", "not_connected", "signed_out", "auth", "quota", "account", "rate_limit",
    "sample", "project_gone", "not_retryable", "too_soon", "disk_full", "login_required", "video_unavailable", "video_too_short",
    "vod_gone", "vod_live", "vod_region", "vod_subscriber_only", "vod_protected", "yt_bot_check", "yt_cookies_failed", "no_network",
    "photo_bad", "photo_big", "photo_full", "photo_twice", "photo_type", "no_photos", "logo_bad", "voice_setup", "needs_pin",
    "bad_range", "too_short", "too_long", "part_format", "part_order", "part_past_end", "part_short", "part_full",
    "model_offline", "model_disk"})


def is_user_fix(exc: BaseException) -> bool:
    """Is this something the user fixes themselves (not a bug to report)?"""
    return bool(getattr(exc, "user_fix", False) or getattr(exc, "code", None) in USER_FIX or getattr(exc, "reason", None) in USER_FIX)


def os_key() -> str:
    return {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")


# Exact install commands for external tools, per OS.
INSTALL_COMMANDS: dict[str, dict[str, str]] = {
    "ffmpeg": {
        "windows": "winget install --id Gyan.FFmpeg -e   (then open a NEW terminal)",
        "macos": "brew install ffmpeg",
        "linux": "sudo apt install ffmpeg   (or your distro's package manager)",
    },
    "deno": {
        "windows": "winget install --id DenoLand.Deno -e   (then open a NEW terminal)",
        "macos": "brew install deno",
        "linux": "curl -fsSL https://deno.land/install.sh | sh",
    },
    "python": {
        "windows": "winget install --id Python.Python.3.12 -e",
        "macos": "brew install python@3.12",
        "linux": "sudo apt install python3.12 python3.12-venv",
    },
}


def install_hint(tool: str) -> str:
    return INSTALL_COMMANDS[tool][os_key()]


def pip_hint(*packages: str) -> str:
    quoted = " ".join(f'"{p}"' if any(c in p for c in "[]<>=") else p for p in packages)
    return f"python -m pip install -U {quoted}   (inside the activated venv)"


def require_tool(name: str, install_key: str | None = None) -> str:
    """Return the absolute path of an executable on PATH or raise a friendly error."""
    path = shutil.which(name)
    if path:
        return path
    key = install_key or name
    hint = install_hint(key) if key in INSTALL_COMMANDS else None
    raise SharkyClipsError(f"'{name}' was not found on your PATH.", hint)


def require_module(module: str, pip_name: str | None = None) -> ModuleType:
    """Import a Python module or raise a friendly error with the pip command."""
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise SharkyClipsError(
            f"Python package '{pip_name or module}' is not installed ({exc}).",
            pip_hint(pip_name or module),
        ) from exc

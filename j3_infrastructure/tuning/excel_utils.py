"""Excel sheet name sanitization helpers (Excel has 31 char + forbidden char limits)."""
from __future__ import annotations

import re


def safe_name(text: str) -> str:
    """Filesystem/sheet-friendly name (alphanumeric, dot, dash, underscore)."""
    return re.sub(r"[^0-9A-Za-z._-]+", "_", str(text)).strip("_") or "item"


def sanitize_excel_sheet_title(text: str) -> str:
    """Excel sheet 이름 제약 (금지문자 ``: \\ / ? * [ ]`` + 31자) 만족."""
    sanitized = re.sub(r"[:\\/?*\[\]]", "_", str(text)).strip()
    if not sanitized:
        sanitized = "sheet"
    return sanitized[:31]


def make_unique_excel_sheet_title(base_title: str, used_titles: set) -> str:
    """동일 시트명이 반복되면 ``_2``, ``_3`` 접미사로 고유화."""
    title = sanitize_excel_sheet_title(base_title)
    if title not in used_titles:
        used_titles.add(title)
        return title

    idx = 2
    while True:
        suffix = f"_{idx}"
        candidate = f"{title[: 31 - len(suffix)]}{suffix}"
        if candidate not in used_titles:
            used_titles.add(candidate)
            return candidate
        idx += 1

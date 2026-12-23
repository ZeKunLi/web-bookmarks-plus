#!/usr/bin/python3
"""Alfred Script Filter: search Safari + Chrome bookmarks and open in place.

Every bookmark item carries the default browser (Enter) as its ``arg`` and a
``mods`` dictionary mapping modifier keys to the other configured, installed
browsers. Pressing Enter or a modifier+Enter passes a JSON open arg
(``url`` + ``browser``) straight to ``open_url.py``, so the bookmark is opened
in the chosen browser without a second browser-selection stage.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bookmarks_core import (  # noqa: E402
    Bookmark,
    BookmarkSourceError,
    BrowserTarget,
    configure_stdout,
    configured_browser_targets,
    encode_open_arg,
    env_flag,
    load_combined_bookmarks,
    search_bookmarks,
    stable_uid,
)

WORKFLOW_DIR = SCRIPT_DIR.parent
ICON_PATH = WORKFLOW_DIR / "icon.png"
MAX_RESULTS = 250

# Slot order: bare Enter first, then the five modifiers Alfred supports on
# Script Filter items. Browsers beyond these slots are reported as unmapped.
# Tuple: (Alfred mods key, key symbol shown in the result subtitle).
BROWSER_KEY_SLOTS: Tuple[Tuple[Optional[str], str], ...] = (
    (None, "↩"),
    ("alt", "⌥"),
    ("ctrl", "⌃"),
    ("cmd", "⌘"),
    ("shift", "⇧"),
    ("fn", "fn"),
)
MAX_MAPPED_BROWSERS = len(BROWSER_KEY_SLOTS)


def _icon() -> Optional[Dict[str, str]]:
    if ICON_PATH.is_file():
        return {"path": str(ICON_PATH)}
    return None


def _invalid_item(uid: str, title: str, subtitle: str) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "uid": uid,
        "title": title,
        "subtitle": subtitle,
        "valid": False,
    }
    icon = _icon()
    if icon:
        item["icon"] = icon
    return item


def browser_key_slots(
    targets: Sequence[BrowserTarget],
) -> List[Tuple[str, str, BrowserTarget]]:
    """Return ``(mods_key, symbol, target)`` for each mapped browser."""
    slots: List[Tuple[str, str, BrowserTarget]] = []
    for (mod_key, symbol), target in zip(BROWSER_KEY_SLOTS, targets):
        if mod_key is None:
            mod_key = ""
        slots.append((mod_key, symbol, target))
    return slots


def _mapping_hint(slots: Sequence[Tuple[str, str, BrowserTarget]], unmapped: int) -> str:
    parts = [f"{symbol} 打开 {target.label}" for _mod_key, symbol, target in slots]
    hint = " · ".join(parts)
    if unmapped > 0:
        hint += f" · 另有 {unmapped} 个未映射"
    return hint


def _item_for_bookmark(
    bookmark: Bookmark,
    slots: Sequence[Tuple[str, str, BrowserTarget]],
    icon: Optional[Dict[str, str]],
    unmapped: int = 0,
) -> Dict[str, Any]:
    folder = bookmark.folder_display_label
    host = bookmark.host or bookmark.url
    sources = "、".join(bookmark.source_names) or "未知来源"
    # First line: which key opens which browser. Second line: bookmark metadata.
    subtitle = (
        f"{_mapping_hint(slots, unmapped)}\n"
        f"{sources}  ·  {folder}  ·  {host}"
    )

    _default_mod, _default_symbol, default_target = slots[0]
    item: Dict[str, Any] = {
        "uid": stable_uid(bookmark),
        "title": bookmark.title,
        "subtitle": subtitle,
        "arg": encode_open_arg(bookmark.url, default_target.browser_key),
        "valid": True,
        "text": {
            "copy": bookmark.url,
            "largetype": f"{bookmark.title}\n{bookmark.url}\n{folder}\n来源：{sources}",
        },
    }

    mods: Dict[str, Any] = {}
    for mod_key, symbol, target in slots[1:]:
        if not mod_key:
            continue
        key_label = "fn" if mod_key == "fn" else symbol
        mods[mod_key] = {
            "valid": True,
            "arg": encode_open_arg(bookmark.url, target.browser_key),
            "subtitle": f"{key_label} + Enter：用 {target.label} 打开",
        }
    if mods:
        item["mods"] = mods

    if icon:
        item["icon"] = icon
    return item


def _overflow_item(unmapped_targets: Sequence[BrowserTarget]) -> Dict[str, Any]:
    names = "、".join(target.label for target in unmapped_targets)
    return _invalid_item(
        "web-bookmarks-plus-browser-overflow",
        f"另有 {len(unmapped_targets)} 个已安装浏览器未映射",
        (
            f"未映射：{names} · 结果页最多直接映射 {MAX_MAPPED_BROWSERS} 个浏览器"
            "（↩/⌥/⌃/⌘/⇧/fn）；可在 Configure Workflow 的「浏览器列表与顺序」中"
            "把常用浏览器调到前 6 位"
        ),
    )


def build_items(query: str, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    env_map = os.environ if env is None else env
    include_reading_list = env_flag(env_map, "bookmark_include_reading_list")
    icon = _icon()

    targets = configured_browser_targets(env=env_map)
    if not targets:
        return {
            "items": [
                _invalid_item(
                    "web-bookmarks-plus-no-browser",
                    "未检测到已安装的浏览器",
                    "已按配置扫描 Applications，只显示真正安装的浏览器；可在 Configure Workflow 的浏览器列表与自定义浏览器应用路径中调整",
                )
            ]
        }

    slots = browser_key_slots(targets[:MAX_MAPPED_BROWSERS])
    unmapped_targets = targets[MAX_MAPPED_BROWSERS:]
    unmapped = len(unmapped_targets)

    try:
        result = load_combined_bookmarks(
            include_reading_list=include_reading_list,
            env=env_map,
        )
    except BookmarkSourceError as exc:
        return {"items": [_invalid_item("web-bookmarks-plus-source-error", "无法读取书签", str(exc))]}

    bookmarks = list(result.bookmarks)
    matches = search_bookmarks(bookmarks, query, limit=MAX_RESULTS)
    if not matches:
        if not bookmarks:
            subtitle = f"数据源：{result.source_summary}（仅列出 http/https 书签）"
            if result.warnings:
                subtitle += " · " + "；".join(result.warnings)
            return {
                "items": [
                    _invalid_item("web-bookmarks-plus-empty", "没有找到可用的书签", subtitle)
                ]
            }
        subtitle = (
            f"未找到包含「{query.strip()}」的书签 · 共 {len(bookmarks)} 条"
            f"（{result.source_summary}）"
        )
        return {"items": [_invalid_item("web-bookmarks-plus-no-match", "没有匹配的书签", subtitle)]}

    items = [
        _item_for_bookmark(bookmark, slots, icon, unmapped=unmapped)
        for bookmark in matches
    ]
    if result.warnings:
        warning_text = "；".join(result.warnings)
        items.append(
            _invalid_item(
                "web-bookmarks-plus-warning",
                "部分书签来源读取失败（已跳过）",
                warning_text,
            )
        )
    if unmapped_targets:
        items.append(_overflow_item(unmapped_targets))
    return {
        "skipknowledge": False,
        # An unassigned modifier combination must not fall back to Enter, which
        # would silently open the bookmark in the default browser instead of
        # the browser the user expected.
        "strictmods": True,
        "items": items,
    }


def main(argv: Optional[List[str]] = None) -> int:
    configure_stdout()
    args = sys.argv[1:] if argv is None else argv
    query = " ".join(args).strip()
    try:
        payload = build_items(query)
    except Exception as exc:  # never emit non-JSON output to Alfred
        payload = {"items": [_invalid_item("web-bookmarks-plus-error", "搜索书签时出错", str(exc))]}
    json.dump(payload, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

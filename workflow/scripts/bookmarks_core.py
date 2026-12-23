#!/usr/bin/python3
"""Core logic for the Web Bookmarks Plus Alfred workflow.

This module intentionally uses only the Python standard library so it can run
with the system /usr/bin/python3 on macOS (Python 3.9+) without installation.
"""

from __future__ import annotations

import hashlib
import json
import os
import plistlib
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import unquote, urlsplit, urlunsplit

BUNDLE_ID = "com.lizekun.safari-bookmarks"
ALLOWED_URL_SCHEMES = ("http", "https")
DEFAULT_PLIST = "~/Library/Safari/Bookmarks.plist"
DEFAULT_HTML = "~/Library/Safari/Bookmarks.html"
DEFAULT_CHROME_DIR = "~/Library/Application Support/Google/Chrome"
READING_LIST_CONTAINER = "com.apple.ReadingList"
READING_LIST_LABEL = "阅读列表"
SPECIAL_ROOT_FOLDERS = ("BookmarksBar", "BookmarksMenu")
CHROME_ROOT_LABELS = {
    "bookmark_bar": "书签栏",
    "other": "其他书签",
    "synced": "移动设备书签",
}


class BookmarkSourceError(RuntimeError):
    """Raised when no usable bookmark data source can be read."""


class BookmarkOpenError(RuntimeError):
    """Raised when a bookmark URL cannot be opened."""


@dataclass(frozen=True)
class Bookmark:
    title: str
    url: str
    folder: Tuple[str, ...] = ()
    source: str = ""
    index: int = 0
    origin: str = ""
    source_label: str = ""
    sources: Tuple[str, ...] = ()
    folder_labels: Tuple[str, ...] = ()

    @property
    def folder_label(self) -> str:
        return folder_display(self.folder)

    @property
    def folder_display_label(self) -> str:
        primary = self.folder_label
        count = len(self.folder_labels)
        if count > 1:
            return f"{primary} 等 {count} 处"
        return primary

    @property
    def host(self) -> str:
        return host_of(self.url)

    @property
    def source_names(self) -> Tuple[str, ...]:
        if self.sources:
            return tuple(self.sources)
        if self.source_label:
            return (self.source_label,)
        if self.origin == "chrome":
            return ("Chrome",)
        if self.origin.startswith("safari"):
            return ("Safari",)
        return ()


@dataclass(frozen=True)
class BookmarkLoadResult:
    bookmarks: Tuple[Bookmark, ...] = ()
    safari_source: str = ""
    safari_raw_count: int = 0
    chrome_sources: Tuple[str, ...] = ()
    chrome_raw_count: int = 0
    warnings: Tuple[str, ...] = ()

    @property
    def source_summary(self) -> str:
        parts: List[str] = []
        if self.safari_source:
            parts.append(f"Safari {self.safari_raw_count} 条")
        if self.chrome_sources:
            profiles = len(self.chrome_sources)
            parts.append(f"Chrome {self.chrome_raw_count} 条（{profiles} 个 profile）")
        return " + ".join(parts) if parts else "无"


@dataclass(frozen=True)
class BrowserSpec:
    key: str
    label: str
    app: str = ""
    bundle: str = ""
    paths: Tuple[str, ...] = ()


BROWSER_SPECS: Dict[str, BrowserSpec] = {
    "system": BrowserSpec(key="system", label="系统默认浏览器"),
    "chrome": BrowserSpec(
        key="chrome",
        label="Google Chrome",
        app="Google Chrome",
        bundle="com.google.Chrome",
        paths=("~/Applications/Google Chrome.app", "/Applications/Google Chrome.app"),
    ),
    "safari": BrowserSpec(
        key="safari",
        label="Safari",
        app="Safari",
        bundle="com.apple.Safari",
        paths=(
            "/Applications/Safari.app",
            "/System/Applications/Safari.app",
            "/System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app",
        ),
    ),
    "arc": BrowserSpec(
        key="arc",
        label="Arc",
        app="Arc",
        bundle="company.thebrowser.Browser",
        paths=("~/Applications/Arc.app", "/Applications/Arc.app"),
    ),
    "edge": BrowserSpec(
        key="edge",
        label="Microsoft Edge",
        app="Microsoft Edge",
        bundle="com.microsoft.edgemac",
        paths=("~/Applications/Microsoft Edge.app", "/Applications/Microsoft Edge.app"),
    ),
    "firefox": BrowserSpec(
        key="firefox",
        label="Firefox",
        app="Firefox",
        bundle="org.mozilla.firefox",
        paths=("~/Applications/Firefox.app", "/Applications/Firefox.app"),
    ),
    "brave": BrowserSpec(
        key="brave",
        label="Brave Browser",
        app="Brave Browser",
        bundle="com.brave.Browser",
        paths=("~/Applications/Brave Browser.app", "/Applications/Brave Browser.app"),
    ),
    "chromium": BrowserSpec(
        key="chromium",
        label="Chromium",
        app="Chromium",
        bundle="org.chromium.Chromium",
        paths=("~/Applications/Chromium.app", "/Applications/Chromium.app"),
    ),
    "opera": BrowserSpec(
        key="opera",
        label="Opera",
        app="Opera",
        bundle="com.operasoftware.Opera",
        paths=("~/Applications/Opera.app", "/Applications/Opera.app"),
    ),
    "vivaldi": BrowserSpec(
        key="vivaldi",
        label="Vivaldi",
        app="Vivaldi",
        bundle="com.vivaldi.Vivaldi",
        paths=("~/Applications/Vivaldi.app", "/Applications/Vivaldi.app"),
    ),
    "custom": BrowserSpec(key="custom", label="自定义应用"),
}

# Default order used to map installed browsers to result keys (Enter, then
# ⌥/⌃/⌘/⇧/fn). Only browsers that are actually installed are shown. Users can
# override this list and its order via the workflow configuration variable
# `bookmark_browsers`; the first installed browser becomes the Enter default.
DEFAULT_BROWSER_ORDER = (
    "chrome",
    "safari",
    "arc",
    "edge",
    "firefox",
    "brave",
    "chromium",
    "opera",
    "vivaldi",
    "custom",
)

# Fixed order used when scanning /Applications for known browsers.
BROWSER_SCAN_ORDER = tuple(key for key in DEFAULT_BROWSER_ORDER if key != "custom")

_BROWSER_ALIASES = {
    "system": "system",
    "default": "system",
    "system default": "system",
    "系统默认": "system",
    "系统默认浏览器": "system",
    "跟随系统默认": "system",
    "默认": "system",
    "默认浏览器": "system",
    "chrome": "chrome",
    "google chrome": "chrome",
    "googlechrome": "chrome",
    "谷歌": "chrome",
    "谷歌浏览器": "chrome",
    "safari": "safari",
    "safari浏览器": "safari",
    "arc": "arc",
    "edge": "edge",
    "microsoft edge": "edge",
    "msedge": "edge",
    "firefox": "firefox",
    "mozilla firefox": "firefox",
    "brave": "brave",
    "brave browser": "brave",
    "chromium": "chromium",
    "opera": "opera",
    "vivaldi": "vivaldi",
    "custom": "custom",
    "自定义": "custom",
    "自定义应用": "custom",
}

_BUNDLE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)+$")


# ---------------------------------------------------------------------------
# Bookmark loading
# ---------------------------------------------------------------------------


def folder_display(folder: Sequence[str]) -> str:
    parts = [str(part).strip() for part in folder if str(part).strip()]
    if not parts:
        return "书签栏"
    return " / ".join(parts)


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).netloc or "").strip()
    except ValueError:
        return ""


def is_openable_url(url: str) -> bool:
    if not isinstance(url, str):
        return False
    candidate = url.strip()
    if not candidate or any(ch.isspace() for ch in candidate):
        return False
    try:
        parts = urlsplit(candidate)
    except ValueError:
        return False
    return parts.scheme.lower() in ALLOWED_URL_SCHEMES and bool(parts.netloc)


def _clean_title(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\x00", "").strip()


def _leaf_title(node: Mapping[str, Any], url: str) -> str:
    uri = node.get("URIDictionary")
    title = ""
    if isinstance(uri, Mapping):
        title = _clean_title(uri.get("title"))
    if not title:
        title = _clean_title(node.get("Title"))
    if not title:
        host = host_of(url)
        title = host or url
    return title


def _walk_plist(
    node: Mapping[str, Any],
    path: List[str],
    out: List[Bookmark],
    source: str,
    include_reading_list: bool,
) -> None:
    node_type = node.get("WebBookmarkType")
    if node_type == "WebBookmarkTypeLeaf":
        url = node.get("URLString") or node.get("URL") or ""
        if isinstance(url, bytes):
            url = url.decode("utf-8", errors="replace")
        url = url.strip() if isinstance(url, str) else ""
        if not is_openable_url(url):
            return
        title = _leaf_title(node, url)
        out.append(
            Bookmark(
                title=title,
                url=url,
                folder=tuple(path),
                source=source,
                index=len(out),
                origin="safari",
                source_label="Safari",
            )
        )
        return

    if node_type != "WebBookmarkTypeList":
        # WebBookmarkTypeProxy (History, etc.) and unknown nodes are skipped.
        return

    title = _clean_title(node.get("Title"))
    next_path = list(path)
    if title == READING_LIST_CONTAINER:
        if not include_reading_list:
            return
        next_path.append(READING_LIST_LABEL)
    elif title in SPECIAL_ROOT_FOLDERS and not next_path:
        # Don't show "BookmarksBar / ..." in subtitles; bookmarks directly in
        # the bookmark bar simply show "书签栏".
        pass
    elif title:
        next_path.append(title)

    children = node.get("Children") or []
    if isinstance(children, list):
        for child in children:
            if isinstance(child, Mapping):
                _walk_plist(child, next_path, out, source, include_reading_list)


def load_from_plist(path: Path, include_reading_list: bool = False) -> List[Bookmark]:
    """Read Safari's binary/XML Bookmarks.plist and return http(s) bookmarks."""
    try:
        with open(path, "rb") as handle:
            root = plistlib.load(handle)
    except (OSError, plistlib.InvalidFileException, ValueError) as exc:
        raise BookmarkSourceError(f"无法读取 {path}: {exc}") from exc

    if not isinstance(root, dict) or not isinstance(root.get("Children"), list):
        raise BookmarkSourceError(f"{path} 不是有效的 Safari Bookmarks.plist（缺少 Children）")

    bookmarks: List[Bookmark] = []
    source = str(path)
    for child in root["Children"]:
        if isinstance(child, dict):
            _walk_plist(child, [], bookmarks, source, include_reading_list)
    return bookmarks


class _NetscapeBookmarkHTMLParser(HTMLParser):
    """Minimal Netscape bookmark HTML parser (Safari exported bookmarks)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.bookmarks: List[Bookmark] = []
        self._folder_stack: List[Optional[str]] = []
        self._pending_folder: Optional[str] = None
        self._capture: Optional[str] = None
        self._buffer: List[str] = []
        self._link_url: str = ""
        self._source: str = ""

    def set_source(self, source: str) -> None:
        self._source = source

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        if tag == "h3":
            self._capture = "folder"
            self._buffer = []
        elif tag == "a":
            attr_map = {key.lower(): (value or "") for key, value in attrs}
            self._link_url = attr_map.get("href", "")
            self._capture = "link"
            self._buffer = []
        elif tag == "dl":
            self._folder_stack.append(self._pending_folder)
            self._pending_folder = None

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "h3" and self._capture == "folder":
            name = "".join(self._buffer).strip()
            self._pending_folder = name or None
            self._capture = None
            self._buffer = []
        elif tag == "a" and self._capture == "link":
            title = _clean_title("".join(self._buffer))
            href = self._link_url.strip()
            if is_openable_url(href):
                folder = self._normalised_folder()
                self.bookmarks.append(
                    Bookmark(
                        title=title or host_of(href) or href,
                        url=href,
                        folder=folder,
                        source=self._source,
                        index=len(self.bookmarks),
                        origin="safari-html",
                        source_label="Safari HTML",
                    )
                )
            self._capture = None
            self._buffer = []
            self._link_url = ""
        elif tag == "dl":
            if self._folder_stack:
                self._folder_stack.pop()

    def handle_data(self, data: str) -> None:
        if self._capture in ("folder", "link"):
            self._buffer.append(data)

    def _normalised_folder(self) -> Tuple[str, ...]:
        parts = [part for part in self._folder_stack if part]
        if parts and parts[0] in SPECIAL_ROOT_FOLDERS:
            parts = parts[1:]
        normalised: List[str] = []
        for part in parts:
            if part == READING_LIST_CONTAINER:
                normalised.append(READING_LIST_LABEL)
            else:
                normalised.append(part)
        return tuple(normalised)


def load_from_html(path: Path) -> List[Bookmark]:
    """Read a Netscape bookmark HTML export (including Safari's export)."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise BookmarkSourceError(f"无法读取 {path}: {exc}") from exc

    text = None
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "gb18030", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = data.decode("utf-8", errors="replace")

    parser = _NetscapeBookmarkHTMLParser()
    parser.set_source(str(path))
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:  # HTMLParser is lenient, but guard malformed input
        raise BookmarkSourceError(f"解析书签 HTML 失败 {path}: {exc}") from exc
    return parser.bookmarks


def _unique_existing_paths(candidates: Iterable[Path]) -> List[Path]:
    seen = set()
    result: List[Path] = []
    for candidate in candidates:
        try:
            expanded = candidate.expanduser()
            key = str(expanded)
        except RuntimeError:
            continue
        if key in seen:
            continue
        seen.add(key)
        if expanded.is_file():
            result.append(expanded)
    return result


def load_bookmarks(
    plist_path: Optional[Path] = None,
    html_path: Optional[Path] = None,
    include_reading_list: bool = False,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[List[Bookmark], str]:
    """Load bookmarks from Safari plist, falling back to exported HTML.

    Returns ``(bookmarks, source_description)``.
    """
    env_map = os.environ if env is None else env

    if html_path is not None:
        html = Path(html_path).expanduser()
        return load_from_html(html), str(html)

    plist_env = env_map.get("SAFARI_BOOKMARKS_PLIST", "").strip()
    plist = Path(plist_path).expanduser() if plist_path is not None else Path(plist_env or DEFAULT_PLIST).expanduser()

    errors: List[str] = []
    if plist.is_file():
        try:
            return load_from_plist(plist, include_reading_list=include_reading_list), str(plist)
        except BookmarkSourceError as exc:
            errors.append(str(exc))
    else:
        errors.append(f"文件不存在：{plist}")

    html_candidates: List[Path] = []
    configured_html = env_map.get("bookmark_html_file", "").strip()
    env_html = env_map.get("SAFARI_BOOKMARKS_HTML", "").strip()
    if configured_html:
        html_candidates.append(Path(configured_html))
    if env_html:
        html_candidates.append(Path(env_html))
    html_candidates.append(Path(DEFAULT_HTML))

    for candidate in _unique_existing_paths(html_candidates):
        try:
            return load_from_html(candidate), str(candidate)
        except BookmarkSourceError as exc:
            errors.append(str(exc))

    raise BookmarkSourceError(
        "无法读取 Safari 书签。"
        + (" 详情：" + "；".join(errors) if errors else "")
        + " 可授权 Alfred 完全磁盘访问权限，或在 Workflow Configuration 中指定导出的书签 HTML 文件。"
    )


# ---------------------------------------------------------------------------
# Chrome bookmarks & combined sources
# ---------------------------------------------------------------------------


def normalise_url_key(url: str) -> str:
    """Normalise a URL for duplicate detection across bookmark sources."""
    text = (url or "").strip()
    try:
        parts = urlsplit(text)
    except ValueError:
        return text
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path or ""
    if path == "/":
        path = ""
    elif path.endswith("/"):
        path = path.rstrip("/")
    return urlunsplit((scheme, netloc, path, parts.query, parts.fragment))


def _walk_chrome_node(
    node: Mapping[str, Any],
    parent_path: Tuple[str, ...],
    out: List[Bookmark],
    source_path: str,
    source_label: str,
) -> None:
    if not isinstance(node, Mapping):
        return
    node_type = node.get("type")
    if node_type == "url":
        url = node.get("url") or ""
        url = url.strip() if isinstance(url, str) else ""
        if not is_openable_url(url):
            return
        title = _clean_title(node.get("name")) or host_of(url) or url
        out.append(
            Bookmark(
                title=title,
                url=url,
                folder=parent_path,
                source=source_path,
                index=len(out),
                origin="chrome",
                source_label=source_label,
            )
        )
        return

    if node_type not in (None, "", "folder"):
        return
    name = _clean_title(node.get("name"))
    next_path = list(parent_path)
    if name:
        next_path.append(name)
    children = node.get("children") or []
    if isinstance(children, list):
        for child in children:
            if isinstance(child, Mapping):
                _walk_chrome_node(child, tuple(next_path), out, source_path, source_label)


def load_from_chrome_file(path: Path, profile_name: str = "") -> List[Bookmark]:
    """Read one Chrome ``Bookmarks`` JSON file and return http(s) bookmarks."""
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            root = json.load(handle)
    except (OSError, ValueError, TypeError) as exc:
        raise BookmarkSourceError(f"无法读取 Chrome 书签 {path}: {exc}") from exc

    if not isinstance(root, Mapping) or not isinstance(root.get("roots"), Mapping):
        raise BookmarkSourceError(f"{path} 不是有效的 Chrome Bookmarks JSON（缺少 roots）")

    profile = profile_name or path.parent.name or "Default"
    source_label = f"Chrome（{profile}）"
    roots = root["roots"]
    ordered_root_keys: List[str] = [key for key in ("bookmark_bar", "other", "synced") if key in roots]
    ordered_root_keys.extend(sorted(str(key) for key in roots.keys() if key not in ordered_root_keys))

    bookmarks: List[Bookmark] = []
    for root_key in ordered_root_keys:
        root_node = roots.get(root_key)
        if not isinstance(root_node, Mapping):
            continue
        fallback = CHROME_ROOT_LABELS.get(root_key, str(root_key))
        root_label = _clean_title(root_node.get("name")) or fallback
        base_path: Tuple[str, ...] = (root_label,) if root_label else ()
        children = root_node.get("children") or []
        if isinstance(children, list):
            for child in children:
                if isinstance(child, Mapping):
                    _walk_chrome_node(child, base_path, bookmarks, str(path), source_label)
    return bookmarks


def _chrome_profile_sort_key(path: Path) -> Tuple[int, int, str]:
    name = path.parent.name if path.is_file() else path.name
    lowered = name.lower()
    if lowered == "default":
        return (0, 0, lowered)
    if lowered.startswith("profile "):
        suffix = name[len("Profile ") :].strip()
        if suffix.isdigit():
            return (1, int(suffix), lowered)
    return (2, 0, lowered)


def chrome_bookmark_files(base_dir: Path) -> List[Path]:
    """Return Chrome ``*/Bookmarks`` files under ``base_dir`` (all profiles)."""
    base = Path(base_dir).expanduser()
    if not base.is_dir():
        return []
    try:
        entries = list(base.iterdir())
    except OSError:
        return []
    profile_dirs = [entry for entry in entries if entry.is_dir() and not entry.name.startswith(".")]
    profile_dirs.sort(key=_chrome_profile_sort_key)
    files: List[Path] = []
    for profile_dir in profile_dirs:
        candidate = profile_dir / "Bookmarks"
        if candidate.is_file():
            files.append(candidate)
    return files


def load_from_chrome_dir(base_dir: Path) -> Tuple[List[Bookmark], List[str], List[str]]:
    """Read all Chrome profiles under ``base_dir``.

    Returns ``(bookmarks, source_paths, warnings)``. Per-profile failures are
    isolated and reported in ``warnings`` so Safari bookmarks keep working.
    """
    bookmarks: List[Bookmark] = []
    sources: List[str] = []
    warnings: List[str] = []
    for bookmark_file in chrome_bookmark_files(base_dir):
        profile = bookmark_file.parent.name
        try:
            loaded = load_from_chrome_file(bookmark_file, profile_name=profile)
        except BookmarkSourceError as exc:
            warnings.append(f"Chrome（{profile}）书签读取失败，已跳过：{exc}")
            continue
        bookmarks.extend(loaded)
        sources.append(str(bookmark_file))
    return bookmarks, sources, warnings


def dedupe_bookmarks(bookmarks: Iterable[Bookmark]) -> List[Bookmark]:
    """Merge bookmarks with the same normalised URL, combining their sources."""
    merged: List[Bookmark] = []
    index_by_url: Dict[str, int] = {}

    for bookmark in bookmarks:
        key = normalise_url_key(bookmark.url)
        existing_index = index_by_url.get(key)
        if existing_index is None:
            labels = bookmark.folder_labels or (bookmark.folder_label,)
            if bookmark.sources:
                new_sources: Tuple[str, ...] = bookmark.sources
            elif bookmark.source_label:
                new_sources = (bookmark.source_label,)
            else:
                new_sources = ()
            merged.append(
                Bookmark(
                    title=bookmark.title,
                    url=bookmark.url,
                    folder=bookmark.folder,
                    source=bookmark.source,
                    index=len(merged),
                    origin=bookmark.origin,
                    source_label=bookmark.source_label,
                    sources=tuple(new_sources),
                    folder_labels=tuple(labels),
                )
            )
            index_by_url[key] = len(merged) - 1
            continue

        existing = merged[existing_index]
        source_names = list(existing.sources) or list(existing.source_names)
        for label in bookmark.source_names:
            if label and label not in source_names:
                source_names.append(label)
        folder_labels = list(existing.folder_labels)
        current_label = bookmark.folder_label
        if current_label and current_label not in folder_labels:
            folder_labels.append(current_label)
        merged[existing_index] = Bookmark(
            title=existing.title,
            url=existing.url,
            folder=existing.folder,
            source=existing.source,
            index=existing.index,
            origin=existing.origin or bookmark.origin,
            source_label=existing.source_label,
            sources=tuple(source_names),
            folder_labels=tuple(folder_labels),
        )
    return merged


def load_combined_bookmarks(
    plist_path: Optional[Path] = None,
    html_path: Optional[Path] = None,
    chrome_dir: Optional[Path] = None,
    include_reading_list: bool = False,
    env: Optional[Mapping[str, str]] = None,
) -> BookmarkLoadResult:
    """Load Safari + Chrome bookmarks, deduplicating URLs across sources.

    Chrome failures are isolated and never prevent Safari results from being
    returned. Raises BookmarkSourceError only when Safari is unreadable and no
    Chrome bookmarks could be loaded either.
    """
    env_map = os.environ if env is None else env

    warnings: List[str] = []
    safari_bookmarks: List[Bookmark] = []
    safari_source = ""
    safari_error = ""
    try:
        safari_bookmarks, safari_source = load_bookmarks(
            plist_path=plist_path,
            html_path=html_path,
            include_reading_list=include_reading_list,
            env=env_map,
        )
    except BookmarkSourceError as exc:
        safari_error = str(exc)
        warnings.append(safari_error)

    if chrome_dir is not None:
        chrome_base = Path(chrome_dir).expanduser()
    else:
        configured_chrome = env_map.get("CHROME_BOOKMARKS_DIR", "").strip()
        chrome_base = Path(configured_chrome or DEFAULT_CHROME_DIR).expanduser()

    chrome_bookmarks, chrome_sources, chrome_warnings = load_from_chrome_dir(chrome_base)
    warnings.extend(chrome_warnings)

    if safari_error and not chrome_bookmarks:
        detail = "；".join(warnings) if warnings else safari_error
        raise BookmarkSourceError(
            "无法读取 Safari 或 Chrome 书签。"
            + (f" 详情：{detail}" if detail else "")
            + " 可授权 Alfred 完全磁盘访问权限，或在 Workflow Configuration 中指定导出的书签 HTML 文件。"
        )

    combined = dedupe_bookmarks(list(safari_bookmarks) + list(chrome_bookmarks))
    return BookmarkLoadResult(
        bookmarks=tuple(combined),
        safari_source=safari_source,
        safari_raw_count=len(safari_bookmarks) if safari_source else 0,
        chrome_sources=tuple(chrome_sources),
        chrome_raw_count=len(chrome_bookmarks),
        warnings=tuple(warnings),
    )


# ---------------------------------------------------------------------------
# Search & ranking
# ---------------------------------------------------------------------------


def _normalise(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").lower()


def _search_fields(bookmark: Bookmark) -> Tuple[str, str, str, str]:
    title = _normalise(bookmark.title)
    folder = _normalise(bookmark.folder_label)
    url = _normalise(unquote(bookmark.url))
    host = _normalise(bookmark.host)
    return title, folder, url, host


def score_bookmark(bookmark: Bookmark, query: str) -> Optional[float]:
    """Return a relevance score, or None if not all query tokens match."""
    query_norm = _normalise(query).strip()
    if not query_norm:
        return 0.0
    tokens = query_norm.split()
    title, folder, url, host = _search_fields(bookmark)
    combined = " ".join((title, folder, url, host))
    if not all(token in combined for token in tokens):
        return None

    score = 0.0
    for token in tokens:
        if token == title:
            score += 140.0
        elif title.startswith(token):
            score += 90.0
        elif token in title:
            score += 55.0
        elif token in folder:
            score += 28.0
        elif token in host:
            score += 18.0
        elif token in url:
            score += 10.0
        else:
            score += 1.0

    if query_norm == title:
        score += 160.0
    elif title.startswith(query_norm):
        score += 60.0
    elif query_norm in title:
        score += 35.0
    if query_norm in folder:
        score += 12.0
    if query_norm in host:
        score += 8.0
    return score


def search_bookmarks(bookmarks: Sequence[Bookmark], query: str, limit: int = 250) -> List[Bookmark]:
    if limit <= 0:
        return []
    query_norm = _normalise(query).strip()
    if not query_norm:
        return list(bookmarks[:limit])

    scored: List[Tuple[float, int, Bookmark]] = []
    for bookmark in bookmarks:
        score = score_bookmark(bookmark, query_norm)
        if score is not None:
            scored.append((score, bookmark.index, bookmark))
    scored.sort(key=lambda entry: (-entry[0], entry[1]))
    return [entry[2] for entry in scored[:limit]]


# ---------------------------------------------------------------------------
# Browser configuration
# ---------------------------------------------------------------------------


def normalise_browser_key(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered in _BROWSER_ALIASES:
        return _BROWSER_ALIASES[lowered]
    return None


def _looks_like_bundle_id(value: str) -> bool:
    return bool(_BUNDLE_ID_RE.match(value))


@dataclass(frozen=True)
class InstalledApp:
    path: Path
    name: str
    bundle: str = ""


@dataclass(frozen=True)
class BrowserTarget:
    key: str
    label: str
    argv_prefix: Tuple[str, ...]
    installed: bool = True
    source: str = "auto"
    warning: str = ""
    app_path: str = ""

    @property
    def browser_key(self) -> str:
        """Value stored in the action arg so open_url.py can resolve us."""
        if self.key == "custom" and self.app_path:
            return self.app_path
        return self.key


def _read_bundle_id(app_path: Path) -> str:
    info_path = app_path / "Contents" / "Info.plist"
    try:
        with open(info_path, "rb") as handle:
            data = plistlib.load(handle)
    except Exception:
        return ""
    if isinstance(data, Mapping):
        bundle = data.get("CFBundleIdentifier")
        if isinstance(bundle, str):
            return bundle.strip()
    return ""


def _iter_app_bundles(folder: Path, depth: int) -> Iterable[Path]:
    try:
        entries = sorted(folder.iterdir(), key=lambda item: item.name.lower())
    except OSError:
        return
    for entry in entries:
        if entry.name.startswith("."):
            continue
        if entry.name.lower().endswith(".app") and entry.is_dir():
            yield entry
        elif depth > 0 and entry.is_dir():
            yield from _iter_app_bundles(entry, depth - 1)


def _app_search_dirs(
    env: Optional[Mapping[str, str]] = None,
    app_dirs: Optional[Sequence[Path]] = None,
) -> List[Path]:
    if app_dirs is not None:
        return [Path(item).expanduser() for item in app_dirs]
    env_map = os.environ if env is None else env
    override = env_map.get("BOOKMARK_APP_DIRS")
    if override is not None:
        if not override.strip():
            return []
        return [Path(item).expanduser() for item in override.split(os.pathsep) if item.strip()]
    dirs = [
        Path("/Applications"),
        Path.home() / "Applications",
        Path("/System/Applications"),
        Path("/System/Applications/Utilities"),
    ]
    cryptex_apps = Path("/System/Volumes/Preboot/Cryptexes/App/System/Applications")
    if cryptex_apps.is_dir():
        dirs.append(cryptex_apps)
    return dirs


def scan_installed_apps(
    env: Optional[Mapping[str, str]] = None,
    app_dirs: Optional[Sequence[Path]] = None,
) -> List[InstalledApp]:
    """Scan standard Applications folders for installed .app bundles."""
    apps: List[InstalledApp] = []
    seen = set()
    for folder in _app_search_dirs(env=env, app_dirs=app_dirs):
        if not folder.is_dir():
            continue
        for bundle_path in _iter_app_bundles(folder, depth=1):
            try:
                key = str(bundle_path.resolve())
            except OSError:
                key = str(bundle_path)
            if key in seen:
                continue
            seen.add(key)
            app_path = Path(key)
            apps.append(
                InstalledApp(
                    path=app_path,
                    name=app_path.stem,
                    bundle=_read_bundle_id(app_path),
                )
            )
    apps.sort(key=lambda item: (item.name.lower(), str(item.path)))
    return apps


def _canonical_path(raw: str) -> str:
    try:
        return str(Path(raw).expanduser().resolve())
    except OSError:
        return str(Path(raw).expanduser())


def _find_spec_app(
    spec: BrowserSpec,
    apps: Sequence[InstalledApp],
    env: Mapping[str, str],
    allow_explicit_paths: bool,
) -> Optional[InstalledApp]:
    wanted = spec.app.casefold()
    for app in apps:
        if app.name.casefold() == wanted:
            return app
    if spec.bundle:
        for app in apps:
            if app.bundle and app.bundle == spec.bundle:
                return app
    if allow_explicit_paths:
        for raw_path in spec.paths:
            try:
                path = Path(raw_path).expanduser()
            except RuntimeError:
                continue
            if path.exists():
                resolved = Path(_canonical_path(str(path)))
                return InstalledApp(path=resolved, name=resolved.stem, bundle=spec.bundle)
    return None


def _split_config_list(raw: str, allow_whitespace: bool) -> List[str]:
    text = (raw or "").strip()
    if not text:
        return []
    if any(sep in text for sep in ",;\n；，"):
        parts = re.split(r"[,;\n；，]+", text)
    elif allow_whitespace:
        parts = text.split()
    else:
        parts = [text]
    return [part.strip().strip("\"'") for part in parts if part.strip().strip("\"'")]


def _browser_order_tokens(raw: str) -> List[str]:
    return _split_config_list(raw, allow_whitespace=True)


def _configured_custom_targets(
    env: Mapping[str, str],
    apps: Sequence[InstalledApp],
) -> List[BrowserTarget]:
    targets: List[BrowserTarget] = []
    seen = set()
    raw = env.get("bookmark_browser_custom", "")
    for token in _split_config_list(raw, allow_whitespace=False):
        app_path = ""
        label = ""
        if token.startswith(("/", "~")) or token.lower().endswith(".app"):
            expanded = os.path.expanduser(token)
            path = Path(expanded)
            if not path.exists():
                continue
            app_path = _canonical_path(expanded) if path.suffix.lower() == ".app" else expanded
            label = path.stem if path.suffix.lower() == ".app" else (path.name or token)
            expanded_for_argv = app_path
        else:
            needle = token[:-4] if token.lower().endswith(".app") else token
            match = None
            for app in apps:
                if app.name.casefold() == needle.casefold() or (app.bundle and app.bundle == token):
                    match = app
                    break
            if match is None:
                continue
            app_path = str(match.path)
            label = match.name
            expanded_for_argv = app_path
        key = _canonical_path(app_path)
        if key in seen:
            continue
        seen.add(key)
        targets.append(
            BrowserTarget(
                key="custom",
                label=label,
                argv_prefix=("open", "-a", expanded_for_argv),
                installed=True,
                source="custom",
                app_path=app_path,
            )
        )
    return targets


def configured_browser_targets(
    env: Optional[Mapping[str, str]] = None,
    app_dirs: Optional[Sequence[Path]] = None,
) -> List[BrowserTarget]:
    """Return installed browsers in the configured list/order.

    Order comes from ``bookmark_browsers`` (comma/space separated keys). Only
    browsers that are actually installed are returned. ``custom`` expands to
    existing app paths listed in ``bookmark_browser_custom``.
    """
    env_map = os.environ if env is None else env
    apps = scan_installed_apps(env=env_map, app_dirs=app_dirs)
    allow_explicit = app_dirs is None and "BOOKMARK_APP_DIRS" not in env_map
    tokens = _browser_order_tokens(env_map.get("bookmark_browsers", ""))
    if not tokens:
        tokens = list(DEFAULT_BROWSER_ORDER)

    targets: List[BrowserTarget] = []
    seen_keys = set()
    seen_paths = set()
    seen_labels = set()

    def _append(target: BrowserTarget) -> None:
        path_key = _canonical_path(target.app_path) if target.app_path else ""
        label_key = target.label.strip().casefold()
        if target.key != "custom" and target.key in seen_keys:
            return
        if label_key and label_key in seen_labels:
            return
        if path_key and path_key in seen_paths:
            return
        if target.key != "custom":
            seen_keys.add(target.key)
        if label_key:
            seen_labels.add(label_key)
        if path_key:
            seen_paths.add(path_key)
        targets.append(target)

    for token in tokens:
        key = normalise_browser_key(token)
        if key is None or key == "system":
            continue
        if key == "custom":
            for custom_target in _configured_custom_targets(env_map, apps):
                _append(custom_target)
            continue
        spec = BROWSER_SPECS.get(key)
        if spec is None or not spec.bundle:
            continue
        app = _find_spec_app(spec, apps, env_map, allow_explicit)
        if app is None:
            continue
        _append(
            BrowserTarget(
                key=spec.key,
                label=spec.label,
                argv_prefix=("open", "-b", spec.bundle),
                installed=True,
                source="auto",
                app_path=str(app.path),
            )
        )
    return targets


def _custom_target(value: str, source: str) -> BrowserTarget:
    raw = (value or "").strip()
    if not raw:
        target = BROWSER_SPECS["system"]
        return BrowserTarget(
            key="system",
            label=target.label,
            argv_prefix=("open",),
            installed=True,
            source=source,
            warning="未填写自定义应用，已回退到系统默认浏览器",
        )

    expanded = os.path.expanduser(raw)
    if raw.startswith(("/", "~")) or expanded.lower().endswith(".app"):
        path = Path(expanded)
        label = path.stem if path.suffix.lower() == ".app" else path.name or raw
        return BrowserTarget(
            key="custom",
            label=label,
            argv_prefix=("open", "-a", expanded),
            installed=path.exists() if path.suffix.lower() == ".app" else True,
            source=source,
            app_path=expanded,
        )

    if _looks_like_bundle_id(raw):
        return BrowserTarget(
            key="custom",
            label=raw,
            argv_prefix=("open", "-b", raw),
            # Verifying an arbitrary bundle id reliably would require mdfind or
            # launching; assume present and let open_with_browser fall back.
            installed=True,
            source=source,
        )

    return BrowserTarget(
        key="custom",
        label=raw,
        argv_prefix=("open", "-a", raw),
        installed=False,
        source=source,
    )


def resolve_browser(
    browser_key: Optional[str],
    env: Optional[Mapping[str, str]] = None,
    data_dir: Optional[os.PathLike] = None,
    app_dirs: Optional[Sequence[Path]] = None,
) -> BrowserTarget:
    """Resolve the browser chosen from the bookmark result (Enter or a modifier).

    There is deliberately no default browser fallback: the caller must pass
    the browser selected by the user via the item arg or its mods arg.
    """
    raw = (browser_key or "").strip()
    if not raw:
        raise BookmarkOpenError("未选择浏览器")

    env_map = os.environ if env is None else env
    normalised = normalise_browser_key(raw)
    if normalised == "system":
        return BrowserTarget(
            key="system",
            label=BROWSER_SPECS["system"].label,
            argv_prefix=("open",),
            installed=True,
            source="arg",
        )
    if normalised == "custom":
        apps = scan_installed_apps(env=env_map, app_dirs=app_dirs)
        custom_targets = _configured_custom_targets(env_map, apps)
        if custom_targets:
            first = custom_targets[0]
            return BrowserTarget(
                key=first.key,
                label=first.label,
                argv_prefix=first.argv_prefix,
                installed=first.installed,
                source="arg",
                app_path=first.app_path,
            )
        return _custom_target("", "arg")
    if normalised is not None:
        spec = BROWSER_SPECS[normalised]
        apps = scan_installed_apps(env=env_map, app_dirs=app_dirs)
        allow_explicit = app_dirs is None and "BOOKMARK_APP_DIRS" not in env_map
        app = _find_spec_app(spec, apps, env_map, allow_explicit)
        return BrowserTarget(
            key=spec.key,
            label=spec.label,
            argv_prefix=("open", "-b", spec.bundle),
            installed=app is not None,
            source="arg",
            app_path=str(app.path) if app else "",
        )

    # A raw .app path, app name or bundle id selected from the custom list.
    return _custom_target(raw, "arg")


def browser_status_text(target: BrowserTarget) -> str:
    if target.warning:
        return target.warning
    if target.key == "custom":
        if target.installed:
            return "自定义应用 · 已安装"
        return "未检测到自定义应用"
    if target.key == "system":
        return "跟随 macOS 默认浏览器"
    if target.installed:
        return "已安装"
    return "未检测到安装"


# ---------------------------------------------------------------------------
# Opening URLs
# ---------------------------------------------------------------------------


def encode_open_arg(url: str, browser: Optional[str] = None) -> str:
    payload: Dict[str, str] = {"url": url.strip()}
    if browser:
        payload["browser"] = browser
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def parse_open_arg(raw: str) -> Tuple[str, Optional[str], Optional[str]]:
    """Parse an Alfred item arg.

    Supports the JSON produced by ``encode_open_arg`` and falls back to a plain
    URL (which has no selected browser and is rejected by the opener).
    """
    text = (raw or "").strip()
    if not text:
        return "", None, None
    if text.startswith("{"):
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("url"):
            action = data.get("action")
            browser = data.get("browser")
            return (
                str(data.get("url", "")).strip(),
                str(browser).strip() if isinstance(browser, str) and browser.strip() else None,
                str(action).strip() if isinstance(action, str) and action.strip() else None,
            )
    return text, None, None


def make_open_argv(target: BrowserTarget, url: str) -> List[str]:
    return list(target.argv_prefix) + [url]


def run_command(argv: Sequence[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        list(argv),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@dataclass(frozen=True)
class OpenResult:
    ok: bool
    argv: List[str]
    attempted_argv: List[str]
    target: BrowserTarget
    used_fallback: bool = False
    error: str = ""
    dry_run: bool = False


def open_with_browser(
    url: str,
    env: Optional[Mapping[str, str]] = None,
    data_dir: Optional[os.PathLike] = None,
    browser_key: Optional[str] = None,
    runner: Callable[[Sequence[str]], Any] = run_command,
    dry_run: bool = False,
) -> OpenResult:
    url = (url or "").strip()
    if not is_openable_url(url):
        raise BookmarkOpenError(f"不是可打开的 http/https 网址：{url!r}")
    if not (browser_key or "").strip():
        raise BookmarkOpenError(
            "未选择浏览器：请在书签结果上按对应按键（↩/⌥/⌃/⌘/⇧/fn）选择浏览器"
        )

    target = resolve_browser(browser_key, env=env, data_dir=data_dir)
    primary_argv = make_open_argv(target, url)

    if dry_run:
        return OpenResult(
            ok=True,
            argv=primary_argv,
            attempted_argv=primary_argv,
            target=target,
            dry_run=True,
        )

    def _invoke(argv: Sequence[str]) -> Tuple[int, str]:
        try:
            proc = runner(argv)
        except OSError as exc:
            return 1, str(exc)
        returncode = getattr(proc, "returncode", 1)
        stderr = getattr(proc, "stderr", "") or getattr(proc, "stdout", "") or ""
        return int(returncode), str(stderr).strip()

    code, error = _invoke(primary_argv)
    if code == 0:
        return OpenResult(
            ok=True,
            argv=primary_argv,
            attempted_argv=primary_argv,
            target=target,
        )

    # A configured browser may be missing. Fall back to the system default
    # browser rather than silently doing nothing.
    if target.key != "system":
        fallback_argv = ["open", url]
        fallback_code, fallback_error = _invoke(fallback_argv)
        if fallback_code == 0:
            return OpenResult(
                ok=True,
                argv=fallback_argv,
                attempted_argv=primary_argv,
                target=target,
                used_fallback=True,
                error=error or fallback_error,
            )
        return OpenResult(
            ok=False,
            argv=fallback_argv,
            attempted_argv=primary_argv,
            target=target,
            used_fallback=True,
            error=fallback_error or error or "打开失败",
        )

    return OpenResult(
        ok=False,
        argv=primary_argv,
        attempted_argv=primary_argv,
        target=target,
        error=error or "打开失败",
    )


def notify(title: str, message: str, runner: Callable[[Sequence[str]], Any] = run_command) -> bool:
    """Best-effort macOS notification using osascript (no shell interpolation)."""
    script = [
        "osascript",
        "-e",
        "on run argv",
        "-e",
        "display notification (item 2 of argv) with title (item 1 of argv)",
        "-e",
        "end run",
        title,
        message,
    ]
    try:
        proc = runner(script)
        return int(getattr(proc, "returncode", 1)) == 0
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Misc helpers
# ---------------------------------------------------------------------------


def stable_uid(bookmark: Bookmark) -> str:
    raw = f"{bookmark.folder_label}\0{bookmark.url}\0{bookmark.title}".encode("utf-8")
    return hashlib.md5(raw).hexdigest()


def env_flag(env: Mapping[str, str], name: str) -> bool:
    value = env.get(name, "")
    return str(value).strip().lower() in ("1", "true", "yes", "on", "y")


def configure_stdout() -> None:
    """Force UTF-8 stdout so Alfred receives Chinese text reliably."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

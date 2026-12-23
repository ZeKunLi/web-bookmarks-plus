#!/usr/bin/python3
"""Tests for the Web Bookmarks Plus Alfred workflow.

Run with:
    /usr/bin/python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = ROOT / "workflow"
SCRIPTS_DIR = WORKFLOW_DIR / "scripts"
PYTHON = "/usr/bin/python3"
if not Path(PYTHON).exists():
    PYTHON = sys.executable

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import bookmarks_core as core  # noqa: E402


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def make_plist_fixture(path: Path) -> None:
    root = {
        "WebBookmarkType": "WebBookmarkTypeList",
        "Title": "",
        "Children": [
            {
                "WebBookmarkType": "WebBookmarkTypeProxy",
                "Title": "历史记录",
                "WebBookmarkIdentifier": "History",
            },
            {
                "WebBookmarkType": "WebBookmarkTypeList",
                "Title": "BookmarksBar",
                "Children": [
                    {
                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                        "URIDictionary": {"title": "React 文档"},
                        "URLString": "https://reactjs.org/",
                    },
                    {
                        "WebBookmarkType": "WebBookmarkTypeList",
                        "Title": "Dev",
                        "Children": [
                            {
                                "WebBookmarkType": "WebBookmarkTypeList",
                                "Title": "Frontend",
                                "Children": [
                                    {
                                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                                        "URIDictionary": {"title": "React Navigation"},
                                        "URLString": "https://reactnavigation.org/zh-Hans/",
                                    },
                                    {
                                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                                        "URIDictionary": {"title": "Skip JS"},
                                        "URLString": "javascript:alert(1)",
                                    },
                                    {
                                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                                        "URIDictionary": {"title": "Example Query"},
                                        "URLString": "https://example.com/search?q=hello&x=1",
                                    },
                                    {
                                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                                        "URLDictionary": {"title": "ignored"},
                                        "URLString": "https://notitle.example.com/",
                                    },
                                ],
                            }
                        ],
                    },
                    {
                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                        "URIDictionary": {"title": "Flutter 中文"},
                        "URLString": "https://flutter.cn/",
                    },
                ],
            },
            {
                "WebBookmarkType": "WebBookmarkTypeList",
                "Title": "Learning",
                "Children": [
                    {
                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                        "URIDictionary": {"title": "通义"},
                        "URLString": "https://tongyi.aliyun.com/",
                    }
                ],
            },
            {
                "WebBookmarkType": "WebBookmarkTypeList",
                "Title": "com.apple.ReadingList",
                "Children": [
                    {
                        "WebBookmarkType": "WebBookmarkTypeLeaf",
                        "URIDictionary": {"title": "稍后读"},
                        "URLString": "https://example.org/read-later",
                    }
                ],
            },
        ],
    }
    with open(path, "wb") as handle:
        plistlib.dump(root, handle)


HTML_FIXTURE = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
  <DT><H3>Dev</H3>
  <DL><p>
    <DT><H3>Frontend</H3>
    <DL><p>
      <DT><A HREF="https://reactnavigation.org/zh-Hans/">React Navigation</A>
      <DT><A HREF="https://example.com/?a=1&amp;b=2">Example &amp; Test</A>
      <DT><A HREF="javascript:void(0)">Skip JS</A>
    </DL><p>
    <DT><A HREF="https://flutter.cn/">Flutter 中文</A>
  </DL><p>
  <DT><H3>Learning</H3>
  <DL><p>
    <DT><A HREF="https://tongyi.aliyun.com/">通义</A>
  </DL><p>
</DL><p>
"""


def chrome_url(name: str, url: str):
    return {"type": "url", "name": name, "url": url}


def chrome_folder(name: str, children):
    return {"type": "folder", "name": name, "children": children}


def write_chrome_profile(chrome_dir: Path, profile: str, roots: dict) -> Path:
    profile_dir = chrome_dir / profile
    profile_dir.mkdir(parents=True, exist_ok=True)
    path = profile_dir / "Bookmarks"
    path.write_text(json.dumps({"roots": roots}, ensure_ascii=False), encoding="utf-8")
    return path


def make_chrome_fixture(chrome_dir: Path) -> None:
    write_chrome_profile(
        chrome_dir,
        "Default",
        {
            "bookmark_bar": chrome_folder(
                "书签栏",
                [
                    chrome_folder(
                        "全栈",
                        [
                            chrome_url("Chrome React", "https://reactjs.org/"),
                            chrome_url("Chrome 唯一", "https://chrome-only.example.com/"),
                            chrome_url("Skip JS", "javascript:alert(1)"),
                        ],
                    ),
                    chrome_url("太原理工大学", "https://tyut.sccchina.net/"),
                ],
            ),
            "other": chrome_folder(
                "其他书签",
                [chrome_url("BOSS 直聘", "https://www.zhipin.com/web/geek/job-recommend")],
            ),
            "synced": chrome_folder("移动设备书签", []),
        },
    )
    write_chrome_profile(
        chrome_dir,
        "Profile 1",
        {
            "bookmark_bar": chrome_folder(
                "书签栏",
                [
                    chrome_url("Profile One", "https://profile1.example.com/"),
                    chrome_url("Chrome React 重复", "https://reactjs.org/"),
                ],
            )
        },
    )


def make_fake_app(apps_dir: Path, name: str, bundle: str = "") -> Path:
    app_path = apps_dir / f"{name}.app"
    contents = app_path / "Contents"
    contents.mkdir(parents=True, exist_ok=True)
    if bundle:
        with open(contents / "Info.plist", "wb") as handle:
            plistlib.dump({"CFBundleIdentifier": bundle}, handle)
    return app_path


def write_fake_open(bin_dir: Path, fail_bundle: str = "com.missing.browser") -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake = bin_dir / "open"
    fake.write_text(
        "#!/bin/sh\n"
        "{\n"
        "  echo '---CALL---'\n"
        "  for arg in \"$@\"; do printf '%s\\n' \"$arg\"; done\n"
        "} >> \"$FAKE_OPEN_LOG\"\n"
        f"if [ \"$1\" = \"-b\" ] && [ \"$2\" = \"{fail_bundle}\" ]; then\n"
        "  echo 'Unable to find application' >&2\n"
        "  exit 1\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8",
    )
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return fake


def read_fake_log(log_path: Path):
    calls = []
    if not log_path.exists():
        return calls
    current = None
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line == "---CALL---":
            if current is not None:
                calls.append(current)
            current = []
        elif current is not None:
            current.append(line)
    if current is not None:
        calls.append(current)
    return calls


# ---------------------------------------------------------------------------
# Bookmark parsing (Safari plist + HTML)
# ---------------------------------------------------------------------------


class BookmarkParsingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.plist_path = self.tmpdir / "Bookmarks.plist"
        make_plist_fixture(self.plist_path)
        self.html_path = self.tmpdir / "bookmarks.html"
        self.html_path.write_text(HTML_FIXTURE, encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_plist_parsing_skips_reading_list_and_non_http(self) -> None:
        bookmarks = core.load_from_plist(self.plist_path)
        self.assertEqual(
            [b.title for b in bookmarks],
            ["React 文档", "React Navigation", "Example Query", "notitle.example.com", "Flutter 中文", "通义"],
        )
        self.assertEqual(bookmarks[0].folder, ())
        self.assertEqual(bookmarks[0].folder_label, "书签栏")
        self.assertEqual(bookmarks[0].origin, "safari")
        self.assertEqual(bookmarks[0].source_label, "Safari")
        self.assertEqual(bookmarks[1].folder, ("Dev", "Frontend"))
        self.assertEqual(bookmarks[1].folder_label, "Dev / Frontend")
        self.assertEqual(bookmarks[5].folder, ("Learning",))
        self.assertEqual(bookmarks[1].url, "https://reactnavigation.org/zh-Hans/")

    def test_plist_include_reading_list(self) -> None:
        bookmarks = core.load_from_plist(self.plist_path, include_reading_list=True)
        self.assertEqual(len(bookmarks), 7)
        self.assertEqual(bookmarks[-1].title, "稍后读")
        self.assertEqual(bookmarks[-1].folder_label, "阅读列表")

    def test_html_parsing(self) -> None:
        bookmarks = core.load_from_html(self.html_path)
        self.assertEqual([b.title for b in bookmarks], ["React Navigation", "Example & Test", "Flutter 中文", "通义"])
        self.assertEqual(bookmarks[0].folder, ("Dev", "Frontend"))
        self.assertEqual(bookmarks[1].url, "https://example.com/?a=1&b=2")
        self.assertEqual(bookmarks[2].folder, ("Dev",))
        self.assertEqual(bookmarks[3].folder, ("Learning",))
        self.assertEqual(bookmarks[0].source_label, "Safari HTML")

    def test_load_bookmarks_prefers_plist(self) -> None:
        bookmarks, source = core.load_bookmarks(
            plist_path=self.plist_path,
            env={"SAFARI_BOOKMARKS_HTML": str(self.html_path)},
        )
        self.assertTrue(source.endswith("Bookmarks.plist"))
        self.assertEqual(len(bookmarks), 6)

    def test_load_bookmarks_falls_back_to_html(self) -> None:
        missing = self.tmpdir / "does-not-exist.plist"
        bookmarks, source = core.load_bookmarks(
            env={
                "SAFARI_BOOKMARKS_PLIST": str(missing),
                "SAFARI_BOOKMARKS_HTML": str(self.html_path),
            }
        )
        self.assertEqual(source, str(self.html_path))
        self.assertEqual(len(bookmarks), 4)
        self.assertEqual(bookmarks[0].title, "React Navigation")

    def test_load_bookmarks_falls_back_via_workflow_config_html(self) -> None:
        missing = self.tmpdir / "does-not-exist.plist"
        bookmarks, source = core.load_bookmarks(
            env={
                "SAFARI_BOOKMARKS_PLIST": str(missing),
                "bookmark_html_file": str(self.html_path),
            }
        )
        self.assertEqual(source, str(self.html_path))
        self.assertEqual(len(bookmarks), 4)

    def test_load_bookmarks_raises_when_nothing_readable(self) -> None:
        missing = self.tmpdir / "does-not-exist.plist"
        with self.assertRaises(core.BookmarkSourceError):
            core.load_bookmarks(
                env={
                    "SAFARI_BOOKMARKS_PLIST": str(missing),
                    "bookmark_html_file": "",
                    "SAFARI_BOOKMARKS_HTML": "",
                    "HOME": str(self.tmpdir / "emptyhome"),
                }
            )

    def test_repo_organized_html_has_190_links(self) -> None:
        organized = ROOT / "safari-bookmarks-organized.html"
        if not organized.exists():
            self.skipTest("organized HTML not present")
        bookmarks = core.load_from_html(organized)
        self.assertEqual(len(bookmarks), 190)
        self.assertTrue(any(b.title == "React Navigation" and b.folder == ("Dev", "Frontend") for b in bookmarks))
        self.assertTrue(any(b.folder == ("Life", "Recipes") for b in bookmarks))
        self.assertTrue(all(b.url.startswith(("http://", "https://")) for b in bookmarks))

    def test_live_safari_plist_if_available(self) -> None:
        live = Path.home() / "Library/Safari/Bookmarks.plist"
        if not live.is_file():
            self.skipTest("Safari Bookmarks.plist not present on this machine")
        try:
            bookmarks, source = core.load_bookmarks(env={})
        except core.BookmarkSourceError as exc:
            self.skipTest(f"Safari bookmarks unreadable: {exc}")
        self.assertTrue(source.endswith("Bookmarks.plist"))
        self.assertGreaterEqual(len(bookmarks), 200)
        self.assertTrue(all(b.title and b.url for b in bookmarks))
        self.assertTrue(all(b.url.startswith(("http://", "https://")) for b in bookmarks))
        self.assertFalse(any("BookmarksBar" in b.folder for b in bookmarks))
        matches = core.search_bookmarks(bookmarks, "react")
        self.assertTrue(any("react" in b.title.lower() or "react" in b.url.lower() for b in matches))


# ---------------------------------------------------------------------------
# Chrome bookmarks + combined dedupe
# ---------------------------------------------------------------------------


class ChromeBookmarkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.plist_path = self.tmpdir / "Bookmarks.plist"
        make_plist_fixture(self.plist_path)
        self.html_path = self.tmpdir / "bookmarks.html"
        self.html_path.write_text(HTML_FIXTURE, encoding="utf-8")
        self.chrome_dir = self.tmpdir / "Chrome"
        make_chrome_fixture(self.chrome_dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_chrome_profiles_parse_and_fields(self) -> None:
        files = core.chrome_bookmark_files(self.chrome_dir)
        self.assertEqual([p.parent.name for p in files], ["Default", "Profile 1"])
        bookmarks, sources, warnings = core.load_from_chrome_dir(self.chrome_dir)
        self.assertEqual(warnings, [])
        self.assertEqual(len(sources), 2)
        self.assertEqual(len(bookmarks), 6)
        self.assertEqual(
            [b.title for b in bookmarks],
            ["Chrome React", "Chrome 唯一", "太原理工大学", "BOSS 直聘", "Profile One", "Chrome React 重复"],
        )
        first = bookmarks[0]
        self.assertEqual(first.origin, "chrome")
        self.assertEqual(first.source_label, "Chrome（Default）")
        self.assertEqual(first.folder, ("书签栏", "全栈"))
        self.assertEqual(first.folder_label, "书签栏 / 全栈")
        self.assertTrue(all(b.url.startswith("http") for b in bookmarks))
        self.assertEqual(bookmarks[-1].source_label, "Chrome（Profile 1）")

    def test_chrome_root_labels_fallback_when_names_missing(self) -> None:
        chrome_dir = self.tmpdir / "ChromeNoNames"
        write_chrome_profile(
            chrome_dir,
            "Default",
            {
                "bookmark_bar": {"type": "folder", "children": [chrome_url("A", "https://a.example.com/")]},
                "other": {"type": "folder", "children": [chrome_url("B", "https://b.example.com/")]},
                "synced": {"type": "folder", "children": [chrome_url("C", "https://c.example.com/")]},
            },
        )
        bookmarks, _, _ = core.load_from_chrome_dir(chrome_dir)
        self.assertEqual([b.folder for b in bookmarks], [("书签栏",), ("其他书签",), ("移动设备书签",)])

    def test_chrome_invalid_profile_is_isolated(self) -> None:
        (self.chrome_dir / "Profile 1" / "Bookmarks").write_text("{bad json", encoding="utf-8")
        bookmarks, sources, warnings = core.load_from_chrome_dir(self.chrome_dir)
        self.assertEqual(len(bookmarks), 4)
        self.assertEqual(len(sources), 1)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Profile 1", warnings[0])

    def test_chrome_missing_directory_is_silent(self) -> None:
        bookmarks, sources, warnings = core.load_from_chrome_dir(self.tmpdir / "nope")
        self.assertEqual((bookmarks, sources, warnings), ([], [], []))

    def test_combined_dedupes_urls_and_merges_sources(self) -> None:
        result = core.load_combined_bookmarks(
            env={
                "SAFARI_BOOKMARKS_PLIST": str(self.plist_path),
                "CHROME_BOOKMARKS_DIR": str(self.chrome_dir),
            }
        )
        self.assertEqual(result.safari_raw_count, 6)
        self.assertEqual(result.chrome_raw_count, 6)
        self.assertEqual(len(result.chrome_sources), 2)
        self.assertEqual(len(result.bookmarks), 10)  # 6 Safari + 5 unique Chrome - 1 overlap
        merged = [b for b in result.bookmarks if b.url == "https://reactjs.org/"]
        self.assertEqual(len(merged), 1)
        entry = merged[0]
        self.assertEqual(entry.title, "React 文档")
        self.assertEqual(entry.origin, "safari")
        self.assertEqual(
            entry.sources,
            ("Safari", "Chrome（Default）", "Chrome（Profile 1）"),
        )
        self.assertEqual(entry.folder_labels, ("书签栏", "书签栏 / 全栈"))
        self.assertIn("2 处", entry.folder_display_label)
        chrome_only = [b for b in result.bookmarks if b.title == "Chrome 唯一"][0]
        self.assertEqual(chrome_only.source_names, ("Chrome（Default）",))

    def test_dedupe_normalises_trailing_slash_and_host_case(self) -> None:
        items = [
            core.Bookmark(title="A", url="HTTPS://Example.COM/", source_label="Safari"),
            core.Bookmark(title="B", url="https://example.com", source_label="Chrome（Default）"),
        ]
        merged = core.dedupe_bookmarks(items)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].sources, ("Safari", "Chrome（Default）"))

    def test_combined_chrome_failure_does_not_affect_safari(self) -> None:
        (self.chrome_dir / "Default" / "Bookmarks").write_text("{bad", encoding="utf-8")
        (self.chrome_dir / "Profile 1" / "Bookmarks").write_text("{bad", encoding="utf-8")
        result = core.load_combined_bookmarks(
            env={
                "SAFARI_BOOKMARKS_PLIST": str(self.plist_path),
                "CHROME_BOOKMARKS_DIR": str(self.chrome_dir),
            }
        )
        self.assertEqual(result.safari_raw_count, 6)
        self.assertEqual(result.chrome_raw_count, 0)
        self.assertEqual(len(result.bookmarks), 6)
        self.assertEqual(len(result.warnings), 2)
        self.assertTrue(all(b.origin == "safari" for b in result.bookmarks))

    def test_combined_partial_chrome_failure_keeps_safari_and_good_profile(self) -> None:
        (self.chrome_dir / "Profile 1" / "Bookmarks").write_text("{bad", encoding="utf-8")
        result = core.load_combined_bookmarks(
            env={
                "SAFARI_BOOKMARKS_PLIST": str(self.plist_path),
                "CHROME_BOOKMARKS_DIR": str(self.chrome_dir),
            }
        )
        self.assertEqual(result.safari_raw_count, 6)
        self.assertEqual(result.chrome_raw_count, 4)
        self.assertEqual(len(result.warnings), 1)
        self.assertTrue(any(b.title == "Chrome 唯一" for b in result.bookmarks))

    def test_combined_safari_failure_keeps_chrome(self) -> None:
        result = core.load_combined_bookmarks(
            env={
                "SAFARI_BOOKMARKS_PLIST": str(self.tmpdir / "missing.plist"),
                "SAFARI_BOOKMARKS_HTML": str(self.tmpdir / "missing.html"),
                "BOOKMARK_HTML_FILE": "",
                "HOME": str(self.tmpdir / "emptyhome"),
                "CHROME_BOOKMARKS_DIR": str(self.chrome_dir),
            }
        )
        self.assertEqual(result.safari_raw_count, 0)
        self.assertEqual(result.chrome_raw_count, 6)
        self.assertEqual(len(result.bookmarks), 5)
        self.assertTrue(result.warnings)
        self.assertTrue(all(b.origin == "chrome" for b in result.bookmarks))

    def test_combined_all_sources_fail_raises(self) -> None:
        with self.assertRaises(core.BookmarkSourceError):
            core.load_combined_bookmarks(
                env={
                    "SAFARI_BOOKMARKS_PLIST": str(self.tmpdir / "missing.plist"),
                    "SAFARI_BOOKMARKS_HTML": str(self.tmpdir / "missing.html"),
                    "HOME": str(self.tmpdir / "emptyhome"),
                    "CHROME_BOOKMARKS_DIR": str(self.tmpdir / "missing-chrome"),
                }
            )

    def test_live_chrome_if_available(self) -> None:
        live_dir = Path.home() / "Library/Application Support/Google/Chrome"
        if not core.chrome_bookmark_files(live_dir):
            self.skipTest("Chrome Bookmarks not present on this machine")
        bookmarks, sources, _warnings = core.load_from_chrome_dir(live_dir)
        self.assertGreaterEqual(len(sources), 1)
        self.assertGreaterEqual(len(bookmarks), 1)
        self.assertTrue(all(b.origin == "chrome" for b in bookmarks))


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


class SearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.plist_path = self.tmpdir / "Bookmarks.plist"
        make_plist_fixture(self.plist_path)
        self.bookmarks = core.load_from_plist(self.plist_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_empty_query_returns_all_in_order(self) -> None:
        results = core.search_bookmarks(self.bookmarks, "   ")
        self.assertEqual([b.title for b in results], [b.title for b in self.bookmarks])

    def test_title_match_ranking(self) -> None:
        results = core.search_bookmarks(self.bookmarks, "react")
        self.assertEqual([b.title for b in results[:2]], ["React 文档", "React Navigation"])
        self.assertEqual(len(results), 2)

    def test_multi_token_matches_title_and_folder(self) -> None:
        results = core.search_bookmarks(self.bookmarks, "react frontend")
        self.assertEqual([b.title for b in results], ["React Navigation"])

    def test_folder_and_url_host_search(self) -> None:
        self.assertEqual([b.title for b in core.search_bookmarks(self.bookmarks, "learning")], ["通义"])
        self.assertEqual([b.title for b in core.search_bookmarks(self.bookmarks, "tongyi")], ["通义"])
        self.assertEqual([b.title for b in core.search_bookmarks(self.bookmarks, "flutter.cn")], ["Flutter 中文"])

    def test_case_and_fullwidth_insensitive(self) -> None:
        self.assertEqual(
            [b.title for b in core.search_bookmarks(self.bookmarks, "ＲＥＡＣＴ 文档")],
            ["React 文档"],
        )

    def test_no_match_and_limit(self) -> None:
        self.assertEqual(core.search_bookmarks(self.bookmarks, "no-such-bookmark-xyz"), [])
        self.assertEqual(len(core.search_bookmarks(self.bookmarks, "", limit=2)), 2)


# ---------------------------------------------------------------------------
# Browser detection, ordering and custom apps
# ---------------------------------------------------------------------------


class BrowserDetectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.apps_dir = self.tmpdir / "Applications"
        self.apps_dir.mkdir()
        make_fake_app(self.apps_dir, "Google Chrome", "com.google.Chrome")
        make_fake_app(self.apps_dir, "Safari", "com.apple.Safari")
        make_fake_app(self.apps_dir, "Firefox", "org.mozilla.firefox")
        self.custom_dir = self.tmpdir / "Custom Apps"
        self.custom_dir.mkdir()
        self.arc_app = make_fake_app(self.custom_dir, "Arc", "company.thebrowser.Browser")
        self.missing_app = self.custom_dir / "Missing.app"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_scan_installed_apps(self) -> None:
        apps = core.scan_installed_apps(env={}, app_dirs=[self.apps_dir])
        self.assertEqual([a.name for a in apps], ["Firefox", "Google Chrome", "Safari"])
        self.assertEqual(
            {a.name: a.bundle for a in apps},
            {"Firefox": "org.mozilla.firefox", "Google Chrome": "com.google.Chrome", "Safari": "com.apple.Safari"},
        )

    def test_default_order_only_installed_browsers(self) -> None:
        targets = core.configured_browser_targets(env={}, app_dirs=[self.apps_dir])
        self.assertEqual([t.key for t in targets], ["chrome", "safari", "firefox"])
        self.assertEqual([t.label for t in targets], ["Google Chrome", "Safari", "Firefox"])
        self.assertEqual(targets[0].argv_prefix, ("open", "-b", "com.google.Chrome"))
        self.assertTrue(all(t.installed for t in targets))
        self.assertNotIn("arc", [t.key for t in targets])
        self.assertNotIn("edge", [t.key for t in targets])

    def test_configured_subset_and_order(self) -> None:
        env = {"bookmark_browsers": "safari, chrome"}
        targets = core.configured_browser_targets(env=env, app_dirs=[self.apps_dir])
        self.assertEqual([t.key for t in targets], ["safari", "chrome"])

        env = {"bookmark_browsers": "chrome, arc, edge"}
        targets = core.configured_browser_targets(env=env, app_dirs=[self.apps_dir])
        self.assertEqual([t.key for t in targets], ["chrome"])

        env = {"bookmark_browsers": "Google Chrome Firefox"}
        targets = core.configured_browser_targets(env=env, app_dirs=[self.apps_dir])
        self.assertEqual([t.label for t in targets], ["Google Chrome", "Firefox"])

    def test_configured_custom_app_path_and_position(self) -> None:
        env = {
            "bookmark_browsers": "safari, custom, chrome",
            "bookmark_browser_custom": f"{self.arc_app}, {self.missing_app}",
        }
        targets = core.configured_browser_targets(env=env, app_dirs=[self.apps_dir])
        self.assertEqual([t.label for t in targets], ["Safari", "Arc", "Google Chrome"])
        custom = targets[1]
        self.assertEqual(custom.key, "custom")
        self.assertEqual(custom.argv_prefix, ("open", "-a", str(self.arc_app.resolve())))
        self.assertEqual(custom.browser_key, str(self.arc_app.resolve()))

    def test_custom_apps_only_shown_when_installed_and_listed(self) -> None:
        env = {"bookmark_browsers": "custom", "bookmark_browser_custom": str(self.missing_app)}
        self.assertEqual(core.configured_browser_targets(env=env, app_dirs=[self.apps_dir]), [])
        env = {
            "bookmark_browsers": "chrome",
            "bookmark_browser_custom": str(self.arc_app),
        }
        self.assertEqual([t.key for t in core.configured_browser_targets(env=env, app_dirs=[self.apps_dir])], ["chrome"])

    def test_custom_app_name_matching_scanned_app(self) -> None:
        env = {"bookmark_browsers": "custom", "bookmark_browser_custom": "Firefox"}
        targets = core.configured_browser_targets(env=env, app_dirs=[self.apps_dir])
        self.assertEqual([t.label for t in targets], ["Firefox"])
        self.assertEqual(targets[0].key, "custom")

    def test_no_installed_browsers(self) -> None:
        self.assertEqual(core.configured_browser_targets(env={}, app_dirs=[]), [])

    def test_bookmark_app_dirs_env_override(self) -> None:
        env = {"BOOKMARK_APP_DIRS": str(self.apps_dir)}
        targets = core.configured_browser_targets(env=env)
        self.assertEqual([t.key for t in targets], ["chrome", "safari", "firefox"])
        empty = core.configured_browser_targets(env={"BOOKMARK_APP_DIRS": ""})
        self.assertEqual(empty, [])

    def test_resolve_browser_requires_explicit_key(self) -> None:
        with self.assertRaises(core.BookmarkOpenError):
            core.resolve_browser(None, env={})
        with self.assertRaises(core.BookmarkOpenError):
            core.resolve_browser("  ", env={})

    def test_resolve_browser_builtin_system_and_custom_path(self) -> None:
        safari = core.resolve_browser("safari", env={}, app_dirs=[self.apps_dir])
        self.assertEqual(safari.argv_prefix, ("open", "-b", "com.apple.Safari"))
        self.assertTrue(safari.installed)

        system = core.resolve_browser("system", env={})
        self.assertEqual(system.argv_prefix, ("open",))

        custom = core.resolve_browser(str(self.arc_app), env={})
        self.assertEqual(custom.key, "custom")
        self.assertEqual(custom.label, "Arc")
        self.assertEqual(custom.argv_prefix, ("open", "-a", str(self.arc_app)))

    def test_live_installed_browsers_if_available(self) -> None:
        targets = core.configured_browser_targets(env={})
        if not targets:
            self.skipTest("no browsers detected on this machine")
        self.assertTrue(all(t.installed for t in targets))
        self.assertTrue(all(t.app_path and Path(t.app_path).exists() for t in targets))


# ---------------------------------------------------------------------------
# Opening URLs
# ---------------------------------------------------------------------------


class OpenUrlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.data_dir = self.tmpdir / "data"
        self.apps_dir = self.tmpdir / "Applications"
        self.apps_dir.mkdir()
        make_fake_app(self.apps_dir, "Safari", "com.apple.Safari")
        make_fake_app(self.apps_dir, "Google Chrome", "com.google.Chrome")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_encode_parse_roundtrip_and_plain_url(self) -> None:
        raw = core.encode_open_arg("https://example.com/a?b=1&c=2", "safari")
        url, browser, action = core.parse_open_arg(raw)
        self.assertEqual(url, "https://example.com/a?b=1&c=2")
        self.assertEqual(browser, "safari")
        self.assertIsNone(action)
        self.assertEqual(core.parse_open_arg("https://example.org/path")[0], "https://example.org/path")
        self.assertEqual(core.parse_open_arg("")[0], "")

    def test_dry_run_argv_for_selected_browsers(self) -> None:
        cases = {
            "chrome": ["open", "-b", "com.google.Chrome", "https://example.com/"],
            "safari": ["open", "-b", "com.apple.Safari", "https://example.com/"],
            "arc": ["open", "-b", "company.thebrowser.Browser", "https://example.com/"],
            "system": ["open", "https://example.com/"],
        }
        for browser, expected in cases.items():
            with self.subTest(browser=browser):
                result = core.open_with_browser(
                    "https://example.com/",
                    env={"BOOKMARK_APP_DIRS": str(self.apps_dir)},
                    data_dir=self.data_dir,
                    browser_key=browser,
                    dry_run=True,
                    runner=lambda argv: self.fail("runner must not be called in dry-run"),
                )
                self.assertEqual(result.argv, expected)
                self.assertTrue(result.dry_run)

    def test_dry_run_custom_app_path(self) -> None:
        arc = make_fake_app(self.tmpdir / "Custom", "Arc", "company.thebrowser.Browser")
        result = core.open_with_browser(
            "https://example.com/",
            env={},
            data_dir=self.data_dir,
            browser_key=str(arc),
            dry_run=True,
        )
        self.assertEqual(result.argv, ["open", "-a", str(arc), "https://example.com/"])
        self.assertEqual(result.target.label, "Arc")

    def test_missing_browser_raises(self) -> None:
        with self.assertRaises(core.BookmarkOpenError) as ctx:
            core.open_with_browser("https://example.com/", env={}, data_dir=self.data_dir, dry_run=True)
        self.assertIn("未选择浏览器", str(ctx.exception))

    def test_open_success_uses_selected_browser(self) -> None:
        calls = []

        def runner(argv):
            calls.append(list(argv))
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        result = core.open_with_browser(
            "https://reactjs.org/",
            env={},
            data_dir=self.data_dir,
            browser_key="safari",
            runner=runner,
        )
        self.assertTrue(result.ok)
        self.assertFalse(result.used_fallback)
        self.assertEqual(calls, [["open", "-b", "com.apple.Safari", "https://reactjs.org/"]])

    def test_open_falls_back_to_system_default_when_selected_browser_fails(self) -> None:
        calls = []

        def runner(argv):
            calls.append(list(argv))
            if len(calls) == 1:
                return SimpleNamespace(returncode=1, stdout="", stderr="Unable to find application")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        result = core.open_with_browser(
            "https://example.com/",
            env={},
            data_dir=self.data_dir,
            browser_key="arc",
            runner=runner,
        )
        self.assertTrue(result.ok)
        self.assertTrue(result.used_fallback)
        self.assertIn("Unable to find application", result.error)
        self.assertEqual(
            calls,
            [
                ["open", "-b", "company.thebrowser.Browser", "https://example.com/"],
                ["open", "https://example.com/"],
            ],
        )

    def test_open_failure_when_fallback_also_fails(self) -> None:
        calls = []

        def runner(argv):
            calls.append(list(argv))
            return SimpleNamespace(returncode=1, stdout="", stderr="boom")

        result = core.open_with_browser(
            "https://example.com/",
            env={},
            data_dir=self.data_dir,
            browser_key="chrome",
            runner=runner,
        )
        self.assertFalse(result.ok)
        self.assertTrue(result.used_fallback)
        self.assertEqual(len(calls), 2)

    def test_system_browser_failure_does_not_retry(self) -> None:
        calls = []

        def runner(argv):
            calls.append(list(argv))
            return SimpleNamespace(returncode=1, stdout="", stderr="boom")

        result = core.open_with_browser(
            "https://example.com/",
            env={},
            data_dir=self.data_dir,
            browser_key="system",
            runner=runner,
        )
        self.assertFalse(result.ok)
        self.assertEqual(len(calls), 1)

    def test_invalid_url_raises(self) -> None:
        for bad in ("javascript:alert(1)", "file:///etc/passwd", "", "not a url", "https://"):
            with self.subTest(bad=bad):
                with self.assertRaises(core.BookmarkOpenError):
                    core.open_with_browser(bad, env={}, data_dir=self.data_dir, browser_key="chrome", dry_run=True)


# ---------------------------------------------------------------------------
# Script Filter / action integration (real subprocesses)
# ---------------------------------------------------------------------------


class ScriptFilterIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.plist_path = self.tmpdir / "Bookmarks.plist"
        make_plist_fixture(self.plist_path)
        self.html_path = self.tmpdir / "bookmarks.html"
        self.html_path.write_text(HTML_FIXTURE, encoding="utf-8")
        self.chrome_dir = self.tmpdir / "Chrome"
        make_chrome_fixture(self.chrome_dir)
        self.apps_dir = self.tmpdir / "Applications"
        self.apps_dir.mkdir()
        make_fake_app(self.apps_dir, "Google Chrome", "com.google.Chrome")
        make_fake_app(self.apps_dir, "Safari", "com.apple.Safari")
        self.data_dir = self.tmpdir / "workflow-data"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def base_env(self):
        env = os.environ.copy()
        for key in (
            "bookmark_browser",
            "bookmark_browser_custom",
            "bookmark_browsers",
            "bookmark_include_reading_list",
            "bookmark_html_file",
            "SAFARI_BOOKMARKS_HTML",
            "CHROME_BOOKMARKS_DIR",
            "BOOKMARK_APP_DIRS",
        ):
            env.pop(key, None)
        env.update(
            {
                "SAFARI_BOOKMARKS_PLIST": str(self.plist_path),
                "CHROME_BOOKMARKS_DIR": str(self.chrome_dir),
                "BOOKMARK_APP_DIRS": str(self.apps_dir),
                "alfred_workflow_data": str(self.data_dir),
                "BM_NO_NOTIFY": "1",
            }
        )
        return env

    def run_script(self, script: str, *args, env=None, cwd=None, expect_code=0):
        proc = subprocess.run(
            [PYTHON, str(SCRIPTS_DIR / script)] + list(args),
            cwd=str(cwd or WORKFLOW_DIR),
            env=env or self.base_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if expect_code is not None:
            self.assertEqual(proc.returncode, expect_code, proc.stderr)
        return proc

    def run_sf(self, script: str, *args, env=None, cwd=None):
        proc = self.run_script(script, *args, env=env, cwd=cwd)
        return json.loads(proc.stdout)

    def test_stage1_combines_sources_and_merges_duplicates(self) -> None:
        payload = self.run_sf("alfred_search.py", "react")
        self.assertTrue(payload.get("strictmods"))
        items = payload["items"]
        titles = [item["title"] for item in items]
        self.assertIn("React 文档", titles)
        self.assertIn("React Navigation", titles)
        merged = [item for item in items if item["title"] == "React 文档"][0]
        self.assertIn("Safari、Chrome（Default）、Chrome（Profile 1）", merged["subtitle"])
        self.assertIn("2 处", merged["subtitle"])
        # The result subtitle directly shows which key opens which browser.
        self.assertEqual(
            merged["subtitle"],
            "↩ 打开 Google Chrome · ⌥ 打开 Safari\n"
            "Safari、Chrome（Default）、Chrome（Profile 1）  ·  书签栏 等 2 处  ·  reactjs.org",
        )
        displayed = merged["title"] + "\n" + merged["subtitle"]
        self.assertNotIn("{", displayed)
        self.assertNotIn('"', displayed)
        self.assertNotIn("browser", displayed.lower())
        self.assertNotIn("url", displayed.lower())

        # Default Enter arg carries the URL and the first installed browser.
        arg = json.loads(merged["arg"])
        self.assertEqual(arg, {"url": "https://reactjs.org/", "browser": "chrome"})
        # Only installed browsers are mapped; Chrome + Safari exist in the fixture.
        self.assertEqual(list(merged["mods"].keys()), ["alt"])
        alt = merged["mods"]["alt"]
        self.assertTrue(alt["valid"])
        self.assertEqual(json.loads(alt["arg"]), {"url": "https://reactjs.org/", "browser": "safari"})
        self.assertEqual(alt["subtitle"], "⌥ + Enter：用 Safari 打开")
        self.assertNotIn("{", alt["subtitle"])
        self.assertNotIn("url", alt["subtitle"].lower())

        self.assertEqual(merged["text"]["copy"], "https://reactjs.org/")
        self.assertTrue(Path(merged["icon"]["path"]).is_file())

        chrome_only = self.run_sf("alfred_search.py", "chrome 唯一")["items"]
        self.assertEqual(len(chrome_only), 1)
        self.assertEqual(chrome_only[0]["title"], "Chrome 唯一")
        self.assertIn("Chrome（Default）", chrome_only[0]["subtitle"])
        self.assertIn("书签栏 / 全栈", chrome_only[0]["subtitle"])

    def test_stage1_empty_query_counts_and_no_match(self) -> None:
        all_payload = self.run_sf("alfred_search.py")
        self.assertEqual(len(all_payload["items"]), 10)
        none_payload = self.run_sf("alfred_search.py", "zzz-no-match", env={**self.base_env(), "bookmark_include_reading_list": "0"})
        self.assertEqual(len(none_payload["items"]), 1)
        self.assertFalse(none_payload["items"][0]["valid"])
        self.assertIn("没有匹配的书签", none_payload["items"][0]["title"])
        self.assertIn("Safari 6 条", none_payload["items"][0]["subtitle"])
        self.assertIn("Chrome 6 条", none_payload["items"][0]["subtitle"])

    def test_stage1_include_reading_list(self) -> None:
        env = self.base_env()
        env["bookmark_include_reading_list"] = "1"
        payload = self.run_sf("alfred_search.py", "稍后读", env=env)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["title"], "稍后读")
        self.assertIn("阅读列表", payload["items"][0]["subtitle"])
        self.assertIn("Safari", payload["items"][0]["subtitle"])

    def test_stage1_html_fallback_without_chrome(self) -> None:
        env = self.base_env()
        env["SAFARI_BOOKMARKS_PLIST"] = str(self.tmpdir / "missing.plist")
        env["SAFARI_BOOKMARKS_HTML"] = str(self.html_path)
        env["CHROME_BOOKMARKS_DIR"] = str(self.tmpdir / "missing-chrome")
        payload = self.run_sf("alfred_search.py", "react", env=env)
        self.assertEqual(payload["items"][0]["title"], "React Navigation")
        self.assertIn("Safari HTML", payload["items"][0]["subtitle"])
        self.assertIn("Dev / Frontend", payload["items"][0]["subtitle"])

    def test_stage1_missing_all_sources_returns_invalid_item(self) -> None:
        env = self.base_env()
        env["SAFARI_BOOKMARKS_PLIST"] = str(self.tmpdir / "missing.plist")
        env["SAFARI_BOOKMARKS_HTML"] = str(self.tmpdir / "missing.html")
        env["CHROME_BOOKMARKS_DIR"] = str(self.tmpdir / "missing-chrome")
        env["HOME"] = str(self.tmpdir / "emptyhome")
        payload = self.run_sf("alfred_search.py", env=env)
        self.assertEqual(len(payload["items"]), 1)
        self.assertFalse(payload["items"][0]["valid"])
        self.assertIn("无法读取书签", payload["items"][0]["title"])

    def test_stage1_chrome_failure_is_isolated_from_safari(self) -> None:
        (self.chrome_dir / "Default" / "Bookmarks").write_text("{bad", encoding="utf-8")
        (self.chrome_dir / "Profile 1" / "Bookmarks").write_text("{bad", encoding="utf-8")
        payload = self.run_sf("alfred_search.py", "react")
        valid = [item for item in payload["items"] if item.get("valid")]
        self.assertEqual([item["title"] for item in valid], ["React 文档", "React Navigation"])
        meta_line = valid[0]["subtitle"].splitlines()[1]
        self.assertIn("Safari", meta_line)
        self.assertNotIn("Chrome", meta_line)
        warning = payload["items"][-1]
        self.assertFalse(warning["valid"])
        self.assertIn("部分书签来源读取失败", warning["title"])

    def test_single_level_enter_and_modifier_args_open_dry_run_and_for_real(self) -> None:
        env = self.base_env()
        item = self.run_sf("alfred_search.py", "react", env=env)["items"][0]
        self.assertEqual(item["title"], "React 文档")
        default_arg = item["arg"]
        alt_arg = item["mods"]["alt"]["arg"]
        self.assertEqual(
            json.loads(default_arg),
            {"url": "https://reactjs.org/", "browser": "chrome"},
        )
        self.assertEqual(
            json.loads(alt_arg),
            {"url": "https://reactjs.org/", "browser": "safari"},
        )
        self.assertEqual(item["subtitle"].splitlines()[0], "↩ 打开 Google Chrome · ⌥ 打开 Safari")
        self.assertEqual(item["mods"]["alt"]["subtitle"], "⌥ + Enter：用 Safari 打开")

        # Enter -> Chrome, ⌥+Enter -> Safari.
        dry_default = json.loads(
            self.run_script("open_url.py", "--dry-run", default_arg, env=env).stdout
        )
        self.assertEqual(dry_default["argv"], ["open", "-b", "com.google.Chrome", "https://reactjs.org/"])
        self.assertEqual(dry_default["browser"], "Google Chrome")
        self.assertEqual(dry_default["url"], "https://reactjs.org/")
        dry_alt = json.loads(
            self.run_script("open_url.py", "--dry-run", alt_arg, env=env).stdout
        )
        self.assertEqual(dry_alt["argv"], ["open", "-b", "com.apple.Safari", "https://reactjs.org/"])
        self.assertEqual(dry_alt["browser"], "Safari")

        # Reversed config: Enter -> Safari, ⌥+Enter -> Chrome ("Safari 用 chrome、
        # Chrome 用 safari" mapping depends only on configured order).
        env_rev = self.base_env()
        env_rev["bookmark_browsers"] = "safari, chrome"
        rev_item = self.run_sf("alfred_search.py", "react", env=env_rev)["items"][0]
        self.assertEqual(
            rev_item["subtitle"].splitlines()[0],
            "↩ 打开 Safari · ⌥ 打开 Google Chrome",
        )
        self.assertEqual(json.loads(rev_item["arg"])["browser"], "safari")
        self.assertEqual(json.loads(rev_item["mods"]["alt"]["arg"])["browser"], "chrome")
        rev_default = json.loads(
            self.run_script("open_url.py", "--dry-run", rev_item["arg"], env=env_rev).stdout
        )
        rev_alt = json.loads(
            self.run_script("open_url.py", "--dry-run", rev_item["mods"]["alt"]["arg"], env=env_rev).stdout
        )
        self.assertEqual(rev_default["argv"], ["open", "-b", "com.apple.Safari", "https://reactjs.org/"])
        self.assertEqual(rev_alt["argv"], ["open", "-b", "com.google.Chrome", "https://reactjs.org/"])

        # Real invocation through a fake `open` records the exact argv for
        # both the default Enter arg and the ⌥ mod arg.
        bin_dir = self.tmpdir / "fakebin"
        write_fake_open(bin_dir)
        log_path = self.tmpdir / "open.log"
        env_run = {
            **env,
            "PATH": str(bin_dir) + os.pathsep + env.get("PATH", ""),
            "FAKE_OPEN_LOG": str(log_path),
        }
        for arg in (default_arg, alt_arg):
            proc = self.run_script("open_url.py", arg, env=env_run)
            self.assertEqual(proc.stdout, "")
        self.assertEqual(
            read_fake_log(log_path),
            [
                ["-b", "com.google.Chrome", "https://reactjs.org/"],
                ["-b", "com.apple.Safari", "https://reactjs.org/"],
            ],
        )
        self.assertFalse((self.data_dir / "pending_bookmark.json").exists())

    def test_modifier_mapping_respects_config_order_subset_and_custom_app(self) -> None:
        custom_dir = self.tmpdir / "Custom"
        arc_app = make_fake_app(custom_dir, "Arc", "company.thebrowser.Browser")
        env = self.base_env()
        env["bookmark_browsers"] = "safari, custom, chrome"
        env["bookmark_browser_custom"] = f"{arc_app}, {custom_dir / 'Missing.app'}"
        payload = self.run_sf("alfred_search.py", "react", env=env)
        item = payload["items"][0]
        self.assertEqual(
            item["subtitle"].splitlines()[0],
            "↩ 打开 Safari · ⌥ 打开 Arc · ⌃ 打开 Google Chrome",
        )
        self.assertEqual(list(item["mods"].keys()), ["alt", "ctrl"])
        self.assertEqual(json.loads(item["arg"])["browser"], "safari")
        arc_arg = item["mods"]["alt"]["arg"]
        self.assertEqual(json.loads(arc_arg)["browser"], str(arc_app.resolve()))
        self.assertEqual(json.loads(item["mods"]["ctrl"]["arg"])["browser"], "chrome")
        dry = json.loads(self.run_script("open_url.py", "--dry-run", arc_arg, env=env).stdout)
        self.assertEqual(dry["argv"], ["open", "-a", str(arc_app.resolve()), "https://reactjs.org/"])
        self.assertEqual(dry["browser"], "Arc")

        env_subset = self.base_env()
        env_subset["bookmark_browsers"] = "safari"
        subset_item = self.run_sf("alfred_search.py", "react", env=env_subset)["items"][0]
        self.assertEqual(json.loads(subset_item["arg"])["browser"], "safari")
        self.assertNotIn("mods", subset_item)
        self.assertEqual(subset_item["subtitle"].splitlines()[0], "↩ 打开 Safari")
        self.assertNotIn("Google Chrome", subset_item["subtitle"])

    def test_six_browser_slots_and_overflow_hint(self) -> None:
        apps_dir = self.tmpdir / "ManyApps"
        apps_dir.mkdir()
        for name, bundle in (
            ("Google Chrome", "com.google.Chrome"),
            ("Safari", "com.apple.Safari"),
            ("Arc", "company.thebrowser.Browser"),
            ("Microsoft Edge", "com.microsoft.edgemac"),
            ("Firefox", "org.mozilla.firefox"),
            ("Brave Browser", "com.brave.Browser"),
            ("Chromium", "org.chromium.Chromium"),
        ):
            make_fake_app(apps_dir, name, bundle)
        env = self.base_env()
        env["BOOKMARK_APP_DIRS"] = str(apps_dir)
        payload = self.run_sf("alfred_search.py", "react", env=env)
        item = payload["items"][0]
        self.assertEqual(
            item["subtitle"].splitlines()[0],
            "↩ 打开 Google Chrome · ⌥ 打开 Safari · ⌃ 打开 Arc · ⌘ 打开 Microsoft Edge"
            " · ⇧ 打开 Firefox · fn 打开 Brave Browser · 另有 1 个未映射",
        )
        self.assertEqual(list(item["mods"].keys()), ["alt", "ctrl", "cmd", "shift", "fn"])
        expected = {
            "default": ("chrome", ["open", "-b", "com.google.Chrome", "https://reactjs.org/"], "Google Chrome"),
            "alt": ("safari", ["open", "-b", "com.apple.Safari", "https://reactjs.org/"], "Safari"),
            "ctrl": ("arc", ["open", "-b", "company.thebrowser.Browser", "https://reactjs.org/"], "Arc"),
            "cmd": ("edge", ["open", "-b", "com.microsoft.edgemac", "https://reactjs.org/"], "Microsoft Edge"),
            "shift": ("firefox", ["open", "-b", "org.mozilla.firefox", "https://reactjs.org/"], "Firefox"),
            "fn": ("brave", ["open", "-b", "com.brave.Browser", "https://reactjs.org/"], "Brave Browser"),
        }
        for key, (browser, argv, label) in expected.items():
            arg = item["arg"] if key == "default" else item["mods"][key]["arg"]
            self.assertEqual(json.loads(arg)["browser"], browser)
            dry = json.loads(self.run_script("open_url.py", "--dry-run", arg, env=env).stdout)
            self.assertEqual(dry["argv"], argv)
            self.assertEqual(dry["browser"], label)
        self.assertNotIn("Chromium", item["subtitle"].splitlines()[0])
        self.assertEqual(item["mods"]["fn"]["subtitle"], "fn + Enter：用 Brave Browser 打开")
        self.assertNotIn("url", item["mods"]["fn"]["subtitle"].lower())
        self.assertNotIn("{", item["mods"]["fn"]["subtitle"])

        warning = payload["items"][-1]
        self.assertFalse(warning["valid"])
        self.assertEqual(warning["title"], "另有 1 个已安装浏览器未映射")
        self.assertIn("Chromium", warning["subtitle"])
        self.assertIn("前 6 位", warning["subtitle"])

    def test_no_installed_browsers_returns_invalid_item(self) -> None:
        env = self.base_env()
        env["BOOKMARK_APP_DIRS"] = ""
        payload = self.run_sf("alfred_search.py", "react", env=env)
        self.assertEqual(len(payload["items"]), 1)
        self.assertFalse(payload["items"][0]["valid"])
        self.assertIn("未检测到已安装的浏览器", payload["items"][0]["title"])
        self.assertNotIn("{", payload["items"][0]["subtitle"])

    def test_open_url_requires_browser_and_uses_fake_open(self) -> None:
        env = self.base_env()
        url = "https://example.com/a?b=1"
        # Plain URL / missing browser must be rejected; no default browser.
        missing = self.run_script(
            "open_url.py",
            "--dry-run",
            core.encode_open_arg(url),
            env=env,
            expect_code=1,
        )
        self.assertIn("未选择浏览器", missing.stderr)

        bin_dir = self.tmpdir / "fakebin"
        write_fake_open(bin_dir, fail_bundle="com.missing.browser")
        log_path = self.tmpdir / "open.log"
        env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        env["FAKE_OPEN_LOG"] = str(log_path)

        proc = self.run_script(
            "open_url.py",
            core.encode_open_arg(url, "safari"),
            env=env,
        )
        self.assertEqual(read_fake_log(log_path), [["-b", "com.apple.Safari", url]])

        # Missing custom bundle falls back to system default once.
        log_path.unlink()
        fallback = self.run_script(
            "open_url.py",
            core.encode_open_arg(url, "com.missing.browser"),
            env=env,
        )
        self.assertEqual(
            read_fake_log(log_path),
            [
                ["-b", "com.missing.browser", url],
                [url],
            ],
        )

    def test_open_url_invalid_arg_returns_error(self) -> None:
        proc = self.run_script(
            "open_url.py",
            json.dumps({"url": "javascript:alert(1)", "browser": "safari"}),
            expect_code=1,
        )
        self.assertIn("http/https", proc.stderr)


# ---------------------------------------------------------------------------
# Workflow definition (info.plist) and packaging
# ---------------------------------------------------------------------------


class WorkflowDefinitionTests(unittest.TestCase):
    def setUp(self) -> None:
        with open(WORKFLOW_DIR / "info.plist", "rb") as handle:
            self.info = plistlib.load(handle)
        self.objects = {obj["uid"]: obj for obj in self.info["objects"]}
        self.by_script = {}
        for obj in self.info["objects"]:
            script = str(obj.get("config", {}).get("script", ""))
            for name in (
                "alfred_search.py",
                "open_url.py",
            ):
                if name in script:
                    self.by_script[name] = obj

    def test_hotkey_trigger_defined_and_connected_to_bookmark_search(self) -> None:
        hotkeys = [obj for obj in self.objects.values() if obj["type"] == "alfred.workflow.trigger.hotkey"]
        self.assertEqual(len(hotkeys), 1)
        config = hotkeys[0]["config"]
        self.assertEqual(config["hotkey"], 11)  # B
        self.assertEqual(config["hotmod"], 1572864)  # Option + Command
        self.assertEqual(config["hotstring"], "B")
        bookmark_sf_uid = self.by_script["alfred_search.py"]["uid"]
        edges = self.info["connections"][hotkeys[0]["uid"]]
        self.assertTrue(any(edge["destinationuid"] == bookmark_sf_uid and edge["modifiers"] == 0 for edge in edges))

    def test_bookmark_keyword_defaults_to_bm_and_is_editable(self) -> None:
        sf = self.by_script["alfred_search.py"]
        self.assertEqual(sf["type"], "alfred.workflow.input.scriptfilter")
        self.assertEqual(sf["config"]["keyword"], "bm")
        self.assertTrue(sf["config"]["withspace"])
        self.assertIn("alfred_search.py", sf["config"]["script"])

    def test_single_stage_flow_connects_bookmark_search_directly_to_open_action(self) -> None:
        bookmark_sf_uid = self.by_script["alfred_search.py"]["uid"]
        open_action_uid = self.by_script["open_url.py"]["uid"]

        # No second browser-chooser Script Filter or intermediate action remains.
        script_filters = [
            obj for obj in self.info["objects"] if obj["type"] == "alfred.workflow.input.scriptfilter"
        ]
        self.assertEqual([obj["uid"] for obj in script_filters], [bookmark_sf_uid])
        all_scripts = "\n".join(str(obj.get("config", {}).get("script", "")) for obj in self.info["objects"])
        for removed in ("bookmark_select.py", "browser_search.py"):
            self.assertNotIn(removed, all_scripts)

        # bm Script Filter connects straight to open_url.py; Enter / mods arg
        # selects the browser inside the single bookmark result list.
        bookmark_edges = self.info["connections"][bookmark_sf_uid]
        self.assertEqual([edge["destinationuid"] for edge in bookmark_edges], [open_action_uid])
        self.assertTrue(all(edge["modifiers"] == 0 for edge in bookmark_edges))
        self.assertNotIn(open_action_uid, self.info["connections"])

        open_action = self.by_script["open_url.py"]
        self.assertEqual(open_action["type"], "alfred.workflow.action.script")
        self.assertIn("open_url.py", open_action["config"]["script"])
        self.assertIn('"$1"', open_action["config"]["script"])
        self.assertEqual(set(self.by_script), {"alfred_search.py", "open_url.py"})

    def test_workflow_identity_name_and_bundle_id(self) -> None:
        self.assertEqual(self.info["name"], "Web Bookmarks Plus")
        # Bundle ID stays unchanged so an installed workflow can be upgraded in place.
        self.assertEqual(self.info["bundleid"], "com.lizekun.safari-bookmarks")
        self.assertIn("Web Bookmarks Plus", self.info["description"])
        self.assertTrue(self.info["readme"].startswith("# Web Bookmarks Plus"))
        self.assertIn("Workflows → Web Bookmarks Plus → Configure Workflow", self.info["readme"])

    def test_workflow_configuration_variables(self) -> None:
        variables = {item["variable"]: item for item in self.info["userconfigurationconfig"]}
        self.assertIn("bookmark_browsers", variables)
        self.assertIn("bookmark_browser_custom", variables)
        self.assertIn("bookmark_include_reading_list", variables)
        self.assertIn("bookmark_html_file", variables)
        self.assertNotIn("bookmark_browser", variables)
        default_order = variables["bookmark_browsers"]["config"]["default"]
        for key in ("chrome", "safari", "arc", "edge", "firefox", "brave", "custom"):
            self.assertIn(key, default_order)
        browsers_description = variables["bookmark_browsers"]["description"]
        for token in ("Enter", "⌥", "⌃", "⌘", "⇧", "fn", "最多 6 个"):
            self.assertIn(token, browsers_description)
        self.assertIn("custom", variables["bookmark_browser_custom"]["description"])
        self.assertEqual(self.info["version"], "1.2.0")
        for token in ("自定义浏览器应用路径", "⌥⌘B", "Enter", "⌥", "⌃", "⌘", "⇧", "fn", "strictmods"):
            self.assertIn(token, self.info["readme"])
        self.assertIn("不再进入第二级页面", self.info["readme"])
        self.assertNotIn("两阶段", self.info["readme"])
        self.assertIn("Enter", self.info["description"])


class PackagingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_validate_workflow(self) -> None:
        proc = subprocess.run(
            [PYTHON, str(ROOT / "scripts/build_workflow.py"), "--validate-only"],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("校验通过", proc.stdout)

    def test_build_package_and_run_extracted_single_stage_flow(self) -> None:
        output = self.tmpdir / "Web-Bookmarks-Plus.alfredworkflow"
        proc = subprocess.run(
            [PYTHON, str(ROOT / "scripts/build_workflow.py"), "--output", str(output)],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(output.is_file())
        self.assertGreater(output.stat().st_size, 5000)

        with zipfile.ZipFile(output) as archive:
            names = set(archive.namelist())
            self.assertIn("info.plist", names)
            self.assertIn("icon.png", names)
            for rel in (
                "scripts/bookmarks_core.py",
                "scripts/alfred_search.py",
                "scripts/open_url.py",
            ):
                self.assertIn(rel, names)
            for removed in (
                "scripts/bookmark_select.py",
                "scripts/browser_search.py",
                "scripts/browser_select.py",
            ):
                self.assertNotIn(removed, names)
            self.assertFalse(any("__pycache__" in n or ".DS_Store" in n for n in names))
            info = plistlib.loads(archive.read("info.plist"))
            self.assertEqual(info["bundleid"], "com.lizekun.safari-bookmarks")
            self.assertEqual(info["name"], "Web Bookmarks Plus")
            self.assertEqual(info["version"], "1.2.0")
            types = [obj["type"] for obj in info["objects"]]
            self.assertEqual(types.count("alfred.workflow.trigger.hotkey"), 1)
            self.assertEqual(types.count("alfred.workflow.input.scriptfilter"), 1)
            self.assertEqual(types.count("alfred.workflow.action.script"), 1)

            extract_dir = self.tmpdir / "extracted"
            archive.extractall(extract_dir)

        fixture = self.tmpdir / "Bookmarks.plist"
        make_plist_fixture(fixture)
        chrome_dir = self.tmpdir / "Chrome"
        make_chrome_fixture(chrome_dir)
        apps_dir = self.tmpdir / "Applications"
        apps_dir.mkdir()
        make_fake_app(apps_dir, "Google Chrome", "com.google.Chrome")
        make_fake_app(apps_dir, "Safari", "com.apple.Safari")
        env = os.environ.copy()
        for key in ("bookmark_browser", "bookmark_browsers", "bookmark_browser_custom", "BOOKMARK_APP_DIRS"):
            env.pop(key, None)
        env.update(
            {
                "SAFARI_BOOKMARKS_PLIST": str(fixture),
                "CHROME_BOOKMARKS_DIR": str(chrome_dir),
                "BOOKMARK_APP_DIRS": str(apps_dir),
                "BM_NO_NOTIFY": "1",
            }
        )

        def run(args):
            return subprocess.run(
                [PYTHON] + args,
                cwd=str(extract_dir),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

        search = run(["scripts/alfred_search.py", "chrome 唯一"])
        self.assertEqual(search.returncode, 0, search.stderr)
        payload = json.loads(search.stdout)
        self.assertTrue(payload.get("strictmods"))
        item = payload["items"][0]
        self.assertEqual(item["title"], "Chrome 唯一")
        self.assertEqual(
            item["subtitle"].splitlines()[0],
            "↩ 打开 Google Chrome · ⌥ 打开 Safari",
        )
        self.assertIn("Chrome（Default）", item["subtitle"])
        self.assertTrue(Path(item["icon"]["path"]).is_file())
        self.assertEqual(json.loads(item["arg"]), {"url": "https://chrome-only.example.com/", "browser": "chrome"})
        self.assertEqual(
            json.loads(item["mods"]["alt"]["arg"]),
            {"url": "https://chrome-only.example.com/", "browser": "safari"},
        )

        # The modifier key's arg opens directly in Safari (no second stage).
        dry = run(["scripts/open_url.py", "--dry-run", item["mods"]["alt"]["arg"]])
        self.assertEqual(dry.returncode, 0, dry.stderr)
        result = json.loads(dry.stdout)
        self.assertEqual(result["argv"], ["open", "-b", "com.apple.Safari", "https://chrome-only.example.com/"])
        self.assertEqual(result["browser"], "Safari")

        # Enter's arg opens in Chrome.
        dry_default = run(["scripts/open_url.py", "--dry-run", item["arg"]])
        self.assertEqual(dry_default.returncode, 0, dry_default.stderr)
        result_default = json.loads(dry_default.stdout)
        self.assertEqual(result_default["argv"], ["open", "-b", "com.google.Chrome", "https://chrome-only.example.com/"])
        self.assertEqual(result_default["browser"], "Google Chrome")


if __name__ == "__main__":
    unittest.main()

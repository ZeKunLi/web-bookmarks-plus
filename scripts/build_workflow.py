#!/usr/bin/python3
"""Build the installable Alfred workflow package.

Usage:
    python3 scripts/build_workflow.py
    python3 scripts/build_workflow.py --output dist/Web-Bookmarks-Plus.alfredworkflow
"""

from __future__ import annotations

import argparse
import os
import plistlib
import sys
import zipfile
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = ROOT / "workflow"
DEFAULT_OUTPUT = ROOT / "dist" / "Web-Bookmarks-Plus.alfredworkflow"

EXPECTED_SCRIPTS = (
    "scripts/bookmarks_core.py",
    "scripts/alfred_search.py",
    "scripts/open_url.py",
)


def _iter_payload_files(source: Path) -> List[Path]:
    files: List[Path] = []
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source)
        parts = set(rel.parts)
        if ".DS_Store" in parts or "__pycache__" in parts or any(part.startswith(".") for part in parts):
            continue
        if path.suffix == ".pyc":
            continue
        files.append(path)
    return files


def validate_workflow(source: Path = WORKFLOW_DIR) -> Dict[str, object]:
    info_path = source / "info.plist"
    if not info_path.is_file():
        raise SystemExit(f"缺少 {info_path}")
    with open(info_path, "rb") as handle:
        info = plistlib.load(handle)

    required = ("bundleid", "name", "objects", "connections", "userconfigurationconfig")
    missing = [key for key in required if key not in info]
    if missing:
        raise SystemExit(f"info.plist 缺少字段: {', '.join(missing)}")

    objects = info.get("objects") or []
    uids = set()
    for obj in objects:
        uid = obj.get("uid")
        if not uid:
            raise SystemExit(f"object 缺少 uid: {obj!r}")
        if uid in uids:
            raise SystemExit(f"object uid 重复: {uid}")
        uids.add(uid)

    connections = info.get("connections") or {}
    for source_uid, edges in connections.items():
        if source_uid not in uids:
            raise SystemExit(f"connections 引用了不存在的 source uid: {source_uid}")
        for edge in edges or []:
            dest = edge.get("destinationuid")
            if dest not in uids:
                raise SystemExit(f"connections 引用了不存在的 destination uid: {dest}")

    for rel in EXPECTED_SCRIPTS:
        if not (source / rel).is_file():
            raise SystemExit(f"缺少脚本: {source / rel}")

    # Check the inline scripts reference existing scripts. bookmarks_core.py is
    # a shared library imported by the entry-point scripts, not called directly.
    entry_scripts = [rel for rel in EXPECTED_SCRIPTS if Path(rel).name != "bookmarks_core.py"]
    for rel in entry_scripts:
        name = Path(rel).name
        if not any(name in str(obj.get("config", {}).get("script", "")) for obj in objects):
            raise SystemExit(f"info.plist 中没有对象调用 {name}")

    by_uid = {obj["uid"]: obj for obj in objects}
    by_script: Dict[str, List[str]] = {}
    for obj in objects:
        script = str(obj.get("config", {}).get("script", ""))
        for rel in entry_scripts:
            name = Path(rel).name
            if name in script:
                by_script.setdefault(name, []).append(obj["uid"])

    def _edge(source_uid: str, dest_uid: str) -> bool:
        return any(
            edge.get("destinationuid") == dest_uid and int(edge.get("modifiers", 0)) == 0
            for edge in (connections.get(source_uid) or [])
        )

    hotkeys = [
        obj
        for obj in objects
        if obj.get("type") == "alfred.workflow.trigger.hotkey"
        and str(obj.get("config", {}).get("script", "")) == ""
    ]
    if not hotkeys:
        raise SystemExit("info.plist 缺少 Hotkey 触发器")
    for rel_name, other_name in (("alfred_search.py", "open_url.py"),):
        source_uids = by_script.get(rel_name, [])
        dest_uids = by_script.get(other_name, [])
        if not source_uids or not dest_uids:
            raise SystemExit(f"info.plist 缺少 {rel_name} 或 {other_name} 的调用对象")
        if not any(_edge(source, dest) for source in source_uids for dest in dest_uids):
            raise SystemExit(f"info.plist 中 {rel_name} 未连接到 {other_name}")

    bookmark_sf_uids = by_script.get("alfred_search.py", [])
    if not any(
        any(_edge(hotkey["uid"], dest) for dest in bookmark_sf_uids) for hotkey in hotkeys
    ):
        raise SystemExit("Hotkey 触发器未连接到书签搜索 Script Filter")
    bookmark_sf = by_uid[bookmark_sf_uids[0]]
    if not str(bookmark_sf.get("config", {}).get("keyword", "")).strip():
        raise SystemExit("书签搜索 Script Filter 缺少可自定义的 keyword")

    # Single-level interaction: the bookmark Script Filter is the only Script
    # Filter and connects straight to the browser-opening action. There must be
    # no second (keyword-less) browser chooser left in the workflow.
    script_filters = [
        obj
        for obj in objects
        if obj.get("type") == "alfred.workflow.input.scriptfilter"
    ]
    if len(script_filters) != 1:
        raise SystemExit("info.plist 应只包含一个书签搜索 Script Filter（单级交互）")
    removed_scripts = ("bookmark_select.py", "browser_search.py")
    for obj in objects:
        script = str(obj.get("config", {}).get("script", ""))
        for removed in removed_scripts:
            if removed in script:
                raise SystemExit(f"info.plist 仍引用已移除的脚本 {removed}")

    if not (source / "icon.png").is_file():
        print("warning: 缺少 workflow/icon.png", file=sys.stderr)

    return info


def build_package(output: Path = DEFAULT_OUTPUT, source: Path = WORKFLOW_DIR) -> Path:
    info = validate_workflow(source)
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    files = _iter_payload_files(source)
    if not any(path.relative_to(source) == Path("info.plist") for path in files):
        raise SystemExit("workflow 目录缺少 info.plist")

    tmp_output = output.with_suffix(output.suffix + ".tmp")
    with zipfile.ZipFile(tmp_output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            rel = path.relative_to(source)
            arcname = rel.as_posix()
            # Preserve executable bits so scripts stay runnable when unpacked.
            mode = path.stat().st_mode & 0xFFFF
            if rel.parts and rel.parts[0] == "scripts" and path.suffix == ".py":
                mode |= 0o755
            info_zip = zipfile.ZipInfo(arcname)
            info_zip.compress_type = zipfile.ZIP_DEFLATED
            info_zip.external_attr = (mode << 16) | 0o200000  # regular file marker
            info_zip.create_system = 3
            archive.writestr(info_zip, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

    os.replace(tmp_output, output)
    print(f"已生成 {output} ({output.stat().st_size} bytes)")
    print(f"Workflow: {info.get('name')}  bundleid={info.get('bundleid')}  version={info.get('version')}")
    print("包含文件:")
    for path in files:
        print(f"  - {path.relative_to(source).as_posix()}")
    return output


def main(argv: List[str] = None) -> int:
    parser = argparse.ArgumentParser(description="Build Web Bookmarks Plus .alfredworkflow package")
    parser.add_argument("--output", "-o", default=str(DEFAULT_OUTPUT), help="输出 .alfredworkflow 路径")
    parser.add_argument("--validate-only", action="store_true", help="只校验 workflow 目录，不打包")
    args = parser.parse_args(argv)

    if args.validate_only:
        validate_workflow(WORKFLOW_DIR)
        print("workflow/info.plist 与脚本校验通过")
        return 0
    build_package(Path(args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

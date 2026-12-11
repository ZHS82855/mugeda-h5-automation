#!/usr/bin/env python3
"""Validate a canonical or legacy Mugeda project JSON file offline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path, PureWindowsPath
import sys

try:
    from .project_model import normalize_project, validate_project
except ImportError:
    from project_model import normalize_project, validate_project


class _UsageError(Exception):
    pass


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _read_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _array_length(value) -> int:
    return len(value) if isinstance(value, list) else 0


def _manifest_path(project_path: Path, value) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("assetManifest 必须是非空相对路径")
    manifest = Path(value)
    windows = PureWindowsPath(value)
    if manifest.is_absolute() or windows.is_absolute() or windows.drive or windows.root:
        raise ValueError("assetManifest 必须是相对项目文件的路径")
    normalized = value.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise ValueError("assetManifest 不能包含 .. 路径段")
    try:
        root = project_path.resolve().parent
        candidate = (root / normalized).resolve()
        candidate.relative_to(root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError("assetManifest 离开项目目录或无法解析") from exc
    return candidate


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    arguments = list(sys.argv[1:] if argv is None else argv)
    json_requested = "--json" in arguments
    parser = _ArgumentParser(
        description="校验 Mugeda canonical/legacy 项目描述",
        allow_abbrev=False,
    )
    parser.add_argument("project", type=Path, help="项目 JSON 路径")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON 报告")
    try:
        args = parser.parse_args(arguments)
    except _UsageError as exc:
        if json_requested:
            report = {
                "ok": False,
                "path": None,
                "errors": [f"usage: {exc}"],
                "summary": {"elements": 0, "assets": 0, "interactions": 0, "acceptance": 0},
            }
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            parser.print_usage(sys.stderr)
            print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return 2

    path = args.project
    data = {}
    external_assets = None
    errors: list[str] = []
    try:
        data = _read_json(path)
        if not isinstance(data, dict):
            errors.append("project: 顶层必须是 JSON 对象")
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"项目读取失败: {exc}")
        data = {}

    if isinstance(data, dict) and "assetManifest" in data:
        try:
            manifest_path = _manifest_path(path, data.get("assetManifest"))
            manifest = _read_json(manifest_path)
            if not isinstance(manifest, dict) or not isinstance(manifest.get("assets"), list):
                raise ValueError("资产清单必须是包含 assets 数组的 JSON 对象")
            external_assets = manifest["assets"]
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"assetManifest 读取失败: {exc}")

    if isinstance(data, dict):
        errors.extend(validate_project(data, external_assets))

    try:
        normalized = normalize_project(data) if isinstance(data, dict) and data else {}
    except (TypeError, ValueError) as exc:
        errors.append(f"项目规范化失败: {exc}")
        normalized = {}
    embedded_assets = normalized.get("assets", []) if isinstance(normalized, dict) else []
    summary = {
        "elements": _array_length(normalized.get("elements", [])),
        "assets": _array_length(embedded_assets) + _array_length(external_assets),
        "interactions": _array_length(normalized.get("interactions", [])),
        "acceptance": _array_length(normalized.get("acceptance", [])),
    }
    report = {
        "ok": not errors,
        "path": str(path),
        "errors": errors,
        "summary": summary,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("项目描述有效" if not errors else "\n".join(errors))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

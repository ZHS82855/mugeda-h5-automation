#!/usr/bin/env python3
"""Audit local asset provenance, paths, hashes, and basic image dimensions."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import struct
import sys

SCHEMA_MAJOR = 1
KIND_EXTENSIONS = {
    "image": {".png", ".gif", ".jpg", ".jpeg", ".svg", ".webp", ".bmp"},
    "audio": {".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac"},
    "video": {".mp4", ".webm", ".mov", ".m4v", ".ogv"},
    "font": {".ttf", ".otf", ".woff", ".woff2"},
    "other": set(),
}
ORIGINS = {"user", "web", "generated", "existing-project"}
JPEG_SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
}


def _jpeg_size(handle) -> tuple[int, int] | None:
    """Read JPEG SOF dimensions from a stream positioned after SOI."""
    while True:
        prefix = handle.read(1)
        if not prefix:
            return None
        if prefix != b"\xff":
            return None
        marker_byte = handle.read(1)
        while marker_byte == b"\xff":
            marker_byte = handle.read(1)
        if not marker_byte:
            return None
        marker = marker_byte[0]
        if marker == 0x00 or marker == 0xD9:
            return None
        if marker == 0x01 or 0xD0 <= marker <= 0xD8:
            continue
        length_bytes = handle.read(2)
        if len(length_bytes) != 2:
            return None
        segment_length = struct.unpack(">H", length_bytes)[0]
        if segment_length < 2:
            return None
        payload_length = segment_length - 2
        if marker in JPEG_SOF_MARKERS:
            payload = handle.read(payload_length)
            if len(payload) < 5:
                return None
            height, width = struct.unpack(">HH", payload[1:5])
            return (width, height) if width and height else None
        handle.seek(payload_length, 1)


def read_image_size(path: Path) -> tuple[int, int] | None:
    """Return PNG, GIF, or JPEG dimensions; unsupported/bad input returns None."""
    try:
        with Path(path).open("rb") as handle:
            header = handle.read(24)
            if (len(header) >= 24
                    and header[:8] == b"\x89PNG\r\n\x1a\n"
                    and header[8:12] == b"\x00\x00\x00\r"
                    and header[12:16] == b"IHDR"):
                width, height = struct.unpack(">II", header[16:24])
                return (width, height) if width and height else None
            if len(header) >= 10 and header[:6] in (b"GIF87a", b"GIF89a"):
                width, height = struct.unpack("<HH", header[6:10])
                return (width, height) if width and height else None
            if header[:2] == b"\xff\xd8":
                handle.seek(2)
                return _jpeg_size(handle)
    except (OSError, struct.error, ValueError):
        return None
    return None


def _report(errors, warnings, assets):
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "assets": assets,
    }


def _error_detail(exc: BaseException) -> str:
    if isinstance(exc, json.JSONDecodeError):
        return f"line {exc.lineno}, column {exc.colno}: {exc.msg}"
    if isinstance(exc, OSError):
        return exc.strerror or exc.__class__.__name__
    return str(exc) or exc.__class__.__name__


def _safe_candidate(root: Path, local_path: str):
    """Return (candidate, problem), rejecting roots in either path syntax."""
    posix = PurePosixPath(local_path)
    windows = PureWindowsPath(local_path)
    if posix.is_absolute() or windows.is_absolute() or windows.drive or windows.root:
        return None, "localPath 必须是相对资产清单的路径"
    normalized = local_path.replace("\\", "/")
    if ".." in normalized.split("/"):
        return None, "localPath 离开资产根目录"
    try:
        candidate = (root / normalized).resolve()
        candidate.relative_to(root)
    except (OSError, RuntimeError, ValueError):
        return None, "localPath 离开资产根目录或无法解析"
    return candidate, None


def _hash_file(path: Path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def audit_manifest(path: Path) -> dict:
    """Audit a manifest without raising for ordinary input, file, or JSON errors."""
    errors: list[str] = []
    warnings: list[str] = []
    results: list[dict] = []
    manifest_path = Path(path)
    try:
        with manifest_path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        errors.append(f"manifest: 读取失败 ({_error_detail(exc)})")
        return _report(errors, warnings, results)

    if not isinstance(data, dict):
        errors.append("manifest: 顶层必须是 JSON 对象")
        return _report(errors, warnings, results)

    try:
        major = int(str(data.get("schemaVersion")).split(".", 1)[0])
    except (TypeError, ValueError):
        major = None
    if major != SCHEMA_MAJOR:
        errors.append(f"schemaVersion: 不支持的主版本 {data.get('schemaVersion')!r}")

    asset_list = data.get("assets")
    if not isinstance(asset_list, list):
        errors.append("assets: 必须是数组")
        return _report(errors, warnings, results)

    try:
        root = manifest_path.resolve().parent
    except (OSError, RuntimeError, ValueError) as exc:
        errors.append(f"manifest: 无法解析资产根目录 ({_error_detail(exc)})")
        return _report(errors, warnings, results)

    seen_ids: set[str] = set()
    hashes: dict[str, list[str]] = {}
    for index, asset in enumerate(asset_list):
        label = f"assets[{index}]"
        if not isinstance(asset, dict):
            errors.append(f"{label}: 必须是对象")
            continue

        asset_id = asset.get("id")
        if isinstance(asset_id, str) and asset_id.strip():
            label = asset_id
            if asset_id in seen_ids:
                errors.append(f"{label}: id must be unique（资产 ID 重复）")
            else:
                seen_ids.add(asset_id)
        else:
            errors.append(f"{label}.id: 必须是非空字符串")
            asset_id = None

        kind = asset.get("kind")
        if not isinstance(kind, str) or kind not in KIND_EXTENSIONS:
            errors.append(f"{label}: 不支持的 kind {kind!r}")

        origin = asset.get("origin")
        if not isinstance(origin, str) or origin not in ORIGINS:
            errors.append(f"{label}: 不支持的 origin {origin!r}")

        license_value = asset.get("license")
        if not isinstance(license_value, str):
            errors.append(f"{label}: license 必须是字符串")
        elif license_value.strip().lower() in {"", "unknown", "未知"}:
            warnings.append(f"{label}: license is unknown（许可未知）")

        if origin == "web":
            source_url = asset.get("sourceUrl")
            if not isinstance(source_url, str) or not source_url.strip():
                errors.append(f"{label}: web 资产必须提供 sourceUrl")
        if origin == "generated":
            creator = asset.get("creator")
            tool = asset.get("tool")
            if not ((isinstance(creator, str) and creator.strip())
                    or (isinstance(tool, str) and tool.strip())):
                errors.append(f"{label}: generated 资产必须提供 creator 或 tool")

        result = {
            "id": asset_id,
            "kind": kind if isinstance(kind, str) else None,
            "localPath": None,
            "sha256": None,
            "width": None,
            "height": None,
        }
        results.append(result)
        local_path = asset.get("localPath")
        candidate = None
        if not isinstance(local_path, str) or not local_path.strip() or "\x00" in local_path:
            errors.append(f"{label}: localPath 必须是非空相对路径")
        else:
            result["localPath"] = local_path
            candidate, problem = _safe_candidate(root, local_path)
            if problem:
                errors.append(f"{label}: {problem}")
                candidate = None

        if candidate is not None and isinstance(kind, str) and kind in KIND_EXTENSIONS:
            extension = PurePosixPath(local_path.replace("\\", "/")).suffix.lower()
            allowed = KIND_EXTENSIONS[kind]
            if allowed and extension not in allowed:
                errors.append(
                    f"{label}: 文件扩展名 {extension or '<none>'} 与 kind={kind} 不符"
                )

        actual_hash = None
        if candidate is not None:
            try:
                if not candidate.is_file():
                    errors.append(f"{label}: 本地文件 missing 或不是普通文件")
                else:
                    size, actual_hash = _hash_file(candidate)
                    result["sha256"] = actual_hash
                    if size == 0:
                        errors.append(f"{label}: 本地文件 empty（空文件）")
                    else:
                        hashes.setdefault(actual_hash, []).append(label)
            except OSError as exc:
                errors.append(f"{label}: 文件读取失败 ({_error_detail(exc)})")

        supplied_hash = asset.get("sha256")
        if supplied_hash is not None:
            if not isinstance(supplied_hash, str) or not re.fullmatch(
                    r"[0-9a-fA-F]{64}", supplied_hash):
                errors.append(f"{label}: sha256 必须是 64 位十六进制字符串")
            elif actual_hash is not None and supplied_hash.lower() != actual_hash.lower():
                errors.append(f"{label}: sha256 哈希不符")

        if candidate is not None and actual_hash is not None:
            dimensions = read_image_size(candidate)
            if dimensions is not None:
                result["width"], result["height"] = dimensions
            for field, actual in zip(("width", "height"), dimensions or (None, None)):
                if field not in asset:
                    continue
                declared = asset[field]
                if (isinstance(declared, bool) or not isinstance(declared, int)
                        or declared <= 0):
                    errors.append(f"{label}: {field} 必须是正整数")
                elif actual is not None and declared != actual:
                    errors.append(
                        f"{label}: {field} 声明值 {declared} 与实际值 {actual} 不符"
                    )

    for digest, labels in hashes.items():
        if len(labels) > 1:
            warnings.append(
                f"duplicate content（重复内容） sha256={digest}: {', '.join(labels)}"
            )

    return _report(errors, warnings, results)


class _UsageError(Exception):
    pass


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _print_json(report):
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    arguments = list(sys.argv[1:] if argv is None else argv)
    json_requested = "--json" in arguments
    parser = _ArgumentParser(
        description="离线审计资产来源、路径、SHA-256 与图片尺寸",
        allow_abbrev=False,
    )
    parser.add_argument("manifest", type=Path, help="资产清单 JSON 路径")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON 报告")
    try:
        args = parser.parse_args(arguments)
    except _UsageError as exc:
        if json_requested:
            _print_json(_report([f"usage: {exc}"], [], []))
        else:
            parser.print_usage(sys.stderr)
            print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return 2

    report = audit_manifest(args.manifest)
    if args.json:
        _print_json(report)
    else:
        status = "资产审计通过" if report["ok"] else "资产审计失败"
        print(f"{status}: {len(report['assets'])} 项资产，"
              f"{len(report['errors'])} 个错误，{len(report['warnings'])} 条警告")
        for error in report["errors"]:
            print(f"ERROR: {error}")
        for warning in report["warnings"]:
            print(f"WARNING: {warning}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

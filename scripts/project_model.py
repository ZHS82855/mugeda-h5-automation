#!/usr/bin/env python3
"""Canonical Mugeda project normalization, validation, and legacy adaptation."""

from __future__ import annotations

import copy
import math
from pathlib import PurePosixPath, PureWindowsPath

SCHEMA_MAJOR = 1
ELEMENT_TYPES = {
    "image", "text", "shape", "audio", "video", "symbol", "group", "other",
}
ACTION_TYPES = (
    "setProperty", "move", "gotoAndPlay", "gotoAndPause", "gotoPage",
    "nextPage", "prevPage", "show", "hide", "toggle", "playMedia",
    "pauseMedia", "customScript",
)
ACCEPTANCE_TYPES = {
    "objectExists", "propertyEquals", "layoutEquals",
    "interactionChangesProperty", "persistedAfterReload",
}
_TARGETED_ACTIONS = {
    "setProperty", "move", "show", "hide", "toggle", "playMedia", "pauseMedia",
}


def _legacy_element_type(element: dict) -> str:
    if "text" in element:
        return "text"
    if any(key in element for key in ("shape", "d", "points", "bg")):
        return "shape"
    declared = element.get("type")
    if isinstance(declared, str):
        if declared in ELEMENT_TYPES:
            return declared
        if declared in {"rect", "circle", "ellipse", "line"}:
            return "shape"
    return "other"


def normalize_project(data: dict) -> dict:
    """Return a deep-copied canonical project, converting legacy specs in memory."""
    if not isinstance(data, dict):
        raise TypeError("project must be a dict")
    source = copy.deepcopy(data)
    if "schemaVersion" in source:
        return source

    legacy_stage = source.get("stage")
    if not isinstance(legacy_stage, dict):
        legacy_stage = {}
    canonical = {
        "schemaVersion": "1.0",
        "project": {
            "name": str(source.get("project", "H5 项目")),
            "goal": "",
            "editUrl": None,
        },
        "stage": {
            "width": legacy_stage.get("w"),
            "height": legacy_stage.get("h"),
            "background": legacy_stage.get("bg", "#FFFFFF"),
            "fps": source.get("fps", 12),
        },
        "assets": copy.deepcopy(source.get("assets", [])),
        "elements": [],
        "interactions": copy.deepcopy(source.get("interactions", [])),
    }

    legacy_elements = source.get("elements", [])
    if not isinstance(legacy_elements, list):
        canonical["elements"] = copy.deepcopy(legacy_elements)
        canonical["acceptance"] = copy.deepcopy(source.get("acceptance", []))
        return canonical

    default_acceptance = []
    reserved = {"id", "name", "assetId", "pageId", "x", "y", "w", "h", "z"}
    for index, original in enumerate(legacy_elements, 1):
        if not isinstance(original, dict):
            canonical["elements"].append(copy.deepcopy(original))
            continue
        element = copy.deepcopy(original)
        element_id = f"element-{index}"
        layout = {
            "left": element.get("x", 0),
            "top": element.get("y", 0),
            "width": element.get("w"),
            "height": element.get("h"),
        }
        drawing = {
            key: copy.deepcopy(value)
            for key, value in element.items()
            if key not in reserved
        }
        converted = {
            "id": element_id,
            "name": str(element.get("name", f"元素{index}")),
            "type": _legacy_element_type(element),
            "layout": layout,
            "zIndex": element.get("z", index),
            "drawing": drawing,
        }
        for key in ("assetId", "pageId"):
            if key in element:
                converted[key] = copy.deepcopy(element[key])
        canonical["elements"].append(converted)
        default_acceptance.append({"type": "objectExists", "elementId": element_id})

    canonical["acceptance"] = copy.deepcopy(source.get("acceptance", default_acceptance))
    for key in ("pages", "animations", "assetManifest"):
        if key in source:
            canonical[key] = copy.deepcopy(source[key])
    return canonical


def _is_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _is_identifier(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_dimension(errors: list[str], label: str, value) -> None:
    if not _is_number(value) or value <= 0:
        errors.append(f"{label}: 必须是有限正数（positive finite number）")


def _validate_coordinate(errors: list[str], label: str, value) -> None:
    if not _is_number(value):
        errors.append(f"{label}: 必须是有限数值，且不能是布尔值")


def _collect_asset_ids(errors: list[str], assets, prefix: str, ids: set[str]) -> None:
    if not isinstance(assets, list):
        errors.append(f"{prefix}: 必须是数组")
        return
    for index, asset in enumerate(assets):
        label = f"{prefix}[{index}]"
        if not isinstance(asset, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        asset_id = asset.get("id")
        if not _is_identifier(asset_id):
            errors.append(f"{label}.id: 必须是非空字符串")
        elif asset_id in ids:
            errors.append(f"{label}.id: {asset_id!r} must be unique（资产 ID 重复）")
        else:
            ids.add(asset_id)


def _valid_script_path(value) -> bool:
    if not _is_identifier(value) or "\x00" in value:
        return False
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    if posix.is_absolute() or windows.is_absolute() or windows.drive or windows.root:
        return False
    return ".." not in value.replace("\\", "/").split("/")


def validate_project(data: dict, external_assets: list | None = None) -> list[str]:
    """Return all validation errors in stable schema traversal order."""
    if not isinstance(data, dict):
        return ["project: 必须是对象"]
    project = normalize_project(data)
    errors: list[str] = []

    schema_version = project.get("schemaVersion")
    try:
        major = int(str(schema_version).split(".", 1)[0])
    except (TypeError, ValueError):
        major = None
    if major != SCHEMA_MAJOR:
        errors.append(f"schemaVersion: 不支持的主版本 {schema_version!r}；仅支持 1.x")

    stage = project.get("stage")
    if not isinstance(stage, dict):
        errors.append("stage: 必须是对象，并包含正数 width/height（舞台宽和高）")
    else:
        _validate_dimension(errors, "stage.width", stage.get("width"))
        _validate_dimension(errors, "stage.height", stage.get("height"))

    asset_ids: set[str] = set()
    _collect_asset_ids(errors, project.get("assets", []), "assets", asset_ids)
    if external_assets is not None:
        _collect_asset_ids(errors, external_assets, "externalAssets", asset_ids)

    element_ids: set[str] = set()
    element_names: set[str] = set()
    elements = project.get("elements", [])
    if not isinstance(elements, list):
        errors.append("elements: 必须是数组")
        elements = []
    for index, element in enumerate(elements):
        label = f"elements[{index}]"
        if not isinstance(element, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        element_id = element.get("id")
        if not _is_identifier(element_id):
            errors.append(f"{label}.id: 必须是非空字符串")
        elif element_id in element_ids:
            errors.append(f"{label}.id: {element_id!r} must be unique（元素 ID 重复）")
        else:
            element_ids.add(element_id)
        name = element.get("name")
        if not _is_identifier(name):
            errors.append(f"{label}.name: 必须是非空字符串")
        elif name in element_names:
            errors.append(f"{label}.name: {name!r} must be unique（元素名称重复）")
        else:
            element_names.add(name)
        element_type = element.get("type")
        if not isinstance(element_type, str) or element_type not in ELEMENT_TYPES:
            errors.append(f"{label}.type: 不支持的元素类型 {element_type!r}")

        asset_id = element.get("assetId")
        if asset_id is not None and (
            not _is_identifier(asset_id) or asset_id not in asset_ids
        ):
            errors.append(f"{label}.assetId: {asset_id!r} 未解析到适用资产 ID")

        layout = element.get("layout")
        if not isinstance(layout, dict):
            errors.append(f"{label}.layout: 必须包含 left/top/width/height")
            continue
        for key in ("left", "top"):
            _validate_coordinate(errors, f"{label}.layout.{key}", layout.get(key))
        for key in ("width", "height"):
            _validate_dimension(errors, f"{label}.layout.{key}", layout.get(key))
        for key in ("alpha", "rotate", "scaleX", "scaleY"):
            if key in layout:
                _validate_coordinate(errors, f"{label}.layout.{key}", layout[key])
        if "zIndex" in element and not _is_number(element["zIndex"]):
            errors.append(f"{label}.zIndex: 必须是有限数值，且不能是布尔值")

    interactions = project.get("interactions", [])
    if not isinstance(interactions, list):
        errors.append("interactions: 必须是数组")
        interactions = []
    for index, interaction in enumerate(interactions):
        label = f"interactions[{index}]"
        if not isinstance(interaction, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        target = interaction.get("elementId")
        if not _is_identifier(target) or target not in element_ids:
            errors.append(f"{label}.elementId: 必须引用已存在的元素")
        if "actions" in interaction:
            actions = interaction["actions"]
        elif "action" in interaction:
            actions = [interaction["action"]]
        else:
            actions = []
        if not isinstance(actions, list):
            errors.append(f"{label}.actions: 必须是数组")
            continue
        for action_index, action in enumerate(actions):
            action_label = f"{label}.actions[{action_index}]"
            if not isinstance(action, dict):
                errors.append(f"{action_label}: 必须是对象")
                continue
            action_type = action.get("type")
            if not isinstance(action_type, str) or action_type not in ACTION_TYPES:
                errors.append(
                    f"{action_label}.type: 未知 action {action_type!r}；允许 {', '.join(ACTION_TYPES)}"
                )
            action_target = action.get("elementId")
            if (isinstance(action_type, str) and action_type in _TARGETED_ACTIONS) or action_target is not None:
                if not _is_identifier(action_target) or action_target not in element_ids:
                    errors.append(f"{action_label}.elementId: 必须引用已存在的元素")
            if action_type == "customScript" and not _valid_script_path(action.get("path")):
                errors.append(f"{action_label}.path: customScript 必须提供安全的相对脚本 path")

    acceptance = project.get("acceptance")
    if not isinstance(acceptance, list):
        errors.append("acceptance: 必须是验收检查数组")
        acceptance = []
    for index, check in enumerate(acceptance):
        label = f"acceptance[{index}]"
        if not isinstance(check, dict):
            errors.append(f"{label}: 必须是对象")
            continue
        check_type = check.get("type")
        if not isinstance(check_type, str) or check_type not in ACCEPTANCE_TYPES:
            errors.append(f"{label}.type: 未知 acceptance 类型 {check_type!r}")
        target = check.get("elementId")
        name = check.get("name")
        if target is not None and (not _is_identifier(target) or target not in element_ids):
            errors.append(f"{label}.elementId: 必须引用已存在的元素")
        if name is not None and (not _is_identifier(name) or name not in element_names):
            errors.append(f"{label}.name: 必须引用已存在的元素名称")
        if check_type == "objectExists" and target is None and name is None:
            errors.append(f"{label}: objectExists 需要 elementId 或 name")

    return errors


def to_generator_spec(data: dict) -> dict:
    """Convert either project representation to the existing make_h5.build shape."""
    project = normalize_project(data)
    metadata = project.get("project", {})
    project_name = metadata.get("name", "H5 项目") if isinstance(metadata, dict) else str(metadata)
    stage = project.get("stage", {})
    if not isinstance(stage, dict):
        stage = {}
    stage_width = stage.get("width")
    stage_height = stage.get("height")
    if stage_width is None:
        stage_width = 520
    if stage_height is None:
        stage_height = 300
    generated = {
        "project": project_name,
        "stage": {
            "w": stage_width,
            "h": stage_height,
            "bg": stage.get("background", "#FFFFFF"),
        },
        "fps": stage.get("fps", 12),
        "elements": [],
    }
    elements = project.get("elements", [])
    if not isinstance(elements, list):
        raise ValueError("elements 必须是数组")
    for index, element in enumerate(elements, 1):
        if not isinstance(element, dict):
            raise ValueError(f"elements[{index - 1}] 必须是对象")
        layout = element.get("layout", {})
        drawing = element.get("drawing", {})
        if not isinstance(layout, dict) or not isinstance(drawing, dict):
            raise ValueError(f"elements[{index - 1}] 的 layout/drawing 必须是对象")
        converted = copy.deepcopy(drawing)
        width = layout.get("width")
        height = layout.get("height")
        converted.update({
            "name": element.get("name", f"元素{index}"),
            "x": layout.get("left", 0),
            "y": layout.get("top", 0),
            "w": stage_width if width is None else width,
            "h": stage_height if height is None else height,
            "z": element.get("zIndex", index),
        })
        generated["elements"].append(converted)
    return generated

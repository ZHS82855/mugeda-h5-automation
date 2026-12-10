#!/usr/bin/env python3
"""按 JSON 规格一次生成整套 H5 素材 + 摆位参数表。

不依赖任何图像库、不依赖 PPT/设计稿。给一份规格，出：
    assets/NN-名称.svg   每个元素一张透明底素材（宽高=规格里的宽高）
    spec.md              直接照着摆位的参数表（宽 高 左 上 层次 + 交互表模板）
    preview.svg          合成预览，用浏览器打开就能看整体对不对

用法:
    python make_h5.py spec.json -o out/
    python make_h5.py --example          # 生成一份示例规格 spec.example.json

规格要点:
    stage   {w, h, bg}          舞台尺寸与背景色
    elements[]  每个元素：
        name    名称（进木疙瘩后必须改成这个，脚本按名字取对象）
        x y w h 左 上 宽 高（都是舞台像素）
        z       层次，1 最底
        以下任选一种画法：
          bg: true                 铺满的底色块（用 stage.bg）
          shape: "car"             内置造型（car/warning/check/cross/arrow/star/heart/pin/dot/play/pause/bar/phone/card）
          d: "M0 0 L10 10 ..."     自定义路径（viewBox = 元素自身 w×h）
          points: "0,40 50,0 100,40" 多边形
          text: "文案"             文字（可选 font/size/weight）
          type: "rect"|"circle"|"ellipse"  基础几何
        fill / stroke / strokeWidth / opacity / rx
        flip: true               水平镜像（朝向左侧）
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from xml.sax.saxutils import escape

# ---------------- 内置造型：坐标基于 0..w / 0..h 的相对比例 ----------------

def _car(w: float, h: float, el: dict) -> str:
    """简笔画小车（朝右）。车顶舱 + 车身 + 两轮。"""
    c = el.get("fill", "#F48FB1")
    dark = el.get("accent", "#37474F")
    body_top = h * 0.48
    body_h = h * 0.30
    wheel_r = h * 0.16
    wx1, wx2 = w * 0.26, w * 0.76
    wy = body_top + body_h
    cabin = (f'M {w*0.22:.1f} {body_top:.1f} '
             f'L {w*0.34:.1f} {h*0.18:.1f} '
             f'Q {w*0.36:.1f} {h*0.13:.1f} {w*0.42:.1f} {h*0.13:.1f} '
             f'L {w*0.66:.1f} {h*0.13:.1f} '
             f'Q {w*0.72:.1f} {h*0.13:.1f} {w*0.75:.1f} {h*0.18:.1f} '
             f'L {w*0.86:.1f} {body_top:.1f} Z')
    return (
        f'<path d="{cabin}" fill="{c}" stroke="{dark}" stroke-width="{max(1,h*0.02):.1f}" '
        f'stroke-linejoin="round"/>'
        f'<rect x="{w*0.06:.1f}" y="{body_top:.1f}" width="{w*0.88:.1f}" height="{body_h:.1f}" '
        f'rx="{h*0.09:.1f}" fill="{c}" stroke="{dark}" stroke-width="{max(1,h*0.02):.1f}"/>'
        f'<rect x="{w*0.38:.1f}" y="{h*0.21:.1f}" width="{w*0.24:.1f}" height="{h*0.16:.1f}" '
        f'rx="{h*0.03:.1f}" fill="#FFFFFF" opacity="0.85"/>'
        f'<circle cx="{wx1:.1f}" cy="{wy:.1f}" r="{wheel_r:.1f}" fill="{dark}"/>'
        f'<circle cx="{wx1:.1f}" cy="{wy:.1f}" r="{wheel_r*0.45:.1f}" fill="#CFD8DC"/>'
        f'<circle cx="{wx2:.1f}" cy="{wy:.1f}" r="{wheel_r:.1f}" fill="{dark}"/>'
        f'<circle cx="{wx2:.1f}" cy="{wy:.1f}" r="{wheel_r*0.45:.1f}" fill="#CFD8DC"/>'
    )


def _warning(w: float, h: float, el: dict) -> str:
    """警示三角 + 感叹号。"""
    f = el.get("fill", "#E53935")
    pad = min(w, h) * 0.06
    return (
        f'<path d="M {w/2:.1f} {pad:.1f} L {w-pad:.1f} {h-pad:.1f} L {pad:.1f} {h-pad:.1f} Z" '
        f'fill="{f}" stroke="{f}" stroke-width="{min(w,h)*0.10:.1f}" stroke-linejoin="round"/>'
        f'<rect x="{w/2-w*0.045:.1f}" y="{h*0.34:.1f}" width="{w*0.09:.1f}" height="{h*0.30:.1f}" '
        f'rx="{w*0.045:.1f}" fill="#FFFFFF"/>'
        f'<circle cx="{w/2:.1f}" cy="{h*0.76:.1f}" r="{w*0.055:.1f}" fill="#FFFFFF"/>'
    )


def _check(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#43A047")
    return (f'<path d="M {w*0.16:.1f} {h*0.52:.1f} L {w*0.40:.1f} {h*0.76:.1f} '
            f'L {w*0.84:.1f} {h*0.24:.1f}" fill="none" stroke="{c}" '
            f'stroke-width="{min(w,h)*0.16:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')


def _cross(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#E53935")
    s = min(w, h) * 0.16
    return (f'<path d="M {w*0.2:.1f} {h*0.2:.1f} L {w*0.8:.1f} {h*0.8:.1f} '
            f'M {w*0.8:.1f} {h*0.2:.1f} L {w*0.2:.1f} {h*0.8:.1f}" fill="none" '
            f'stroke="{c}" stroke-width="{s:.1f}" stroke-linecap="round"/>')


def _arrow(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#FFFFFF")
    d = el.get("dir", "right")
    rot = {"right": 0, "down": 90, "left": 180, "up": 270}.get(d, 0)
    body = (f'<path d="M {w*0.12:.1f} {h*0.38:.1f} L {w*0.58:.1f} {h*0.38:.1f} '
            f'L {w*0.58:.1f} {h*0.16:.1f} L {w*0.94:.1f} {h*0.5:.1f} '
            f'L {w*0.58:.1f} {h*0.84:.1f} L {w*0.58:.1f} {h*0.62:.1f} '
            f'L {w*0.12:.1f} {h*0.62:.1f} Z" fill="{c}" stroke-linejoin="round"/>')
    return f'<g transform="rotate({rot} {w/2:.1f} {h/2:.1f})">{body}</g>'


def _star(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#FFC107")
    import math
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        r = (min(w, h) / 2) * (1.0 if i % 2 == 0 else 0.42)
        pts.append(f"{w/2 + r*math.cos(ang):.1f},{h/2 + r*math.sin(ang):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{c}"/>'


def _heart(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#E91E63")
    return (f'<path d="M {w/2:.1f} {h*0.88:.1f} C {w*0.05:.1f} {h*0.55:.1f} {w*0.05:.1f} {h*0.10:.1f} '
            f'{w*0.5:.1f} {h*0.28:.1f} C {w*0.95:.1f} {h*0.10:.1f} {w*0.95:.1f} {h*0.55:.1f} '
            f'{w/2:.1f} {h*0.88:.1f} Z" fill="{c}"/>')


def _pin(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#E53935")
    return (f'<path d="M {w/2:.1f} {h:.1f} C {w*0.15:.1f} {h*0.60:.1f} {w*0.12:.1f} {h*0.08:.1f} '
            f'{w/2:.1f} {h*0.08:.1f} C {w*0.88:.1f} {h*0.08:.1f} {w*0.85:.1f} {h*0.60:.1f} '
            f'{w/2:.1f} {h:.1f} Z" fill="{c}"/>'
            f'<circle cx="{w/2:.1f}" cy="{h*0.34:.1f}" r="{w*0.15:.1f}" fill="#FFFFFF"/>')


def _dot(w: float, h: float, el: dict) -> str:
    return f'<circle cx="{w/2:.1f}" cy="{h/2:.1f}" r="{min(w,h)/2:.1f}" fill="{el.get("fill","#FF5252")}"/>'


def _play(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#FFFFFF")
    return f'<path d="M {w*0.26:.1f} {h*0.12:.1f} L {w*0.86:.1f} {h*0.5:.1f} L {w*0.26:.1f} {h*0.88:.1f} Z" fill="{c}"/>'


def _pause(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#FFFFFF")
    bw = w * 0.20
    return (f'<rect x="{w*0.24:.1f}" y="{h*0.14:.1f}" width="{bw:.1f}" height="{h*0.72:.1f}" rx="{bw*0.2:.1f}" fill="{c}"/>'
            f'<rect x="{w*0.56:.1f}" y="{h*0.14:.1f}" width="{bw:.1f}" height="{h*0.72:.1f}" rx="{bw*0.2:.1f}" fill="{c}"/>')


def _bar(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#4CAF50")
    track = el.get("track", "#E0E0E0")
    return (f'<rect x="0" y="0" width="{w:.1f}" height="{h:.1f}" rx="{h/2:.1f}" fill="{track}"/>'
            f'<rect x="0" y="0" width="{w*0.62:.1f}" height="{h:.1f}" rx="{h/2:.1f}" fill="{c}"/>')


def _phone(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#263238")
    return (f'<rect x="0" y="0" width="{w:.1f}" height="{h:.1f}" rx="{w*0.12:.1f}" fill="{c}"/>'
            f'<rect x="{w*0.05:.1f}" y="{h*0.035:.1f}" width="{w*0.90:.1f}" height="{h*0.90:.1f}" '
            f'rx="{w*0.08:.1f}" fill="#FFFFFF"/>')


def _card(w: float, h: float, el: dict) -> str:
    c = el.get("fill", "#FFFFFF")
    return (f'<rect x="0" y="0" width="{w:.1f}" height="{h:.1f}" rx="{min(w,h)*0.08:.1f}" '
            f'fill="{c}" stroke="{el.get("stroke","#E0E0E0")}" stroke-width="1"/>')


SHAPES = {
    "car": _car, "warning": _warning, "check": _check, "cross": _cross,
    "arrow": _arrow, "star": _star, "heart": _heart, "pin": _pin,
    "dot": _dot, "play": _play, "pause": _pause, "bar": _bar,
    "phone": _phone, "card": _card,
}


# ---------------- 渲染 ----------------

def render(el: dict, stage: dict) -> str:
    w = float(el.get("w", stage["w"]))
    h = float(el.get("h", stage["h"]))
    fill = el.get("fill", "#333333")
    stroke = el.get("stroke")
    sw = el.get("strokeWidth")
    common = f'fill="{fill}"'
    if stroke:
        common += f' stroke="{stroke}"'
        if sw:
            common += f' stroke-width="{sw}"'

    if el.get("bg"):
        color = el.get("fill") or stage["bg"]
        return f'<rect x="0" y="0" width="{w:.1f}" height="{h:.1f}" fill="{color}"/>'

    if "text" in el:
        fsize = el.get("size") or h * 0.72
        weight = el.get("weight", "bold")
        family = el.get("font", "Microsoft YaHei, PingFang SC, sans-serif")
        lines = str(el["text"]).split("\n")
        lh = fsize * 1.18
        y0 = h / 2 - lh * (len(lines) - 1) / 2
        spans = "".join(
            f'<tspan x="{w/2:.1f}" y="{y0 + i*lh:.1f}">{escape(t)}</tspan>'
            for i, t in enumerate(lines))
        return (f'<text text-anchor="middle" dominant-baseline="central" '
                f'font-family="{family}" font-size="{fsize:.1f}" font-weight="{weight}" '
                f'fill="{fill}">{spans}</text>')

    if "d" in el:
        return f'<path d="{el["d"]}" {common} stroke-linejoin="round" stroke-linecap="round"/>'

    if "points" in el:
        return f'<polygon points="{el["points"]}" {common} stroke-linejoin="round"/>'

    shape = el.get("shape")
    if shape:
        fn = SHAPES.get(shape)
        if not fn:
            raise ValueError(f'未知造型 "{shape}"，可选：{", ".join(sorted(SHAPES))}')
        return fn(w, h, el)

    t = el.get("type", "rect")
    if t == "circle":
        return f'<circle cx="{w/2:.1f}" cy="{h/2:.1f}" r="{min(w,h)/2:.1f}" {common}/>'
    if t == "ellipse":
        return f'<ellipse cx="{w/2:.1f}" cy="{h/2:.1f}" rx="{w/2:.1f}" ry="{h/2:.1f}" {common}/>'
    if t == "line":
        return (f'<line x1="0" y1="{h/2:.1f}" x2="{w:.1f}" y2="{h/2:.1f}" {common} '
                f'stroke-width="{el.get("strokeWidth", max(1,h*0.1))}"/>')
    rx = el.get("rx", 0)
    rx_attr = f'rx="{float(rx):.1f}"' if rx else ""
    return (f'<rect x="0" y="0" width="{w:.1f}" height="{h:.1f}" '
            f'{rx_attr} {common}/>')


def wrap_svg(body: str, w: float, h: float, opacity=None) -> str:
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
            f'viewBox="0 0 {w:.0f} {h:.0f}"{op}>{body}</svg>')


def slug(name: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\s]+', "-", str(name)).strip("-")
    return s or "element"


def build(spec: dict, out_dir: str) -> list[dict]:
    stage = spec.get("stage", {})
    stage.setdefault("w", 520)
    stage.setdefault("h", 300)
    stage.setdefault("bg", "#FFFFFF")
    els = spec.get("elements", [])
    if not els:
        raise ValueError("规格里没有 elements")

    for i, el in enumerate(els):
        el.setdefault("z", i + 1)
        el.setdefault("x", 0)
        el.setdefault("y", 0)
        el.setdefault("w", stage["w"])
        el.setdefault("h", stage["h"])
        el.setdefault("name", f"元素{i+1}")
        width, height = float(el["w"]), float(el["h"])
        if width <= 0 or height <= 0:
            raise ValueError(f"元素 {el.get('name', '?')} 的 w/h 必须大于 0")
        el["w"], el["h"] = width, height

    order = sorted(range(len(els)), key=lambda i: (els[i]["z"], i))
    os.makedirs(os.path.join(out_dir, "assets"), exist_ok=True)

    rows = []
    for seq, idx in enumerate(order, 1):
        el = els[idx]
        w, h = el["w"], el["h"]
        body = render(el, stage)
        if el.get("flip"):
            body = f'<g transform="translate({w:.1f} 0) scale(-1 1)">{body}</g>'
        svg = wrap_svg(body, w, h, el.get("opacity"))
        fname = f"{seq:02d}-{slug(el['name'])}.svg"
        with open(os.path.join(out_dir, "assets", fname), "w", encoding="utf-8") as f:
            f.write(svg)
        rows.append({"seq": seq, "name": el["name"], "file": fname, "el": el,
                     "w": w, "h": h})

    # 合成预览
    parts = [f'<rect x="0" y="0" width="{stage["w"]}" height="{stage["h"]}" fill="{stage["bg"]}"/>']
    for r in rows:
        el, w, h = r["el"], r["w"], r["h"]
        body = render(el, stage)
        tf = f'translate({float(el["x"]):.1f} {float(el["y"]):.1f})'
        if el.get("flip"):
            tf += f' translate({w:.1f} 0) scale(-1 1)'
        op = f' opacity="{el["opacity"]}"' if el.get("opacity") is not None else ""
        parts.append(f'<g transform="{tf}"{op}>{body}</g>')
    with open(os.path.join(out_dir, "preview.svg"), "w", encoding="utf-8") as f:
        f.write(wrap_svg("".join(parts), stage["w"], stage["h"]))

    write_spec_md(spec, stage, rows, out_dir)
    return rows


def write_spec_md(spec, stage, rows, out_dir):
    p = os.path.join(out_dir, "spec.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(f'# {spec.get("project", "H5 项目")} 素材与摆位表\n\n')
        f.write(f'- 舞台：**{stage["w"]} × {stage["h"]}** 背景 `{stage["bg"]}`\n')
        f.write(f'- 帧率：{spec.get("fps", 12)}\n')
        f.write(f'- 素材目录：`assets/`（全部透明底，宽高即下表数值）\n\n')
        f.write("## 元素表（按层次从底到顶加进舞台）\n\n")
        f.write("| 序 | 名称（进舞台后必须改成这个） | 文件 | 宽 | 高 | 左 | 上 |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for r in rows:
            el = r["el"]
            f.write(f'| {r["seq"]} | {r["name"]} | {r["file"]} | {r["w"]:.0f} | {r["h"]:.0f} '
                    f'| {float(el["x"]):.0f} | {float(el["y"]):.0f} |\n')
        f.write("\n> 摆位顺序固定：**宽 → 高 → 左 → 上**（改尺寸以中心缩放，会带动坐标）。\n")
        f.write("> 名称必须一字不差，舞台脚本是按名称取对象的。\n\n")
        f.write("## 交互表（自己填）\n\n")
        f.write("| 触发 | 对象 | 动作 | 参数 | 结束条件 |\n|---|---|---|---|---|\n")
        f.write("| click |  |  |  |  |\n")
    return p


EXAMPLE = {
    "project": "示例：双车相遇",
    "stage": {"w": 520, "h": 300, "bg": "#E9A13B"},
    "fps": 12,
    "elements": [
        {"name": "背景", "bg": True, "w": 520, "h": 300, "x": 0, "y": 0, "z": 1},
        {"name": "粉车", "shape": "car", "fill": "#F48FB1", "x": 7, "y": 184,
         "w": 109, "h": 80, "z": 2},
        {"name": "蓝车", "shape": "car", "fill": "#64B5F6", "x": 394, "y": 184,
         "w": 109, "h": 80, "flip": True, "z": 3},
        {"name": "警示文字", "text": "请注意安全驾驶", "fill": "#8E1A1A", "size": 30,
         "x": 140, "y": 96, "w": 210, "h": 40, "z": 4},
        {"name": "感叹号", "shape": "warning", "fill": "#E53935",
         "x": 356, "y": 86, "w": 52, "h": 52, "z": 5},
    ],
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="按 JSON 规格生成 H5 素材与摆位表")
    ap.add_argument("spec", nargs="?", help="spec.json 路径")
    ap.add_argument("-o", "--out", default=None, help="输出目录（默认 ./<项目名>_assets）")
    ap.add_argument("--example", action="store_true", help="生成示例规格 spec.example.json")
    args = ap.parse_args()

    if args.example:
        path = os.path.abspath("spec.example.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(EXAMPLE, f, ensure_ascii=False, indent=2)
        print(f"[示例] {path}")
        return 0

    if not args.spec:
        ap.print_help()
        return 1

    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    try:
        from .project_model import to_generator_spec
    except ImportError:
        try:
            from project_model import to_generator_spec
        except ModuleNotFoundError:
            from scripts.project_model import to_generator_spec
    spec = to_generator_spec(spec)
    out = args.out or os.path.join(os.getcwd(), f'{spec.get("project", "h5")}_assets')

    rows = build(spec, out)
    print(f"[完成] {len(rows)} 个元素 -> {os.path.join(out, 'assets')}")
    print(f"[参数表] {os.path.join(out, 'spec.md')}")
    print(f"[预览] {os.path.join(out, 'preview.svg')}")
    for r in rows:
        print(f'  {r["seq"]:02d} {r["name"]:<10} {r["w"]:>4.0f}×{r["h"]:<4.0f} '
              f'@({float(r["el"]["x"]):.0f},{float(r["el"]["y"]):.0f})')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

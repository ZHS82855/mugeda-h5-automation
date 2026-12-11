#!/usr/bin/env python3
"""从任意参考图（截图 / 设计稿 / 竞品页面）反推出 H5 的舞台参数与元素摆位。

不依赖 PPT、不依赖 PIL/Cairo，只用标准库解 PNG。
不需要安装任何东西，Windows 自带 Python 就能跑。

用法:
    python probe_ref.py 参考图.png
    python probe_ref.py 参考图.png --stage 520x300
    python probe_ref.py 参考图.png --stage 520x300 --crop -o out/

输出:
    终端     背景色、主色 Top6、每个元素的外接框
    out/spec.draft.json   可直接喂给 make_h5.py 的初稿规格（色块占位）
    out/ref.md            量好的参数表（含换算比例）
    out/assets/*.png      加 --crop 时：从参考图里直接抠出的元素（透明底）

随后：spec.draft.json 里把色块换成真素材，重跑 make_h5.py 即可。
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import zlib

# ---------------- PNG 解码（支持 8bit、非隔行、灰度/RGB/调色板/带Alpha） ----------------

def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def load_png(path: str) -> tuple[int, int, bytearray]:
    """返回 (w, h, RGBA 字节串)。"""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("不是 PNG 文件（请把截图另存为 PNG）")

    pos = 8
    w = h = depth = ctype = interlace = 0
    idat = bytearray()
    plte = b""
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif typ == b"PLTE":
            plte = body
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            break

    if depth != 8:
        raise ValueError(f"只支持 8 位色深，当前 {depth} 位（用系统截图工具重存一张即可）")
    if interlace:
        raise ValueError("不支持隔行 PNG，请重新导出")

    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if not bpp:
        raise ValueError(f"不支持的颜色类型 {ctype}")

    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    out = bytearray(stride * h)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                upleft = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, prev[i], upleft)) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line

    rgba = bytearray(w * h * 4)
    for i in range(w * h):
        base = i * bpp
        if ctype == 6:
            rgba[i * 4:i * 4 + 4] = out[base:base + 4]
        elif ctype == 2:
            rgba[i * 4:i * 4 + 3] = out[base:base + 3]
            rgba[i * 4 + 3] = 255
        elif ctype == 0:
            g = out[base]
            rgba[i * 4:i * 4 + 4] = bytes((g, g, g, 255))
        elif ctype == 4:
            g, a = out[base], out[base + 1]
            rgba[i * 4:i * 4 + 4] = bytes((g, g, g, a))
        else:  # 3 = 调色板
            idx = out[base]
            r, g, b = plte[idx * 3:idx * 3 + 3] if idx * 3 + 3 <= len(plte) else (0, 0, 0)
            rgba[i * 4:i * 4 + 4] = bytes((r, g, b, 255))
    return w, h, rgba


def save_png(path: str, w: int, h: int, rgba: bytearray) -> None:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(t: bytes, d: bytes) -> bytes:
        return (struct.pack(">I", len(d)) + t + d
                + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        f.write(chunk(b"IEND", b""))


# ---------------- 分析 ----------------

def hx(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


def top_colors(w: int, h: int, px: bytearray, n: int = 6):
    bucket: dict[tuple, list] = {}
    step = max(1, (w * h) // 60000)
    for i in range(0, w * h, step):
        o = i * 4
        if px[o + 3] < 16:
            continue
        k = (px[o] >> 4, px[o + 1] >> 4, px[o + 2] >> 4)
        b = bucket.get(k)
        if b:
            b[0] += 1
        else:
            bucket[k] = [1, px[o], px[o + 1], px[o + 2]]
    total = sum(v[0] for v in bucket.values()) or 1
    rows = sorted(bucket.values(), key=lambda v: v[0], reverse=True)[:n]
    return [(hx(r, g, b), c / total) for c, r, g, b in rows]


def detect_bg(w: int, h: int, px: bytearray) -> tuple[int, int, int]:
    """四角各取 5×5 补丁，投票出**精确**背景色（不量化）。"""
    cnt: dict[tuple, int] = {}
    for cx, cy in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)):
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                x, y = cx + dx, cy + dy
                if not (0 <= x < w and 0 <= y < h):
                    continue
                o = (y * w + x) * 4
                k = (-1, -1, -1, -1) if px[o + 3] < 16 else (px[o], px[o + 1], px[o + 2], 0)
                cnt[k] = cnt.get(k, 0) + 1
    best = max(cnt, key=cnt.get)
    if cnt[best] < 25:                    # 四角差异太大，退回全图主色
        c = top_colors(w, h, px, 1)[0][0]
        return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    return best[0], best[1], best[2]


def _hex2rgb(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def _near(a, b, gap: int) -> bool:
    """两个框各自外扩 gap 后是否相交。"""
    return not (a[2] + gap < b[0] or b[2] + gap < a[0]
                or a[3] + gap < b[1] or b[3] + gap < a[1])


def _same_line(a, b) -> bool:
    """纵向重叠 ≥60% 且高度接近 → 大概率是同一行字。"""
    ha, hb = a[3] - a[1], b[3] - b[1]
    if ha <= 0 or hb <= 0:
        return False
    ov = min(a[3], b[3]) - max(a[1], b[1])
    if ov < min(ha, hb) * 0.6:
        return False
    return 0.6 <= ha / hb <= 1.7


def _merge_two(a, b):
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]),
            a[4] + b[4]]


def merge_boxes(w: int, px: bytearray, boxes, gap: int = 14, color_tol: int = 40,
                bg=None):
    """同一行字会被拆成十几个连通块，靠这步拼回一整块。"""
    items = [{"box": list(b), "color": dominant_color(w, px, b, bg)} for b in boxes]
    merged = True
    while merged:
        merged = False
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i]["box"], items[j]["box"]
                if not _near(a, b, gap):
                    continue
                ci = _hex2rgb(items[i]["color"])
                cj = _hex2rgb(items[j]["color"])
                diff = sum(abs(p - q) for p, q in zip(ci, cj))
                # 同色很近 → 合并（一行字拼成一块）；同色但隔得远的不合并
                if diff > color_tol:
                    continue
                items[i]["box"] = _merge_two(a, b)
                items[i]["color"] = dominant_color(w, px, items[i]["box"], bg)
                del items[j]
                merged = True
                break
            if merged:
                break
    items.sort(key=lambda it: (it["box"][1], it["box"][0]))
    return [(it["box"], it["color"]) for it in items]


def components(w: int, h: int, px: bytearray, bg, tol: int = 36, min_area: int = 60,
               step: int = 1):
    """非背景的连通块外接框。step>1 时先降采样，块坐标再乘回 step。"""
    gw, gh = max(1, w // step), max(1, h // step)
    fg = bytearray(gw * gh)
    for gy in range(gh):
        sy = gy * step
        for gx in range(gw):
            sx = gx * step
            o = (sy * w + sx) * 4
            a = px[o + 3]
            if a < 16:
                v = 0 if bg[0] == -1 else 1
            else:
                if bg[0] == -1:
                    v = 0
                else:
                    v = 1 if (abs(px[o] - bg[0]) + abs(px[o + 1] - bg[1])
                              + abs(px[o + 2] - bg[2])) > tol else 0
            fg[gy * gw + gx] = v

    seen = bytearray(gw * gh)
    boxes = []
    for start in range(gw * gh):
        if not fg[start] or seen[start]:
            continue
        stack = [start]
        seen[start] = 1
        x0 = x1 = start % gw
        y0 = y1 = start // gw
        area = 0
        while stack:
            i = stack.pop()
            area += 1
            x, y = i % gw, i // gw
            if x < x0: x0 = x
            if x > x1: x1 = x
            if y < y0: y0 = y
            if y > y1: y1 = y
            if x > 0 and fg[i - 1] and not seen[i - 1]:
                seen[i - 1] = 1; stack.append(i - 1)
            if x < gw - 1 and fg[i + 1] and not seen[i + 1]:
                seen[i + 1] = 1; stack.append(i + 1)
            if y > 0 and fg[i - gw] and not seen[i - gw]:
                seen[i - gw] = 1; stack.append(i - gw)
            if y < gh - 1 and fg[i + gw] and not seen[i + gw]:
                seen[i + gw] = 1; stack.append(i + gw)
        if area >= min_area:
            boxes.append([x0 * step, y0 * step,
                          min(w, (x1 + 1) * step), min(h, (y1 + 1) * step), area])
    boxes.sort(key=lambda b: (b[1], b[0]))
    return boxes


def dominant_color(w: int, px: bytearray, box, bg=None) -> str:
    x0, y0, x1, y1 = box[0], box[1], box[2], box[3]
    cnt: dict[tuple, list] = {}
    for y in range(y0, y1):
        for x in range(x0, x1):
            o = (y * w + x) * 4
            if px[o + 3] < 16:
                continue
            if bg and bg[0] != -1 and (abs(px[o] - bg[0]) + abs(px[o + 1] - bg[1])
                                       + abs(px[o + 2] - bg[2])) <= 36:
                continue                      # 把背景色排除掉，别让它当选主色
            k = (px[o] >> 4, px[o + 1] >> 4, px[o + 2] >> 4)
            b = cnt.get(k)
            if b:
                b[0] += 1
            else:
                cnt[k] = [1, px[o], px[o + 1], px[o + 2]]
    if not cnt:
        return "#CCCCCC"
    c, r, g, b = max(cnt.values(), key=lambda v: v[0])
    return hx(r, g, b)


def crop_asset(w: int, px: bytearray, box, bg) -> tuple[int, int, bytearray]:
    """抠出一个连通块：框外透明，框内背景色也置透明。"""
    x0, y0, x1, y1, _ = box
    cw, ch = x1 - x0, y1 - y0
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        for x in range(cw):
            so = ((y0 + y) * w + (x0 + x)) * 4
            a = px[so + 3]
            keep = a >= 16
            if keep and bg[0] != -1:
                if (abs(px[so] - bg[0]) + abs(px[so + 1] - bg[1])
                        + abs(px[so + 2] - bg[2])) <= 36:
                    keep = False
            do = (y * cw + x) * 4
            if keep:
                out[do:do + 4] = px[so:so + 4]
    return cw, ch, out


def main() -> int:
    ap = argparse.ArgumentParser(description="参考图 → H5 舞台参数与元素摆位")
    ap.add_argument("image", help="参考图（PNG）")
    ap.add_argument("--stage", default=None, help="目标舞台尺寸，如 520x300；默认=原图尺寸")
    ap.add_argument("--tol", type=int, default=36, help="背景容差，色块粘一起就调小")
    ap.add_argument("--min-area", type=int, default=60, help="最小连通块面积（降采样后）")
    ap.add_argument("--step", type=int, default=1, help="降采样倍数，图大时开 2 或 3")
    ap.add_argument("--crop", action="store_true", help="把每个元素抠成透明底 PNG")
    ap.add_argument("--gap", type=int, default=10, help="同色块合并间距，文字被拆开就调大")
    ap.add_argument("--pad", type=int, default=2, help="检出框外扩像素（抵掉边缘羽化）")
    ap.add_argument("--no-merge", action="store_true", help="不合并，保留原始连通块")
    ap.add_argument("-o", "--out", default=None, help="输出目录")
    args = ap.parse_args()

    src = os.path.abspath(args.image)
    if not os.path.isfile(src):
        print(f"[错误] 找不到 {src}", file=sys.stderr)
        return 1

    w, h, px = load_png(src)
    if args.stage:
        sw, sh = [int(v) for v in args.stage.lower().replace("×", "x").split("x")]
    else:
        sw, sh = w, h
    sx, sy = sw / w, sh / h

    bg = detect_bg(w, h, px)
    colors = top_colors(w, h, px)
    boxes = components(w, h, px, bg, args.tol, args.min_area, args.step)

    # 合并同色近邻块 → 一行字拼成一个整体
    if args.no_merge:
        items = [(b, dominant_color(w, px, b, bg)) for b in boxes]
    else:
        items = merge_boxes(w, px, boxes, args.gap, bg=bg)

    # 外扩，抵掉边缘羽化造成的缩小；四边都夹到图内
    if args.pad:
        items = [([max(0, b[0] - args.pad), max(0, b[1] - args.pad),
                   min(w, b[2] + args.pad), min(h, b[3] + args.pad), b[4]], c)
                 for b, c in items]

    out_dir = args.out or (os.path.splitext(src)[0] + "_probe")
    os.makedirs(os.path.join(out_dir, "assets"), exist_ok=True)

    print(f"[参考图] {w}×{h}  →  舞台 {sw}×{sh}  (x{sx:.3f})")
    print(f"[背景色] {'透明' if bg[0] == -1 else hx(*bg)}")
    print("[主色] " + "  ".join(f"{c} {p*100:.0f}%" for c, p in colors))
    print(f"[元素] 检出 {len(items)} 块\n")

    spec = {"project": os.path.splitext(os.path.basename(src))[0],
            "stage": {"w": sw, "h": sh,
                      "bg": "#FFFFFF" if bg[0] == -1 else hx(*bg)},
            "elements": []}
    lines = []
    n_text = n_box = 0
    for i, (box, color) in enumerate(items, 1):
        x0, y0, x1, y1, area = box
        tx, ty = round(x0 * sx), round(y0 * sy)
        tw, th = max(1, round((x1 - x0) * sx)), max(1, round((y1 - y0) * sy))
        # 命名启发：扁而宽 → 文案；接近方/竖 → 图形
        if th and tw / th >= 1.8 and th <= sh * 0.30:
            n_text += 1
            name = f"文案{n_text}"
        else:
            n_box += 1
            name = f"图形{n_box}"
        if args.crop:
            cw, ch, buf = crop_asset(w, px, box, bg)
            fname = f"{i:02d}-{name}.png"
            save_png(os.path.join(out_dir, "assets", fname), cw, ch, buf)
            asset = f"assets/{fname}"
        else:
            asset = "（色块占位）"
        spec["elements"].append({"name": name, "type": "rect", "fill": color,
                                 "x": tx, "y": ty, "w": tw, "h": th, "z": i})
        lines.append(f"| {i} | {name} | {tx} | {ty} | {tw} | {th} | {color} | "
                     f"({x0},{y0})-({x1},{y1}) | {asset} |")
        print(f"  {i:02d} {name:<6} {tw}×{th} @({tx},{ty})  {color}")

    with open(os.path.join(out_dir, "spec.draft.json"), "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=2)

    with open(os.path.join(out_dir, "ref.md"), "w", encoding="utf-8") as f:
        f.write(f"# 参考图量取结果\n\n")
        f.write(f"- 参考图：{w}×{h}\n- 换算比例：x{sx:.3f} / y{sy:.3f}\n")
        f.write(f"- 舞台：{sw}×{sh}\n")
        f.write(f"- 背景色：{'透明' if bg[0] == -1 else hx(*bg)}\n\n")
        f.write("| # | 名称 | 左 | 上 | 宽 | 高 | 主色 | 原图坐标 | 素材 |\n")
        f.write("|---|---|---|---|---|---|---|---|---|\n")
        f.write("\n".join(lines))
        f.write("\n\n> 色块只是占位，确认位置无误后换真素材，再跑 make_h5.py 出成品。\n")
        f.write("> 一块里混了多个物体时调小 --tol 或加大 --step 重跑。\n")

    print(f"\n[初稿] {os.path.join(out_dir, 'spec.draft.json')}")
    print(f"[参数表] {os.path.join(out_dir, 'ref.md')}")
    if args.crop:
        print(f"[抠图] {os.path.join(out_dir, 'assets')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

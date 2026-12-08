#!/usr/bin/env python3
"""Natural nearest-neighbor mosaic redaction (no solid black bars)."""
from __future__ import annotations

from pathlib import Path
from PIL import Image
import hashlib
import base64
import re
from datetime import datetime

CERTS = Path("/workspace/grok-campus-lead-portfolio/certs")
HTML = Path("/workspace/grok-campus-lead-portfolio/index.html")


def mosaic_region(im: Image.Image, box, block: int = 20) -> None:
    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = im.size
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        return
    region = im.crop((x0, y0, x1, y1))
    rw, rh = region.size
    sw = max(2, rw // block)
    sh = max(2, rh // block)
    small = region.resize((sw, sh), Image.Resampling.NEAREST)
    pixelated = small.resize((rw, rh), Image.Resampling.NEAREST)
    im.paste(pixelated, (x0, y0))


def apply_mosaic(im: Image.Image, boxes, block: int = 20) -> Image.Image:
    out = im.convert("RGB").copy()
    for box in boxes:
        mosaic_region(out, box, block=block)
    return out


def P(w: int, h: int, x0: float, y0: float, x1: float, y1: float):
    return (w * x0, h * y0, w * x1, h * y1)


# (source, boxes as fraction tuples, block, out_ext)
specs = {
    # 01 navigator — name only (~40-46% height in center badge)
    "01": (
        "img-01.jpg",
        [(0.30, 0.392, 0.70, 0.462)],
        22,
        "jpg",
    ),
    # 02 internship — opening school+major+name line
    "02": (
        "img-02.jpg",
        [(0.07, 0.272, 0.93, 0.342)],
        14,
        "jpg",
    ),
    # 06 energy competition
    "06": (
        "img-06.jpg",
        [
            (0.01, 0.12, 0.20, 0.22),   # top-left 云南民大 logo text
            (0.18, 0.575, 0.80, 0.640), # 参赛院校：云南民族大学
            (0.15, 0.685, 0.93, 0.745), # 参赛学生 names
            (0.18, 0.745, 0.58, 0.805), # 指导教师
            (0.55, 0.900, 0.95, 0.990), # 证书编号
        ],
        18,
        "jpg",
    ),
    # 07 oriental fortune — school+names same band; keep 省赛三等奖
    "07": (
        "img-07.jpg",
        [
            (0.08, 0.415, 0.92, 0.505), # 云南民族大学 + names + 团队
            (0.10, 0.640, 0.55, 0.760), # 指导老师
            (0.05, 0.820, 0.70, 0.945), # 证书编号
        ],
        18,
        "jpg",
    ),
    # 08 career planning
    "08": (
        "img-08.jpg",
        [
            (0.02, 0.02, 0.38, 0.20),   # school logos
            (0.08, 0.30, 0.55, 0.41),   # 霍俊晗 同学
            (0.08, 0.41, 0.94, 0.56),   # body with school/college
            (0.42, 0.70, 0.96, 0.93),   # issuing org + seal
        ],
        18,
        "jpg",
    ),
    # 09 iCAN
    "09": (
        "img-09.webp",
        [
            (0.44, 0.46, 0.96, 0.555),  # 参赛单位
            (0.44, 0.555, 0.97, 0.650), # 团队成员
            (0.44, 0.650, 0.86, 0.735), # 指导老师
            (0.50, 0.860, 0.99, 0.995), # QR + cert id
        ],
        18,
        "webp",
    ),
    # 10 English writing
    "10": (
        "img-10.jpg",
        [
            (0.18, 0.350, 0.82, 0.420), # 霍俊晗 同学
            (0.18, 0.670, 0.82, 0.780), # cert number
        ],
        20,
        "jpg",
    ),
}

md5s = {}
paths = {}
fields = {
    "01": "name in navigator badge",
    "02": "school + major + name in opening line",
    "06": "top school logo abbr; 参赛院校; student names; advisor; cert ID",
    "07": "school + recipient names; advisor; cert ID",
    "08": "school logos; name; body school/college; issuing org/seal",
    "09": "参赛单位; team members; advisor; QR + cert ID",
    "10": "name; cert ID",
}

for key, (src_name, boxes_f, block, ext) in specs.items():
    src = CERTS / src_name
    im = Image.open(src)
    w, h = im.size
    boxes = [P(w, h, *b) for b in boxes_f]
    out = apply_mosaic(im, boxes, block=block)
    out_path = CERTS / f"img-{key}-mosaic.{ext}"
    if ext == "webp":
        out.save(out_path, format="WEBP", quality=90)
    else:
        out.save(out_path, quality=92)
    data = out_path.read_bytes()
    md5s[key] = hashlib.md5(data).hexdigest()
    paths[key] = out_path
    print(f"{key}: {out_path.name} {out.size[0]}x{out.size[1]} boxes={len(boxes)} block={block} md5={md5s[key][:12]} bytes={len(data)}")
    print(f"    masked: {fields[key]}")

# Embed into HTML
html = HTML.read_text()
pat = re.compile(r'src="(data:image/(jpeg|jpg|png|webp);base64,([^"]+))"')
matches = list(pat.finditer(html))
print(f"found {len(matches)} embeds")
replacements = {1: "01", 2: "02", 6: "06", 7: "07", 8: "08", 9: "09", 10: "10"}
for idx in sorted(replacements.keys(), reverse=True):
    key = replacements[idx]
    data = paths[key].read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    mime = "image/webp" if paths[key].suffix == ".webp" else "image/jpeg"
    new = f'src="data:{mime};base64,{b64}"'
    m = matches[idx]
    html = html[: m.start()] + new + html[m.end() :]

stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S Asia/Singapore")
if "<!-- cache-bust:" in html:
    html = re.sub(
        r"<!-- cache-bust:.*?-->",
        f"<!-- cache-bust: {stamp} mosaic-v1 -->",
        html,
        count=1,
    )
else:
    html = html.replace("<head>", f"<head>\n<!-- cache-bust: {stamp} mosaic-v1 -->", 1)

HTML.write_text(html)
print("email:", "3372460244@qq.com" in html)
print("yunnan plain count:", html.count("云南民族"))
print("phone match:", bool(re.search(r"1[3-9]\d{9}", html)))
print("html bytes:", HTML.stat().st_size)
print("MD5_PREFIXES", {k: v[:12] for k, v in md5s.items()})
print("FULL_MD5", md5s)

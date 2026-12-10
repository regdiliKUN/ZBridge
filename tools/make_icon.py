# -*- coding: utf-8 -*-
"""
生成 ZBridge 图标（需要 Pillow；仅构建时使用，exe 运行时不依赖）。

设计：Z 即是桥
  - 圆角方块底，深青色渐变（与程序背景 #0e1a18、主色 #25c2b0 同源）。
  - 粗体 "Z"，颜色沿笔画从橙（新版本 2025/2026）渐变到青（目标 2022）：
    文件从新版本一侧"过桥"到旧版本一侧。
  - Z 的下横就是桥面，下方一道拱 + 立柱，组成一座拱桥 —— "Z" + "Bridge"。
  - Z 起点（左上）与桥面终点（右下）各有一个版本节点。
  - 小尺寸自动简化：<=32px 去立柱，<=20px 只保留 Z 和拱线，保证 16px 也清晰。

输出：
  src/assets/zbridge.ico      多尺寸 16~256：exe / 快捷方式 / 文件夹共用
  src/assets/zbridge.png      256px：窗口图标、引导页
  src/assets/zbridge_64.png   64px：程序头部 logo
  src/assets/zbridge_1024.png 1024px：README / 发布页

用法：python tools/make_icon.py [--preview 预览图路径]
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "assets")

ORANGE = (255, 138, 76)
TEAL = (37, 194, 176)
ARCH = (226, 248, 244)
BG_TOP = (24, 62, 56)
BG_BOT = (8, 20, 18)
HUE_DIR = int(os.environ.get("ZB_HUE_DIR", "-1"))


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def hue_lerp(a, b, t):
    """在 HSV 空间按色相插值：橙 -> 金 -> 青，中段保持鲜亮而不发灰。"""
    import colorsys
    ha, sa, va = colorsys.rgb_to_hsv(*[c / 255 for c in a])
    hb, sb, vb = colorsys.rgb_to_hsv(*[c / 255 for c in b])
    if HUE_DIR < 0 and hb > ha:      # 反向绕色环：橙 -> 品红 -> 紫 -> 青
        hb -= 1.0
    h = (ha + (hb - ha) * t) % 1.0
    s = sa + (sb - sa) * t
    v = va + (vb - va) * t
    s *= 1 - 0.42 * math.sin(math.pi * t)   # 中段略降饱和，避免发荧光
    return tuple(int(round(c * 255)) for c in colorsys.hsv_to_rgb(h, s, v))


def vgrad(S, c0, c1):
    g = Image.new("RGB", (1, S))
    for y in range(S):
        g.putpixel((0, y), lerp(c0, c1, y / max(1, S - 1)))
    return g.resize((S, S))


def line_grad(S, c0, c1, p0, p1):
    """沿 p0->p1 方向的线性渐变（小图计算后放大）。"""
    n = 128
    sm = Image.new("RGB", (n, n))
    sp = sm.load()
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L2 = dx * dx + dy * dy
    for y in range(n):
        for x in range(n):
            X, Y = (x + 0.5) * S / n, (y + 0.5) * S / n
            t = ((X - p0[0]) * dx + (Y - p0[1]) * dy) / L2
            sp[x, y] = hue_lerp(c0, c1, min(1.0, max(0.0, t)))
    return sm.resize((S, S), Image.BILINEAR)


def render(size):
    S = 1024 if size > 64 else max(256, size * 8)
    lvl = 3 if size >= 48 else (2 if size >= 24 else 1)   # 细节级别
    f = lambda v: v * S

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # ---- 底板 ----
    pad = round(f(0.03 if lvl == 3 else 0.0))
    rad = round(f(0.23))
    box = [pad, pad, S - pad - 1, S - pad - 1]
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, rad, fill=255)
    img.paste(vgrad(S, BG_TOP, BG_BOT).convert("RGBA"), (0, 0), m)
    if lvl >= 2:
        o = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(o).rounded_rectangle(box, rad, outline=TEAL + (80,), width=max(2, S // 200))
        img = Image.alpha_composite(img, o)

    # ---- Z 几何 ----
    sw = f({3: 0.118, 2: 0.14, 1: 0.165}[lvl])        # 笔画粗细
    h = sw / 2
    L, R = f(0.22), f(0.78)
    T = f({3: 0.25, 2: 0.24, 1: 0.22}[lvl])           # 上横中线
    D = f({3: 0.60, 2: 0.62, 1: 0.64}[lvl])           # 下横（桥面）中线
    theta = math.atan2(D - T, R - L)
    w = sw / math.sin(theta)                          # 斜笔在水平方向的宽度

    zm = Image.new("L", (S, S), 0)
    zd = ImageDraw.Draw(zm)
    zd.rectangle([L, T - h, R, T + h], fill=255)
    zd.rectangle([L, D - h, R, D + h], fill=255)
    zd.polygon([(R - w, T - h), (R, T - h), (L + w, D + h), (L, D + h)], fill=255)
    # 斜笔两端做一点外凸，避免锐角处断开
    zd.rectangle([R - w, T - h, R, T + h], fill=255)
    zd.rectangle([L, D - h, L + w, D + h], fill=255)

    zlayer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    zlayer.paste(line_grad(S, ORANGE, TEAL, (L + f(0.05), T), (R - f(0.05), D)), (0, 0), zm)

    # ---- 拱桥（下横=桥面）----
    deck_bot = D + h
    foot_y = f({3: 0.835, 2: 0.86, 1: 0.88}[lvl])
    ax0, ax1 = L + f(0.035), R - f(0.035)
    apex_gap = f(0.035) if lvl >= 2 else f(0.05)      # 拱顶与桥面的间隙
    apex_y = deck_bot + apex_gap
    aw = f({3: 0.042, 2: 0.055, 1: 0.07}[lvl])        # 拱线粗细
    cx = (ax0 + ax1) / 2
    rx = (ax1 - ax0) / 2
    ry = foot_y - apex_y

    def arch_y(x):
        u = (x - cx) / rx
        return foot_y - ry * math.sqrt(max(0.0, 1 - u * u))

    al = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ad = ImageDraw.Draw(al)
    # 拱 = 外椭圆与内椭圆之间的实心带（比折线更顺滑）
    outer, inner = [], []
    for i in range(181):
        a = math.pi * i / 180
        outer.append((cx - (rx + aw / 2) * math.cos(a), foot_y - (ry + aw / 2) * math.sin(a)))
        inner.append((cx - (rx - aw / 2) * math.cos(a), foot_y - (ry - aw / 2) * math.sin(a)))
    ad.polygon(outer + inner[::-1], fill=ARCH + (255,))
    # 立柱（拱 -> 桥面）
    if lvl == 3:
        cw = f(0.026)
        for x in (f(0.335), f(0.415), f(0.585), f(0.665)):
            ad.rectangle([x - cw / 2, deck_bot - 2, x + cw / 2, arch_y(x)], fill=ARCH + (200,))
    # 拱脚基座
    if lvl >= 2:
        bw, bh = f(0.075), f(0.03)
        for x in (ax0, ax1):
            ad.rounded_rectangle([x - bw / 2, foot_y - bh * 0.2, x + bw / 2, foot_y + bh],
                                 radius=bh / 2, fill=ARCH + (255,))

    # ---- 投影 ----
    if lvl == 3:
        sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        sm = Image.new("L", (S, S), 0)
        sm.paste(zm, (0, 0))
        sm.paste(255, (0, 0), al.split()[3])
        sh.paste((0, 0, 0, 140), (0, round(f(0.018))), sm)
        sh = sh.filter(ImageFilter.GaussianBlur(f(0.018)))
        img = Image.alpha_composite(img, sh)

    img = Image.alpha_composite(img, al)
    img = Image.alpha_composite(img, zlayer)

    # ---- 版本节点 ----
    if lvl >= 2:
        nl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        nd = ImageDraw.Draw(nl)
        nr = h * (1.22 if lvl == 3 else 1.1)
        for (x, y), col in (((L + h * 0.2, T), ORANGE), ((R - h * 0.2, D), TEAL)):
            nd.ellipse([x - nr, y - nr, x + nr, y + nr], fill=col + (255,))
            ir = nr * 0.42
            nd.ellipse([x - ir, y - ir, x + ir, y + ir], fill=BG_BOT + (255,))
        img = Image.alpha_composite(img, nl)

    return img.resize((size, size), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    frames = {s: render(s) for s in sizes}
    ico = os.path.join(OUT, "zbridge.ico")
    frames[256].save(ico, format="ICO", sizes=[(s, s) for s in sizes],
                     append_images=[frames[s] for s in sizes if s != 256])
    frames[256].save(os.path.join(OUT, "zbridge.png"))
    frames[64].save(os.path.join(OUT, "zbridge_64.png"))
    render(1024).save(os.path.join(OUT, "zbridge_1024.png"))

    if "--preview" in sys.argv:
        dst = sys.argv[sys.argv.index("--preview") + 1]
        show = [256, 128, 64, 48, 32, 24, 16]
        W = sum(show) + 20 * (len(show) + 1)
        sheet = Image.new("RGBA", (W, 592), (30, 30, 30, 255))
        sheet.paste(Image.new("RGBA", (W, 296), (236, 236, 236, 255)), (0, 296))
        x = 20
        for s in show:
            sheet.alpha_composite(frames[s], (x, 20 + 256 - s))
            sheet.alpha_composite(frames[s], (x, 316 + 256 - s))
            x += s + 20
        sheet.save(dst)
    print("icon ->", ico)


if __name__ == "__main__":
    main()

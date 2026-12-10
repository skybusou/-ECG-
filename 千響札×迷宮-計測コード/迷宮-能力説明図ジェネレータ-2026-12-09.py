# -*- coding: utf-8 -*-
"""千響札×迷宮 駒の能力説明図ジェネレータ（既存図の様式を計測して再現）"""
from PIL import Image, ImageDraw, ImageFont
import math, sys

FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
BG    = (24, 32, 28)
CELL  = (38, 50, 44)
BORD  = (70, 88, 80)
GOLD  = (250, 200, 80)
GREEN = (46, 140, 90)
RED   = (178, 84, 62)
OFFW  = (240, 240, 235)
WHITE = (255, 255, 255)
GREEN_OUT = (140, 235, 180)
RED_OUT   = (240, 150, 130)
LABEL_G   = (120, 220, 165)
SQ_FILL   = (34, 84, 58)
ARROW     = (120, 230, 170)
CREAM     = (216, 208, 192)
DARK_FILL = (22, 28, 24)
DARK_BORD = (52, 64, 58)
DARK_TXT  = (150, 160, 150)

def F(size):
    return ImageFont.truetype(FONT, size)

def cx(c): return 60 + 120 * (c - 1)   # col 1..7 center x
def cy(r): return 170 + 120 * (r - 1)  # row 1..5 center y

def base():
    img = Image.new('RGB', (840, 710), BG)
    d = ImageDraw.Draw(img)
    for r in range(5):
        for c in range(7):
            x0, y0 = 4 + 120 * c, 114 + 120 * r
            d.rounded_rectangle([x0, y0, x0 + 112, y0 + 112], radius=10,
                                fill=CELL, outline=BORD, width=2)
    return img, d

def title(d, text):
    d.text((420, 48), text, font=F(44), fill=OFFW, anchor='mm')

def line(d, p0, p1, color=GOLD, w=6):
    d.line([p0, p1], fill=color, width=w)

def ring(d, c, r):
    x, y = cx(c), cy(r)
    d.ellipse([x - 23, y - 23, x + 23, y + 23], outline=GOLD, width=6)

def disc(d, c, r, fill, out_c, text, gold_ring=False):
    x, y = cx(c), cy(r)
    if gold_ring:
        d.ellipse([x - 50, y - 50, x + 50, y + 50], outline=GOLD, width=4)
    d.ellipse([x - 42, y - 42, x + 42, y + 42], fill=fill)
    d.ellipse([x - 44, y - 44, x + 44, y + 44], outline=out_c, width=3)
    d.text((x, y), text, font=F(40), fill=WHITE, anchor='mm')

def own_label(d, c, r):
    x, y = cx(c), cy(r)
    d.text((x - 116, y - 84), '自分の駒', font=F(23), fill=LABEL_G, anchor='la')

def green_tile(d, c, r):
    x0, y0 = 4 + 120 * (c - 1), 114 + 120 * (r - 1)
    d.rounded_rectangle([x0 + 9, y0 + 9, x0 + 103, y0 + 103], radius=8,
                        fill=SQ_FILL, outline=GREEN_OUT, width=3)
    x, y = cx(c), cy(r)
    d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=GREEN_OUT, width=3)

def dark_cell(d, c, r, label):
    x0, y0 = 4 + 120 * (c - 1), 114 + 120 * (r - 1)
    d.rounded_rectangle([x0, y0, x0 + 112, y0 + 112], radius=10,
                        fill=DARK_FILL, outline=DARK_BORD, width=2)
    d.text((cx(c), cy(r)), label, font=F(20), fill=DARK_TXT, anchor='mm')

def wall_v(d, boundary_c, r, broken=False):
    """boundary_c: 左側の列番号。その列と次の列の間の縦壁。"""
    bx = 6 + 120 * boundary_c - 6  # gap center x = 120*boundary_c
    bx = 120 * boundary_c
    y0, y1 = 114 + 120 * (r - 1) + 2, 114 + 120 * (r - 1) + 110
    if not broken:
        d.rectangle([bx - 7, y0, bx + 7, y1], fill=CREAM)
    else:
        d.rectangle([bx - 10, y0 - 4, bx + 4, y0 + 42], fill=CREAM)
        d.rectangle([bx - 4, y1 - 42, bx + 10, y1 + 4], fill=CREAM)
        # 破片
        d.polygon([(bx - 8, y0 + 48), (bx - 4, y0 + 52), (bx - 8, y0 + 56), (bx - 12, y0 + 52)], fill=CREAM)
        d.polygon([(bx + 9, y1 - 50), (bx + 13, y1 - 46), (bx + 9, y1 - 42), (bx + 5, y1 - 46)], fill=CREAM)

def arc_arrow(d, p0, pc, p1, color=ARROW, w=6):
    pts = []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * pc[0] + t ** 2 * p1[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * pc[1] + t ** 2 * p1[1]
        pts.append((x, y))
    d.line(pts, fill=color, width=w, joint='curve')
    # 矢じり: 終端の接線方向
    dx, dy = p1[0] - pc[0], p1[1] - pc[1]
    L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
    px, py = -uy, ux
    tip = (p1[0] + ux * 12, p1[1] + uy * 12)
    b0 = (p1[0] + px * 9, p1[1] + py * 9)
    b1 = (p1[0] - px * 9, p1[1] - py * 9)
    d.polygon([tip, b0, b1], fill=color)

# ---------------- 八方（旧線・複製テスト用） ----------------
def happo(old_lines=True):
    img, d = base()
    B = (cx(4), cy(3)); P = (cx(3), cy(3)); R1 = (cx(2), cy(3))
    dests_B = [(4, 2), (5, 2), (5, 3), (5, 4), (4, 4), (3, 4), (3, 2)]
    for (c, r) in dests_B:
        line(d, B, (cx(c), cy(r)))
    line(d, B, R1)
    if old_lines:
        line(d, P, (cx(2), cy(2)))
        line(d, P, (cx(2), cy(4)))
    else:
        line(d, R1, (cx(2), cy(2)))
        line(d, R1, (cx(2), cy(4)))
    for (c, r) in dests_B + [(2, 3), (2, 2), (2, 4)]:
        ring(d, c, r)
    disc(d, 3, 3, GREEN, GREEN_OUT, '八方')
    disc(d, 4, 3, RED, RED_OUT, '相手')
    own_label(d, 3, 3)
    title(d, '《八方》の押し出し')
    return img
# ---------------- 爆壁 ----------------
def bakuheki():
    img, d = base()
    green_tile(d, 4, 3)
    wall_v(d, 3, 3, broken=True)
    # 移動の矢印（双壁と同じ緑）: 破れた壁の隙間を通る
    d.rectangle([344, 404, 398, 416], fill=ARROW)
    d.polygon([(398, 394), (398, 426), (424, 410)], fill=ARROW)
    disc(d, 3, 3, GREEN, GREEN_OUT, '爆壁')
    own_label(d, 3, 3)
    d.text((360, 322), '壁を破壊して進む', font=F(22), fill=OFFW, anchor='mm')
    title(d, '《爆壁》の移動と壁破壊')
    return img

# ---------------- 跳走 ----------------
def chosou():
    img, d = base()
    green_tile(d, 3, 4)
    dark_cell(d, 3, 2, '暗くなったマス')
    B = (cx(4), cy(3))
    for (c, r) in [(5, 3), (4, 2), (4, 4)]:
        line(d, B, (cx(c), cy(r)))
    for (c, r) in [(5, 3), (4, 2), (4, 4)]:
        ring(d, c, r)
    wall_v(d, 3, 3, broken=False)
    arc_arrow(d, (338, 378), (364, 258), (392, 370))
    disc(d, 3, 3, GREEN, GREEN_OUT, '跳走', gold_ring=True)
    disc(d, 4, 3, RED, RED_OUT, '相手')
    own_label(d, 3, 3)
    title(d, '《跳走》の移動と跳躍')
    return img

if __name__ == '__main__':
    which = sys.argv[1]
    if which == 'replica':
        happo(old_lines=True).save('/tmp/happo_replica.png')
    elif which == 'happo_new':
        happo(old_lines=False).save('/tmp/happo_new.png')
    elif which == 'bakuheki':
        bakuheki().save('/tmp/bakuheki.png')
    elif which == 'chosou':
        chosou().save('/tmp/chosou.png')
    print('done', which)

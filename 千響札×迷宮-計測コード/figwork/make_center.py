# -*- coding: utf-8 -*-
"""千響札×迷宮 硬直解消 見取り図 (7x7)
既存の能力説明図ジェネレータ (~/workspace/user/迷宮-能力説明図ジェネレータ-2026-12-09.py)
の様式 (色・寸法・フォント) をそのまま使い、盤面だけ 7x7 に拡張したもの。
場面は正本 ver.3.1 第2部7節の具体例:
  グループX = 呼吸点 (2,2) (2,6) (4,4)、グループY = (6,2) (6,6)。
  XとYを結ぶ経路は F区間 ( F1=(4,2), F2=(5,2) の間の扉 ) だけ。
  第4列と第5列の間の壁 (第2行のF区間を除く) が両グループを分けている。
  線通路 = 外側の呼吸点4つを通る16マスの環 (金色の線)。
  線通路上の扉にある壁 (3枚) には ×印: 硬直解消で全て取り除かれる。
"""
from PIL import Image, ImageDraw, ImageFont
import math, sys

FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
BG    = (24, 32, 28)
CELL  = (38, 50, 44)
BORD  = (70, 88, 80)
GOLD  = (250, 200, 80)
OFFW  = (240, 240, 235)
GREEN_OUT = (140, 235, 180)
RED_OUT   = (240, 150, 130)
LABEL_G   = (120, 220, 165)
SQ_FILL   = (34, 84, 58)
CREAM     = (216, 208, 192)

def F(size):
    return ImageFont.truetype(FONT, size)

def cx(c): return 60 + 120 * (c - 1)          # col 1..7 center x
def cy(r): return 170 + 120 * (r - 1)         # row 1..7 center y
def cell0(c, r): return 4 + 120 * (c - 1), 114 + 120 * (r - 1)

W, H = 840, 1056

img = Image.new('RGB', (W, H), BG)
d = ImageDraw.Draw(img)

# --- 盤面 7x7 ---
for r in range(1, 8):
    for c in range(1, 8):
        x0, y0 = cell0(c, r)
        d.rounded_rectangle([x0, y0, x0 + 112, y0 + 112], radius=10,
                            fill=CELL, outline=BORD, width=2)

# --- 線通路 (16マスの環) ---
RING = [(2, 2), (3, 2), (4, 2), (5, 2), (6, 2), (6, 3), (6, 4), (6, 5),
        (6, 6), (5, 6), (4, 6), (3, 6), (2, 6), (2, 5), (2, 4), (2, 3)]
pts = [(cx(c), cy(r)) for (c, r) in RING]
for i in range(len(pts)):
    d.line([pts[i], pts[(i + 1) % len(pts)]], fill=GOLD, width=6)

def arrowhead(tip, direction):
    ux, uy = direction
    px, py = -uy, ux
    b0 = (tip[0] - ux * 22 + px * 10, tip[1] - uy * 22 + py * 10)
    b1 = (tip[0] - ux * 22 - px * 10, tip[1] - uy * 22 - py * 10)
    d.polygon([tip, b0, b1], fill=GOLD)

# 環の向きを示す矢じり2つ (右辺を下へ、下辺を左へ)
arrowhead((cx(6), cy(3) + 40), (0, 1))
arrowhead((cx(3) - 40, cy(6)), (-1, 0))

# --- 呼吸点マーカー (グループX / グループY) ---
def vent(c, r, letter, letter_color):
    x0, y0 = cell0(c, r)
    d.rounded_rectangle([x0 + 9, y0 + 9, x0 + 103, y0 + 103], radius=8,
                        fill=SQ_FILL, outline=GOLD, width=3)
    x, y = cx(c), cy(r)
    d.ellipse([x - 25, y - 25, x + 25, y + 25], outline=GOLD, width=4)
    d.text((x, y), letter, font=F(30), fill=letter_color, anchor='mm')

for (c, r) in [(2, 2), (2, 6), (4, 4)]:
    vent(c, r, 'X', GREEN_OUT)
for (c, r) in [(6, 2), (6, 6)]:
    vent(c, r, 'Y', RED_OUT)

# グループ名ラベル (第1行の空きマスに)
d.text((cx(2), cy(1)), 'グループX', font=F(24), fill=LABEL_G, anchor='mm')
d.text((cx(6), cy(1)), 'グループY', font=F(24), fill=RED_OUT, anchor='mm')

# --- F区間 (F1=(4,2), F2=(5,2)) ---
for (c, r, lab) in [(4, 2, 'F1'), (5, 2, 'F2')]:
    x0, y0 = cell0(c, r)
    d.rounded_rectangle([x0 + 4, y0 + 4, x0 + 108, y0 + 108], radius=9,
                        outline=GOLD, width=4)
    d.text((x0 + 13, y0 + 9), lab, font=F(22), fill=GOLD, anchor='la')
d.text((480, 93), 'F区間', font=F(22), fill=GOLD, anchor='mm')

# --- 壁 ---
def wall_v(boundary_c, r):
    bx = 120 * boundary_c
    y0, y1 = 114 + 120 * (r - 1) + 2, 114 + 120 * (r - 1) + 110
    d.rectangle([bx - 7, y0, bx + 7, y1], fill=CREAM)

def wall_h(c, r):
    """r行目と r+1行目の間の横壁 (c列目)。"""
    gy = 120 * r + 110
    x = cx(c)
    d.rectangle([x - 54, gy - 7, x + 54, gy + 7], fill=CREAM)

# 第4列と第5列の間の仕切り (第2行 = F区間 だけ開いている)
for r in (1, 3, 4, 5, 6, 7):
    wall_v(4, r)
# 線通路上の扉の壁 (追加の2枚)
wall_h(2, 3)   # (2,3)-(2,4)
wall_h(6, 4)   # (6,4)-(6,5)
# F区間の通路条件 (ver.3.6): F1・F2 の横側の4辺は全て壁
wall_h(4, 1)   # F1の上辺 (4,1)-(4,2)
wall_h(5, 1)   # F2の上辺 (5,1)-(5,2)
wall_h(4, 2)   # F1の下辺 (4,2)-(4,3)
wall_h(5, 2)   # F2の下辺 (5,2)-(5,3)

# --- 線通路上の壁への ×印 (硬直解消で取り除かれる) ---
def xmark(x, y):
    s = 13
    d.line([(x - s, y - s), (x + s, y + s)], fill=RED_OUT, width=5)
    d.line([(x - s, y + s), (x + s, y - s)], fill=RED_OUT, width=5)

xmark(480, cy(6))        # (4,6)-(5,6) の間の縦壁
xmark(cx(2), 120 * 3 + 110)  # (2,3)-(2,4) の間の横壁
xmark(cx(6), 120 * 4 + 110)  # (6,4)-(6,5) の間の横壁

# --- タイトルと注記 ---
d.text((420, 48), '硬直解消', font=F(44), fill=OFFW, anchor='mm')

def fit(text, y, max_w=810, start=26):
    size = start
    while size > 14:
        fnt = F(size)
        if d.textlength(text, font=fnt) <= max_w:
            break
        size -= 1
    d.text((420, y), text, font=F(size), fill=OFFW, anchor='mm')

fit('通り道がF区間だけになると発動する', 986)
fit('硬直解消：線通路上の壁を全て取り除く', 1022)

img.save('/home/hatch/workspace/user/千響札×迷宮-硬直解消図-2026-12-09.png')
print('saved center figure', img.size)

# -*- coding: utf-8 -*-
"""千響札×迷宮 《跳走》能力説明図 ver.3.9 対応版 (桂馬の動きを追加)

既存ジェネレータ (~/workspace/user/迷宮-能力説明図ジェネレータ-2026-12-09.py)
の様式・ヘルパーをそのまま使い、chosou() の場面に桂馬の動きを足したもの。

場面 (既存図と同じ):
  跳走 (3,3)、相手 B (4,3)、間の壁、壁を越える跳躍の弧、
  Bからのずらし先 (5,3) (4,2) (4,4) の金の線と輪、
  暗くなったマス (3,2)、通常の移動先 (3,4) の緑タイル。
追加:
  桂馬の移動先8か所 (1,2) (1,4) (2,1) (2,5) (4,1) (4,5) (5,2) (5,4) に
  跳躍色 (ARROW) の輪と菱印を置き、跳走から各移動先へ弧の矢印を引く。
  通常の移動先 (緑タイル)・ずらし先 (金の輪) と区別できるようにする。
"""
import importlib.util
import math

spec = importlib.util.spec_from_file_location(
    'gen', '/home/hatch/workspace/user/迷宮-能力説明図ジェネレータ-2026-12-09.py')
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

from PIL import ImageDraw  # noqa: E402

cx, cy = gen.cx, gen.cy
F = gen.F
ARROW = gen.ARROW
LABEL_G = gen.LABEL_G


def knight_ring(d, c, r):
    """桂馬の移動先マーカー: 跳躍色の輪 + 菱印。"""
    x, y = cx(c), cy(r)
    d.ellipse([x - 23, y - 23, x + 23, y + 23], outline=ARROW, width=6)
    s = 11
    d.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], outline=ARROW, width=3)


def knight_arc(d, p_from, p_to):
    """跳走の中心から桂馬の移動先へ、進行方向の左側へ膨らむ弧の矢印。"""
    x0, y0 = p_from
    x1, y1 = p_to
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    ux, uy = dx / dist, dy / dist
    # 始点は駒の円の縁、終点は移動先の輪の手前
    sx, sy = x0 + ux * 48, y0 + uy * 48
    ex, ey = x1 - ux * 34, y1 - uy * 34
    # 制御点: 中点を進行方向左手 (画面座標で (dy,-dx) 方向) へ膨らませる
    mx, my = (sx + ex) / 2, (sy + ey) / 2
    px, py = uy, -ux
    off = dist * 0.22
    pc = (mx + px * off, my + py * off)
    gen.arc_arrow(d, (sx, sy), pc, (ex, ey), color=ARROW, w=5)


def chosou_v2():
    img, d = gen.base()
    # --- 既存図と同じ要素 ---
    gen.green_tile(d, 3, 4)                       # 通常の移動先
    gen.dark_cell(d, 3, 2, '暗くなったマス')       # 活動不能領域 (移動できない)
    B = (cx(4), cy(3))
    for (c, r) in [(5, 3), (4, 2), (4, 4)]:       # ずらし先
        gen.line(d, B, (cx(c), cy(r)))
    for (c, r) in [(5, 3), (4, 2), (4, 4)]:
        gen.ring(d, c, r)
    gen.wall_v(d, 3, 3, broken=False)             # 跳走と相手の間の壁
    # --- 桂馬の動き (追加) ---
    origin = (cx(3), cy(3))
    knights = [(1, 2), (1, 4), (2, 1), (2, 5), (4, 1), (4, 5), (5, 2), (5, 4)]
    for (c, r) in knights:
        knight_arc(d, origin, (cx(c), cy(r)))
    for (c, r) in knights:
        knight_ring(d, c, r)
    d.text((cx(6), cy(1)), '桂馬の動き', font=F(24), fill=ARROW, anchor='mm')
    # --- 壁を越える跳躍 (既存図と同じ) ---
    gen.arc_arrow(d, (338, 378), (364, 258), (392, 370))
    # --- 駒 ---
    gen.disc(d, 3, 3, gen.GREEN, gen.GREEN_OUT, '跳走', gold_ring=True)
    gen.disc(d, 4, 3, gen.RED, gen.RED_OUT, '相手')
    gen.own_label(d, 3, 3)
    gen.title(d, '《跳走》の移動と跳躍')
    return img


if __name__ == '__main__':
    out = '/home/hatch/workspace/user/迷宮-跳走の跳躍具体例-2026-12-10.png'
    chosou_v2().save(out)
    print('saved', out)

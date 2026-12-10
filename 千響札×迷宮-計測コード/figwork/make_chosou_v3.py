# -*- coding: utf-8 -*-
"""千響札×迷宮 《跳走》能力説明図 ver.3.14/3.15 対応版 (描き直し)

正本 ver.3.14 の弱体化に合わせた構成:
  基本の跳走 (3,3) の移動はナイトの動きだけ。
  通常の移動先 (緑タイル)・隣接マスへの跳躍の弧・隣接した相手の描写は入れない。
  ナイトの移動先8か所それぞれに、跳走の側を向いた辺へ壁を1枚ずつ描き、
  壁があっても跳べることを示す。
本人の追加希望:
  移動先の1つ (5,2) に相手の駒を置き、着地でずらせること (ずらし先つき) を示す。
  左方向のずらし先 (4,2) は、その辺の壁に塞がれているので描かない。
  別の移動先 (1,4) に味方の駒を置き、跳走が移動せずに「跳」を与えられる
  (合成の受け手になる) ことを、金の輪とラベルで示す。
用語は ver.3.15 に従い「ナイトの動き」。
本人の指摘 (2026-12-10) による修正:
  移動先には他の図と同じ様式の緑色のボックス (gen.green_tile) を加える。
  味方へのラベルは「跳を与えると跳走は移動しない」に改める (2行表示)。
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
GOLD = gen.GOLD
CREAM = gen.CREAM


def wall_h(d, c, r):
    """r行目と r+1行目の間の横壁 (c列目)。make_center.py の様式に合わせた。"""
    gy = 120 * r + 110
    x = cx(c)
    d.rectangle([x - 54, gy - 7, x + 54, gy + 7], fill=CREAM)


def knight_ring(d, c, r):
    """ナイトの移動先マーカー: 跳躍色の輪 + 菱印。(v2 と同じ)"""
    x, y = cx(c), cy(r)
    d.ellipse([x - 23, y - 23, x + 23, y + 23], outline=ARROW, width=6)
    s = 11
    d.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], outline=ARROW, width=3)


def knight_arc(d, p_from, p_to):
    """跳走の中心からナイトの移動先へ、進行方向の左側へ膨らむ弧の矢印。(v2 と同じ)"""
    x0, y0 = p_from
    x1, y1 = p_to
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    ux, uy = dx / dist, dy / dist
    sx, sy = x0 + ux * 48, y0 + uy * 48
    ex, ey = x1 - ux * 34, y1 - uy * 34
    mx, my = (sx + ex) / 2, (sy + ey) / 2
    px, py = uy, -ux
    off = dist * 0.22
    pc = (mx + px * off, my + py * off)
    gen.arc_arrow(d, (sx, sy), pc, (ex, ey), color=ARROW, w=5)


def chosou_v3():
    img, d = gen.base()
    origin = (cx(3), cy(3))
    knights = [(1, 2), (1, 4), (2, 1), (2, 5), (4, 1), (4, 5), (5, 2), (5, 4)]
    opponent = (5, 2)   # 着地でずらせる相手
    ally = (1, 4)       # 跳を与えられる味方

    # --- 移動可能な場所: 他の図と同じ緑色のボックス ---
    for (c, r) in knights:
        gen.green_tile(d, c, r)

    # --- 各移動先に、跳走の側を向いた辺へ壁を1枚ずつ ---
    # 縦壁 (主軸が横の移動先: 跳走から見て左右2マス先)
    gen.wall_v(d, 1, 2, broken=False)   # (1,2) の右辺
    gen.wall_v(d, 1, 4, broken=False)   # (1,4) の右辺
    gen.wall_v(d, 4, 2, broken=False)   # (5,2) の左辺
    gen.wall_v(d, 4, 4, broken=False)   # (5,4) の左辺
    # 横壁 (主軸が縦の移動先: 跳走から見て上下2マス先)
    wall_h(d, 2, 1)                     # (2,1) の下辺
    wall_h(d, 4, 1)                     # (4,1) の下辺
    wall_h(d, 2, 4)                     # (2,5) の上辺
    wall_h(d, 4, 4)                     # (4,5) の上辺

    # --- ナイトの動き: 弧の矢印 (壁の上を越える) ---
    for (c, r) in knights:
        knight_arc(d, origin, (cx(c), cy(r)))
    # --- 空きの移動先の印 ---
    for (c, r) in knights:
        if (c, r) not in (opponent, ally):
            knight_ring(d, c, r)
    d.text((cx(6), cy(1)), 'ナイトの動き', font=F(24), fill=ARROW, anchor='mm')

    # --- 相手への着地ずらし: ずらし先 (壁のある左方向は除く) ---
    B = (cx(opponent[0]), cy(opponent[1]))
    slides = [(5, 1), (5, 3), (6, 2)]
    for (c, r) in slides:
        gen.line(d, B, (cx(c), cy(r)))
    for (c, r) in slides:
        gen.ring(d, c, r)
    d.text((cx(7), cy(2)), 'ずらせる', font=F(24), fill=GOLD, anchor='mm')

    # --- 駒 ---
    gen.disc(d, 3, 3, gen.GREEN, gen.GREEN_OUT, '跳走', gold_ring=True)
    gen.disc(d, *opponent, gen.RED, gen.RED_OUT, '相手')
    gen.disc(d, *ally, gen.GREEN, gen.GREEN_OUT, '味方', gold_ring=True)
    d.text((82, cy(5) - 14), '跳を与えると', font=F(20), fill=GOLD, anchor='mm')
    d.text((82, cy(5) + 14), '跳走は移動しない', font=F(20), fill=GOLD, anchor='mm')
    gen.own_label(d, 3, 3)
    gen.title(d, '《跳走》の移動')
    return img


if __name__ == '__main__':
    out = '/home/hatch/workspace/user/迷宮-跳走の跳躍具体例-2026-12-10.png'
    chosou_v3().save(out)
    print('saved', out)

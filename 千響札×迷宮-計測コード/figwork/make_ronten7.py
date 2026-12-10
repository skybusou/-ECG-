# -*- coding: utf-8 -*-
"""千響札×迷宮 論点7 (硬直解消の発動条件) 具体例 a/b/c の見取り図 (7x7)。

決着しないまま硬直解消の判定 (処理順序⑦) まで進む盤面の具体例:
  (a) 片方の成分が片側陣営のみ・もう一方が混合だが、封殺の駒数条件に届かない
  (b) 両方の成分とも両陣営の駒が混合している
  (c) 呼吸点を含むが駒が1つも無い成分がある
いずれも生存呼吸点5つが経路のない2成分 (3+2) に分かれ、④通常勝敗・
⑤分断・⑥封殺のどれでも決着しないことを、描画前に計測エンジン
(maze_engine5) で検証してから描く。

様式は make_center.py (硬直解消図) と能力説明図ジェネレータに合わせる:
盤面・壁・呼吸点マーカー・駒ディスク (緑=自軍 / 赤=相手) の色と寸法。
"""
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
import maze_engine5 as e5
from maze_engine2 import components, VENT_CELLS, VENT_MASK0, _edge_bit

from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
BG    = (24, 32, 28)
CELL  = (38, 50, 44)
BORD  = (70, 88, 80)
GOLD  = (250, 200, 80)
GREEN = (46, 140, 90)
RED   = (178, 84, 62)
OFFW  = (240, 240, 235)
GREEN_OUT = (140, 235, 180)
RED_OUT   = (240, 150, 130)
LABEL_G   = (120, 220, 165)
SQ_FILL   = (34, 84, 58)
CREAM     = (216, 208, 192)

ATK, CHG, DEF, ARM, CNT, COR = range(6)
NICK2 = ['強打', '八方', '縦走', '横走', '双壁', '先壁']


def F(size):
    return ImageFont.truetype(FONT, size)


def cx(c): return 60 + 120 * (c - 1)
def cy(r): return 170 + 120 * (r - 1)
def cell0(c, r): return 4 + 120 * (c - 1), 114 + 120 * (r - 1)
def cell(c, r): return (r - 1) * 7 + (c - 1)


def v_walls(boundary_c):
    w = 0
    for r in range(1, 8):
        a, b = cell(boundary_c, r), cell(boundary_c + 1, r)
        w |= _edge_bit(min(a, b), max(a, b))
    return w


def h_walls(boundary_r):
    w = 0
    for c in range(1, 8):
        a, b = cell(c, boundary_r), cell(c, boundary_r + 1)
        w |= _edge_bit(min(a, b), max(a, b))
    return w


def mk(spec):
    pieces = {}
    for (c, r, side, base) in spec:
        cl = cell(c, r)
        assert cl not in pieces and cl not in VENT_CELLS
        pieces[cl] = e5.mk_piece(side, base)
    return pieces


# ---------------- 盤面定義 (検証スクリプトと同一) ----------------
SPEC_A = dict(
    pieces=mk([
        (1, 1, 0, ATK), (3, 3, 0, CHG), (2, 4, 0, DEF), (4, 6, 0, ARM),
        (5, 1, 0, CNT), (7, 4, 0, COR),
        (6, 4, 1, ATK), (5, 5, 1, CHG), (7, 7, 1, DEF), (7, 1, 1, ARM),
    ]),
    walls=v_walls(4), taken=(2, 0),
    vents={'X': [(2, 2), (2, 6), (4, 4)], 'Y': [(6, 2), (6, 6)]},
    wall_draw=[('v', 4, r) for r in range(1, 8)],
    group_label={'X': (2, 1), 'Y': (6, 1)},
    title='具体例a 封殺に届かない',
    captions=[
        '左の成分：自軍のみ4駒　右の成分：混合（自軍2・相手4）',
        '⑤分断にならない：右の成分に両軍が共存している',
        '⑥封殺にならない：4駒でも相手が4つ（3以下ではない）',
        '呼吸点は左3つ・右2つに分かれ行き来できない → ⑦の判定へ',
    ],
    out='/home/hatch/workspace/user/迷宮-論点7-具体例a-2026-12-10.png',
)

SPEC_B = dict(
    pieces=mk([
        (1, 2, 0, ATK), (5, 3, 0, CHG), (3, 4, 0, DEF),
        (7, 2, 1, ATK), (4, 1, 1, CHG),
        (3, 6, 0, ARM), (6, 7, 0, CNT),
        (5, 5, 1, DEF), (1, 7, 1, ARM), (7, 6, 1, CNT),
    ]),
    walls=h_walls(4), taken=(1, 1),
    vents={'X': [(2, 2), (6, 2), (4, 4)], 'Y': [(2, 6), (6, 6)]},
    wall_draw=[('h', c, 4) for c in range(1, 8)],
    group_label={'X': (1, 1), 'Y': (4, 7)},
    title='具体例b 両方とも混合',
    captions=[
        '上の成分（自軍3・相手2）も下の成分（自軍2・相手3）も混合',
        '⑤分断にならない：どの成分にも両軍が共存している',
        '⑥封殺にならない：片側陣営のみの成分が無い',
        '呼吸点は上3つ・下2つに分かれ行き来できない → ⑦の判定へ',
    ],
    out='/home/hatch/workspace/user/迷宮-論点7-具体例b-2026-12-10.png',
)

SPEC_C = dict(
    pieces=mk([
        (1, 1, 0, ATK), (3, 2, 0, CHG), (5, 3, 0, DEF),
        (1, 5, 0, ARM), (4, 6, 0, CNT), (5, 7, 0, COR),
        (2, 4, 1, ATK), (5, 1, 1, CHG), (1, 3, 1, DEF),
        (3, 5, 1, ARM), (2, 7, 1, CNT), (4, 2, 1, COR),
    ]),
    walls=v_walls(5), taken=(0, 0),
    vents={'X': [(2, 2), (2, 6), (4, 4)], 'Y': [(6, 2), (6, 6)]},
    wall_draw=[('v', 5, r) for r in range(1, 8)],
    group_label={'X': (3, 1), 'Y': (7, 4)},
    title='具体例c 駒の無い成分',
    captions=[
        '右の成分：呼吸点が2つあるが、駒が1つも無い',
        '⑤分断にならない：左の成分に両軍が共存している',
        '⑥封殺にならない：片側陣営のみの成分が無い',
        '呼吸点は左3つ・右2つに分かれ行き来できない → ⑦の判定へ',
    ],
    out='/home/hatch/workspace/user/迷宮-論点7-具体例c-2026-12-10.png',
)


def verify(spec):
    """描画前にエンジンで再検証する (検証スクリプトと同じ条件)。"""
    pieces, walls = spec['pieces'], spec['walls']
    t0, t1 = spec['taken']
    state = (pieces, walls, VENT_MASK0, t0, t1, 0)
    _p, vm2, _a, _b, captured, gone = e5.settle(dict(pieces), walls, VENT_MASK0, t0, t1)
    assert not captured and not gone and vm2 == VENT_MASK0, 'settleで除去・消滅が起きる'
    alive = [v for v in VENT_CELLS if (vm2 >> v) & 1]
    assert len(alive) in (4, 5), '生存呼吸点が4/5でない'
    comp, _sizes, _vc = components(walls, vm2)
    assert len({comp[v] for v in alive}) == 2, '呼吸点が2成分に分かれていない'
    assert e5.winner(pieces, t0, t1, 0) is None and e5.winner(pieces, t0, t1, 1) is None, '④で決着する'
    assert e5.separation_result(state, 0) is None and e5.separation_result(state, 1) is None, '⑤で決着する'
    assert e5.blockade_result(state) is None, '⑥で決着する'


# ---------------- 描画 ----------------
RING = [(2, 2), (3, 2), (4, 2), (5, 2), (6, 2), (6, 3), (6, 4), (6, 5),
        (6, 6), (5, 6), (4, 6), (3, 6), (2, 6), (2, 5), (2, 4), (2, 3)]
def vents_xy(spec):
    out = {}
    for letter, cells in spec['vents'].items():
        for cr in cells:
            out[cr] = letter
    return out

W, H = 840, 1136


def draw(spec):
    verify(spec)
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)

    # 盤面 7x7
    for r in range(1, 8):
        for c in range(1, 8):
            x0, y0 = cell0(c, r)
            d.rounded_rectangle([x0, y0, x0 + 112, y0 + 112], radius=10,
                                fill=CELL, outline=BORD, width=2)

    # 線通路 (16マスの環)
    pts = [(cx(c), cy(r)) for (c, r) in RING]
    for i in range(len(pts)):
        d.line([pts[i], pts[(i + 1) % len(pts)]], fill=GOLD, width=6)

    # 呼吸点マーカー (グループX=緑 / グループY=赤)
    for (c, r), letter in vents_xy(spec).items():
        x0, y0 = cell0(c, r)
        d.rounded_rectangle([x0 + 9, y0 + 9, x0 + 103, y0 + 103], radius=8,
                            fill=SQ_FILL, outline=GOLD, width=3)
        x, y = cx(c), cy(r)
        d.ellipse([x - 25, y - 25, x + 25, y + 25], outline=GOLD, width=4)
        d.text((x, y), letter, font=F(30),
               fill=GREEN_OUT if letter == 'X' else RED_OUT, anchor='mm')

    # グループ名ラベル
    for letter, (c, r) in spec['group_label'].items():
        d.text((cx(c), cy(r)), f'グループ{letter}', font=F(24),
               fill=LABEL_G if letter == 'X' else RED_OUT, anchor='mm')

    # 壁
    def wall_v(boundary_c, r):
        bx = 120 * boundary_c
        y0, y1 = 114 + 120 * (r - 1) + 2, 114 + 120 * (r - 1) + 110
        d.rectangle([bx - 7, y0, bx + 7, y1], fill=CREAM)

    def wall_h(c, boundary_r):
        gy = 120 * boundary_r + 110
        x = cx(c)
        d.rectangle([x - 54, gy - 7, x + 54, gy + 7], fill=CREAM)

    for kind, a, b in spec['wall_draw']:
        if kind == 'v':
            wall_v(a, b)
        else:
            wall_h(a, b)

    # 駒 (緑=自軍 / 赤=相手、二つ名つき)
    for cl, p in spec['pieces'].items():
        r, c = divmod(cl, 7)
        x, y = cx(c + 1), cy(r + 1)
        fill, out_c = (GREEN, GREEN_OUT) if p[0] == 0 else (RED, RED_OUT)
        d.ellipse([x - 42, y - 42, x + 42, y + 42], fill=fill)
        d.ellipse([x - 44, y - 44, x + 44, y + 44], outline=out_c, width=3)
        d.text((x, y), NICK2[p[1]], font=F(40), fill=(255, 255, 255), anchor='mm')

    # タイトルと凡例
    d.text((420, 48), spec['title'], font=F(44), fill=OFFW, anchor='mm')
    d.text((420, 92), '緑の駒＝自軍　赤の駒＝相手　金の輪＝呼吸点', font=F(22),
           fill=OFFW, anchor='mm')

    # 注記
    def fit(text, y, max_w=810, start=26):
        size = start
        while size > 14:
            if d.textlength(text, font=F(size)) <= max_w:
                break
            size -= 1
        d.text((420, y), text, font=F(size), fill=OFFW, anchor='mm')

    for i, line in enumerate(spec['captions']):
        fit(line, 988 + 36 * i)

    img.save(spec['out'])
    print('saved', spec['out'], img.size)


if __name__ == '__main__':
    for spec in (SPEC_A, SPEC_B, SPEC_C):
        draw(spec)

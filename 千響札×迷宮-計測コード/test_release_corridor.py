# 硬直解消の「通路」条件の検証テスト (2026-12-10 本人の指摘)
# F区間は、単に連続する2マスではなく「通路」でなければならない。
# その判定として、2マス (F1, F2) の横側の4辺 (通路の向きに対して
# 垂直な辺、F1 の両側2辺と F2 の両側2辺) が全て壁であることを
# 発動の条件に加えた。これで両端だけが出口になる。
# 追加の裁定 (2026-12-10): F区間が盤の端のマスにある場合に、横側の
# 辺が盤外へ向かう時は、その辺も壁として数える。
# 座標は正本の (列,行) 1始まり表記。cell = (行-1)*7 + (列-1)。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
import maze_engine5 as E
from maze_engine2 import _edge_bit, VENT_MASK0

def C(col, row):
    return (row - 1) * 7 + (col - 1)

def edge(a, b):
    return _edge_bit(min(a, b), max(a, b))

def mkstate(pieces, walls=0, vents=VENT_MASK0):
    return (pieces, walls, vents, 0, 0, 0)

def P(side, col, row):
    return (C(col, row), E.mk_piece(side, 0))

fails = []
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond:
        fails.append(name)

# ---------- 横向きの通路 (正本 第2部 7. 例の形) ----------
# 盤を左右に分け、唯一の接続を (4,2)-(5,2) とする。左の部屋は
# 列1〜4 (呼吸点3つ)、右の部屋は列5〜7 (呼吸点2つ)。
boundary = 0
for r in range(1, 8):
    if r == 2:
        continue
    boundary |= edge(C(4, r), C(5, r))
LATERAL_H = [edge(C(4, 2), C(4, 1)), edge(C(4, 2), C(4, 3)),
             edge(C(5, 2), C(5, 1)), edge(C(5, 2), C(5, 3))]
line_wall = edge(C(2, 2), C(3, 2))   # 線通路上の壁
pieces = dict([P(0, 2, 3), P(1, 6, 3)])

# 1. 横側の4辺が全て壁 (通路) -> 発動する
walls = boundary | line_wall
for e in LATERAL_H:
    walls |= e
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('通路 横側4辺が全て壁 -> 発動する', rel)
check('通路 発動時、線通路の壁が消える', rel and not (nst[1] & line_wall))

# 2. 横側の辺が1つでも開いている -> 2マスが連続していても発動しない
for i, e in enumerate(LATERAL_H):
    w = boundary | line_wall
    for j, e2 in enumerate(LATERAL_H):
        if i != j:
            w |= e2
    nst, rel = E.apply_release(mkstate(pieces, walls=w))
    check(f'通路 横側の辺{i + 1}が開いている -> 発動しない', not rel)

# 3. 横側の辺が1つも無い (出入口型) -> 発動しない
nst, rel = E.apply_release(mkstate(pieces, walls=boundary | line_wall))
check('通路 横側の辺なし -> 発動しない', not rel)

# ---------- 縦向きの通路 ----------
# 盤を上下に分け、唯一の接続を (2,3)-(2,4) とする。上の部屋は
# 行1〜3 (呼吸点 (2,2)(6,2) = 2つ)、下の部屋は行4〜7
# (呼吸点 (4,4)(2,6)(6,6) = 3つ)。
boundary_v = 0
for c in range(1, 8):
    if c == 2:
        continue
    boundary_v |= edge(C(c, 3), C(c, 4))
LATERAL_V = [edge(C(2, 3), C(1, 3)), edge(C(2, 3), C(3, 3)),
             edge(C(2, 4), C(1, 4)), edge(C(2, 4), C(3, 4))]
pieces_v = dict([P(0, 3, 2), P(1, 5, 5)])

walls = boundary_v | line_wall
for e in LATERAL_V:
    walls |= e
nst, rel = E.apply_release(mkstate(pieces_v, walls=walls))
check('通路 縦向き・横側4辺が全て壁 -> 発動する', rel)

w = boundary_v | line_wall
for e in LATERAL_V[1:]:
    w |= e
nst, rel = E.apply_release(mkstate(pieces_v, walls=w))
check('通路 縦向き・横側の辺が1つ開いている -> 発動しない', not rel)

# ---------- 盤の端の通路 (追加の裁定) ----------
# F区間が1行目 (盤の上端) にある横向きの通路。横側のうち上側の
# 辺は盤外へ向かうため、壁として数える。下側の2辺だけを壁に
# すれば通路になる。
boundary_e = 0
for r in range(2, 8):
    boundary_e |= edge(C(4, r), C(5, r))
lower_lat = edge(C(4, 1), C(4, 2)) | edge(C(5, 1), C(5, 2))
pieces_e = dict([P(0, 2, 3), P(1, 6, 3)])

walls = boundary_e | line_wall | lower_lat
nst, rel = E.apply_release(mkstate(pieces_e, walls=walls))
check('通路 盤端 (盤外の辺は壁として数える) -> 発動する', rel)

# 盤端でも、実在する横側の辺が開いていれば発動しない
walls = boundary_e | line_wall | edge(C(4, 1), C(4, 2))
nst, rel = E.apply_release(mkstate(pieces_e, walls=walls))
check('通路 盤端・下側の横辺が開いている -> 発動しない', not rel)

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

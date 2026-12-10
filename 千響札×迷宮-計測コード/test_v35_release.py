# ver.3.5 硬直解消 発動条件 (4) の検証テスト (2026-12-09)
# 正本: ~/workspace/user/千響札×迷宮-ver3.5-2026-12-09.txt 第2部 3.(4)
# 「F区間の扉を壁にした時にできる二つの部屋が、両陣営で別れている
# こと。各部屋に駒があり、各部屋の駒は一方の陣営のみで、二つの部屋
# の陣営が異なる場合に限る。どちらかの部屋に両陣営の駒が混ざって
# いる場合や、片方の部屋に駒が無い場合は、発動しない。」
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

fails = []
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond:
        fails.append(name)

# 盤を左右に分け、唯一の接続を線通路上の扉 (4,2)-(5,2) とする
# (正本 第2部 7. 例の形)。その扉を壁にすると、左の部屋は列1〜4、
# 右の部屋は列5〜7。生存呼吸点は左 (2,2)(2,6)(4,4) = 3つ、
# 右 (6,2)(6,6) = 2つ。
boundary = 0
for r in range(1, 8):
    if r == 2:
        continue  # (4,2)-(5,2) だけを開けておく
    boundary |= edge(C(4, r), C(5, r))
# 2026-12-10 本人の指摘: F区間は「通路」でなければならないため、
# F1=(4,2) と F2=(5,2) の横側の4辺も全て壁にする (これが無い形は
# 通路ではなく、発動しない。test_release_corridor.py で検証)。
boundary |= edge(C(4, 2), C(4, 1)) | edge(C(4, 2), C(4, 3))
boundary |= edge(C(5, 2), C(5, 1)) | edge(C(5, 2), C(5, 3))
line_wall1 = edge(C(2, 2), C(3, 2))   # 線通路上の壁
line_wall2 = edge(C(6, 6), C(5, 6))   # 線通路上の壁
other_wall = edge(C(4, 1), C(5, 1))   # 線通路でない境界の壁 (boundary に含まれる)
walls = boundary | line_wall1 | line_wall2

def P(side, col, row):
    return (C(col, row), E.mk_piece(side, 0))

# 1. 部屋が陣営で分離 (左=陣営0、右=陣営1) -> 発動する
pieces = dict([P(0, 2, 3), P(0, 3, 5), P(1, 6, 3), P(1, 6, 5)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 陣営で分離 -> 発動する', rel)
check('条件(4) 発動時、線通路の壁だけが消える',
      rel and not (nst[1] & line_wall1) and not (nst[1] & line_wall2) and (nst[1] & other_wall))
check('条件(4) 発動しても駒は変わらない', rel and nst[0] == pieces)

# 2. 陣営の左右が逆でも発動する
pieces = dict([P(1, 2, 3), P(0, 6, 3)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 陣営の左右が逆 -> 発動する', rel)

# 3. どちらかの部屋が混色 -> 発動しない
pieces = dict([P(0, 2, 3), P(1, 3, 3), P(1, 6, 3)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 左の部屋が混色 -> 発動しない', not rel)
pieces = dict([P(0, 2, 3), P(1, 6, 3), P(0, 6, 5)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 右の部屋が混色 -> 発動しない', not rel)

# 4. 片方の部屋に駒が無い -> 発動しない
pieces = dict([P(0, 2, 3), P(1, 3, 5)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 右の部屋が空 -> 発動しない', not rel)
pieces = dict([P(1, 6, 3)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 左の部屋が空 -> 発動しない', not rel)

# 5. 駒が全く無い -> 発動しない (ver.3.4 までの旧い検証テストは
#    駒なしで発動を主張していたが、条件 (4) で変わった点)
nst, rel = E.apply_release(mkstate({}, walls=walls))
check('条件(4) 駒なし -> 発動しない', not rel)

# 6. 両方の部屋が同じ陣営だけ -> 発動しない (陣営が異なることが必要)
pieces = dict([P(0, 2, 3), P(0, 6, 3)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls))
check('条件(4) 両部屋とも同じ陣営 -> 発動しない', not rel)

# 7. 生存呼吸点4つ (2+2) でも、陣営で分離していれば発動する
vents4 = VENT_MASK0 & ~(1 << C(4, 4))
pieces = dict([P(0, 2, 3), P(1, 6, 3)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls, vents=vents4))
check('条件(4) 呼吸点4つ (2+2) + 陣営分離 -> 発動する', rel)
pieces = dict([P(0, 2, 3), P(1, 3, 3), P(1, 6, 3)])
nst, rel = E.apply_release(mkstate(pieces, walls=walls, vents=vents4))
check('条件(4) 呼吸点4つ (2+2) + 左が混色 -> 発動しない', not rel)

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

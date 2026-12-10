# 《爆壁》の壁破壊が移動の形によらず一律に適用されることの要点
# テスト (2026-12-10 本人の裁定)。
# 《爆壁》とは「移動が本来は壁で止まるのを、壁を破壊する処理」で
# ある。《縦走》《横走》の能力を持つ駒が「爆」を持つ場合、2マス
# 移動の各辺について、壁があれば破壊して進める。両方の辺に壁が
# ある場合は、1回の移動で両方とも破壊して2マス先へ進める (裁定
# で確定。暫定扱いはしない)。
# 《跳走》に「爆」を載せた場合は、跳躍が爆に上書きされて消え、
# 壁を跳び越えるのではなく壁を破壊して進む (2026-12-10 本人の
# 裁定。暫定扱いではない)。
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

SRC = C(4, 4)
MID_V = C(4, 3)
FAR_V = C(4, 2)
MID_H = C(5, 4)
FAR_H = C(6, 4)
JU_V = (0, 2, (1 << E.DEF) | (1 << E.BAK), 0, 0)   # 《縦走・爆壁》
YO_B = (0, 3, (1 << E.ARM) | (1 << E.BAK), 0, 0)   # 《横走・爆壁》
JU = (0, 2, 1 << E.DEF, 0, 0)                      # 《縦走》のみ

def far_move(st, src, far):
    acts = E.legal_actions(st, 0)
    m = [a for a in acts if a[0] == src and a[1] == far and a[2] == -1]
    return m[0] if m else None

# --- 1. 縦走・爆壁: 2つ目の辺の壁だけを破壊して2マス先へ ---
w = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_V, C(2, 6): E.mk_piece(1, 0)}, w)
a = far_move(st, SRC, FAR_V)
check('縦走・爆壁 2つ目の辺の壁を越える手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('縦走・爆壁 2マス先へ進んだ', nst[0].get(FAR_V) == JU_V)
    check('縦走・爆壁 2つ目の辺の壁が破壊された', not (nst[1] & w))

# --- 2. 縦走・爆壁: 1つ目の辺の壁だけを破壊して2マス先へ ---
w = edge(SRC, MID_V)
st = mkstate({SRC: JU_V, C(2, 6): E.mk_piece(1, 0)}, w)
a = far_move(st, SRC, FAR_V)
check('縦走・爆壁 1つ目の辺の壁を越える手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('縦走・爆壁 1つ目の壁が破壊された', not (nst[1] & w))
    check('縦走・爆壁 2マス先へ進んだ (1つ目のみ)', nst[0].get(FAR_V) == JU_V)

# --- 3. 縦走・爆壁: 両方の辺に壁がある場合、両方とも破壊して
#        2マス先へ進める (2026-12-10 本人の裁定) ---
w1 = edge(SRC, MID_V)
w2 = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_V, C(2, 6): E.mk_piece(1, 0)}, w1 | w2)
a = far_move(st, SRC, FAR_V)
check('縦走・爆壁 両方の辺に壁があっても2マス先への手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('縦走・爆壁 両方の壁が破壊された', not (nst[1] & w1) and not (nst[1] & w2))
    check('縦走・爆壁 2マス先へ進んだ (両壁)', nst[0].get(FAR_V) == JU_V)

# --- 4. 横走・爆壁: 両方の辺の壁を破壊して2マス先へ ---
w1 = edge(SRC, MID_H)
w2 = edge(MID_H, FAR_H)
st = mkstate({SRC: YO_B, C(2, 6): E.mk_piece(1, 0)}, w1 | w2)
a = far_move(st, SRC, FAR_H)
check('横走・爆壁 両方の辺に壁があっても2マス先への手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('横走・爆壁 両方の壁が破壊された', not (nst[1] & w1) and not (nst[1] & w2))
    check('横走・爆壁 2マス先へ進んだ', nst[0].get(FAR_H) == YO_B)

# --- 5. 爆を持たない縦走は、2つ目の辺の壁で止まる ---
w = edge(MID_V, FAR_V)
st = mkstate({SRC: JU, C(2, 6): E.mk_piece(1, 0)}, w)
check('縦走のみ 2つ目の辺の壁で止まる', far_move(st, SRC, FAR_V) is None)

# --- 6. 跳走・爆壁 (同じ原則): 隣接の壁は破壊して進む ---
CH_B = (0, 7, (1 << E.CHO) | (1 << E.BAK), 0, 0)   # 《跳走・爆壁》
dst = C(5, 4)
w = edge(SRC, dst)
st = mkstate({SRC: CH_B, C(2, 6): E.mk_piece(1, 0)}, w)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == SRC and a[1] == dst and a[2] == -1]
check('跳走・爆壁 壁のある隣接マスへの手がある', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('跳走・爆壁 壁が破壊された', not (nst[1] & w))
    check('跳走・爆壁 移動先へ進んだ', nst[0].get(dst) == CH_B)

# --- 7. 縦走・跳走・爆壁: 2マス先へ、両方の壁を破壊して進める ---
JU_CB = (0, 2, (1 << E.DEF) | (1 << E.CHO) | (1 << E.BAK), 0, 0)
w1 = edge(SRC, MID_V)
w2 = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_CB, C(2, 6): E.mk_piece(1, 0)}, w1 | w2)
a = far_move(st, SRC, FAR_V)
check('縦走・跳走・爆壁 2マス先への手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('縦走・跳走・爆壁 両方の壁が破壊された',
          not (nst[1] & w1) and not (nst[1] & w2))

# --- 8. 跳走・爆壁: 跳躍は上書きされ、壁を壊して入る (進入ずらし
#        でも壁は残らない) ---
opp = C(5, 4)
w = edge(SRC, opp)
st = mkstate({SRC: CH_B, opp: E.mk_piece(1, 0)}, w)
acts = E.legal_actions(st, 0)
entry = [a for a in acts if a[0] == SRC and a[1] == opp and a[2] >= 0]
check('跳走・爆壁 壁の向こうの相駒への進入ずらし手がある', len(entry) > 0)
if entry:
    nst, _c, _g = E.apply_action(st, 0, entry[0])
    check('跳走・爆壁 進入で壁が破壊された (跳躍ではない)', not (nst[1] & w))
    check('跳走・爆壁 進入後に相駒のマスへ入った', nst[0].get(opp) == CH_B)

# --- 9. 跳走・爆壁: 活動不能領域でも、爆として壁を壊して進める
#        (跳躍の「活動不能領域へは移動できない」は爆に上書き) ---
corner = C(1, 1)
src2 = C(2, 1)
w_dead = edge(corner, C(2, 1)) | edge(corner, C(1, 2))
st = mkstate({src2: CH_B, C(5, 5): E.mk_piece(1, 0)}, w_dead)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == src2 and a[1] == corner and a[2] == -1]
check('跳走・爆壁 活動不能領域へも爆として進める', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('跳走・爆壁 越えた壁が破壊された', not (nst[1] & edge(corner, C(2, 1))))

# --- 10. 破壊した辺は開いた扉として扱い、その出番の壁設置で
#        作り直せる (2026-12-10 本人の裁定) ---
BAK1 = E.mk_piece(0, E.BAK)
dst = C(5, 4)
w = edge(SRC, dst)
st = mkstate({SRC: BAK1, C(2, 6): E.mk_piece(1, 0)}, w)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == SRC and a[1] == dst and a[2] == -1 and a[4] == w]
check('爆壁 壊した辺に壁を作り直す手がある (移動)', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('爆壁 作り直した壁が残る (移動)', bool(nst[1] & w))
    check('爆壁 移動先へ進んだ (作り直し)', nst[0].get(dst) == BAK1)
# 進入ずらしでも作り直せる
opp = C(5, 4)
st = mkstate({SRC: BAK1, opp: E.mk_piece(1, 0)}, w)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == SRC and a[1] == opp and a[2] >= 0 and a[4] == w]
check('爆壁 壊した辺に壁を作り直す手がある (進入)', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('爆壁 作り直した壁が残る (進入)', bool(nst[1] & w))
# 2マス移動では、目的地に接する辺 (間のマスと目的地の間) は
# 作り直せるが、出発点と間のマスの間の辺は候補に入らない
w1 = edge(SRC, MID_V)
w2 = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_V, C(2, 6): E.mk_piece(1, 0)}, w1 | w2)
acts = E.legal_actions(st, 0)
far_acts = [a for a in acts if a[0] == SRC and a[1] == FAR_V and a[2] == -1]
check('縦走・爆壁 目的地の後ろの辺は作り直せる',
      any(a[4] == w2 for a in far_acts))
check('縦走・爆壁 出発点側の辺は壁設置の候補に入らない',
      all(not (a[4] & w1) for a in far_acts))
m = [a for a in far_acts if a[4] == w2]
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('縦走・爆壁 作り直した後ろの辺が残り、もう一方は壊れたまま',
          bool(nst[1] & w2) and not (nst[1] & w1))

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

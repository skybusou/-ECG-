# 《爆壁》の壁破壊移動の単体テスト (ver.2.14 変更点、2026-12-08 本人の裁定)
# ・《爆壁》が壁を破壊して進む先のマスに駒がある場合も、移動できる
# ・向こうが自軍の駒なら合成判定 (通常の合成と同じ)
# ・向こうが相手の駒なら接敵として扱い、《爆壁》がそのマスへ入り、
#   相手の駒を通常のずらしの規則でずらす。ずらし先が無い場合は、
#   その移動自体を選べない
# 解釈として記録する点: 合成の場合も「破壊して進む先への合成」として
# 辺の壁を取り除く (与え手自体は元のマスに留まる)。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import (legal_actions, apply_action, mk_piece, _edge_bit,
                          ATK, DEF, BAK, VENT_MASK0)
import maze_engine4s as e4s

fails = []
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
    if not cond:
        fails.append(name)

def cell(r, c):
    return r * 7 + c

def state(pieces, walls=0):
    return (pieces, walls, VENT_MASK0, 0, 0, 0)

A = cell(3, 2)   # 爆壁の位置
B = cell(3, 3)   # 壁の向こう
EDGE = _edge_bit(min(A, B), max(A, B))
bak = mk_piece(0, BAK)

# --- 1. 空きマスへ: 壁を破壊して進める。適用後は壁が消えている ---
pieces = {A: bak}
acts = legal_actions(state(pieces, EDGE), 0)
mv = [a for a in acts if a[0] == A and a[1] == B and a[2] == -1]
check('break into empty cell: move exists', len(mv) > 0)
nst, _cap, _gone = apply_action(state(pieces, EDGE), 0, mv[0])
check('break into empty cell: piece moved', B in nst[0] and A not in nst[0])
check('break into empty cell: wall removed', not (nst[1] & EDGE))

# --- 2. 自軍の駒: 合成判定になり、受け手が壁破壊の性質を得る ---
pieces = {A: bak, B: mk_piece(0, ATK)}
acts = legal_actions(state(pieces, EDGE), 0)
syn = [a for a in acts if a[0] == A and a[1] == B and a[2] == -2]
check('break into own piece: synthesis exists', len(syn) > 0)
nst, _cap, _gone = apply_action(state(pieces, EDGE), 0, syn[0])
check('synthesis: receiver gained BAK bit', (nst[0][B][2] >> BAK) & 1 == 1)
check('synthesis: giver stays and is marked given', A in nst[0] and nst[0][A][3] == 1)
check('synthesis: wall removed', not (nst[1] & EDGE))

# --- 3. 相手の駒: 接敵 (進入+ずらし) として扱う ---
pieces = {A: bak, B: mk_piece(1, ATK)}
acts = legal_actions(state(pieces, EDGE), 0)
ent = [a for a in acts if a[0] == A and a[1] == B and a[2] >= 0]
check('break into opponent: entry actions exist', len(ent) > 0)
nst, _cap, _gone = apply_action(state(pieces, EDGE), 0, ent[0])
check('entry: BAK occupies the cell', nst[0].get(B, (None,))[0] == 0 and B in nst[0])
check('entry: opponent displaced', nst[0].get(B, (None,))[0] == 0)
check('entry: wall removed', not (nst[1] & EDGE))

# --- 4. ずらし先が無い相手の駒へは、その移動自体を選べない ---
walls = EDGE
for nb in (cell(2, 3), cell(4, 3), cell(3, 4)):
    walls |= _edge_bit(min(B, nb), max(B, nb))
pieces = {A: bak, B: mk_piece(1, ATK)}
acts = legal_actions(state(pieces, walls), 0)
ent = [a for a in acts if a[0] == A and a[1] == B and a[2] >= 0]
check('no displacement target: entry not generated', len(ent) == 0)

# --- 5. 《爆壁》でない駒は壁を越えられない (従来どおり) ---
pieces = {A: mk_piece(0, ATK), B: mk_piece(1, DEF)}
acts = legal_actions(state(pieces, EDGE), 0)
cross = [a for a in acts if a[0] == A and a[1] == B]
check('non-BAK piece cannot cross the wall', len(cross) == 0)

# --- 6. 壁のない辺の通常移動では壁は壊れない ---
pieces = {A: bak}
acts = legal_actions(state(pieces, 0), 0)
mv = [a for a in acts if a[0] == A and a[1] == B and a[2] == -1 and a[4] == 0]
nst, _cap, _gone = apply_action(state(pieces, 0), 0, mv[0])
check('open move: no wall change', nst[1] == 0)

# --- 7. 合成で壁破壊を得た駒も、壁を破壊して進める ---
pieces = {A: mk_piece(0, ATK), cell(3, 1): bak}
acts = legal_actions(state(pieces, 0), 0)
syn = [a for a in acts if a[1] == A and a[2] == -2]
check('setup: basic piece can receive BAK', len(syn) > 0)
nst, _c, _g = apply_action(state(pieces, 0), 0, syn[0])
enh = nst[0][A]
check('setup: receiver has ATK+BAK', (enh[2] >> ATK) & 1 == 1 and (enh[2] >> BAK) & 1 == 1)
acts2 = legal_actions((nst[0], EDGE, nst[2], 0, 0, 0), 0)
mv = [a for a in acts2 if a[0] == A and a[1] == B and a[2] == -1]
check('enhanced piece breaks walls too', len(mv) > 0)

# --- 8. 小盤面エンジンでも同じ ---
def cell_s(r, c):
    return r * e4s.C + c
As, Bs = cell_s(1, 2), cell_s(1, 3)
edge_s = e4s._edge_bit(min(As, Bs), max(As, Bs))
pieces = {As: e4s.mk_piece(0, e4s.BAK), Bs: e4s.mk_piece(1, 0)}
st = (pieces, edge_s, e4s.VENT_MASK0, 0, 0, 0)
acts = e4s.legal_actions(st, 0)
ent = [a for a in acts if a[0] == As and a[1] == Bs and a[2] >= 0]
check('small engine: entry across wall exists', len(ent) > 0)

print()
if fails:
    print('FAILURES:', fails); sys.exit(1)
print('ALL PASS')

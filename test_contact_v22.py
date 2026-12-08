# ver.2.2 接敵モデルの単体テスト (2026-12-08 本人自身の正本 ver.2.2 に基づく)
# ver.2.1 との違い: 横走・縦走の接敵は「相駒のマス自体に被さる」事だけ。
# 移動先で隣接しただけでは接敵にならない。被さった後のずらしは必須で、
# ずらし先は相駒の四方1マス (通ってきた側のマスを含む)、2マス先は不可。
# 座標は (列,行) 0-indexed、cell = 行*7+列。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import (legal_actions, apply_action, disp_targets,
                          entry_targets, move_dests, mk_piece, VENT_MASK0)
from maze_engine2 import _edge_bit

ATK, CHG, DEF, ARM, CNT, COR = range(6)
FAILED = []

def check(name, cond, extra=''):
    if cond:
        print(f'PASS {name}')
    else:
        print(f'FAIL {name} {extra}')
        FAILED.append(name)

def cell(c, r):
    return r * 7 + c

def wall_between(a, b):
    return _edge_bit(min(a, b), max(a, b))

def state(pieces, walls=0):
    return (pieces, walls, VENT_MASK0, 0, 0, 0)

def disp_targets_of(acts, opp):
    return {a[2] % 49 for a in acts if a[2] >= 0 and a[2] // 49 == opp}

# --- 1. 強打の確定図 (通常の駒のずらし、ver.2.1 から不変) ---
pieces = {cell(2, 2): mk_piece(0, ATK), cell(3, 2): mk_piece(1, DEF)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << ATK))
expect = {cell(3, 1), cell(3, 0), cell(3, 3), cell(3, 4),
          cell(4, 2), cell(5, 2), cell(1, 2), cell(0, 2)}
check('kyoda diagram targets', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

# --- 2. 八方の確定図 (通常の駒のずらし、ver.2.1 から不変) ---
pieces = {cell(2, 2): mk_piece(0, CHG), cell(3, 2): mk_piece(1, DEF)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << CHG))
expect = {cell(2, 1), cell(3, 1), cell(4, 1), cell(4, 2), cell(4, 3),
          cell(3, 3), cell(2, 3), cell(1, 2), cell(1, 1), cell(1, 3)}
check('happo diagram targets', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

# --- 3. 基本の駒 (不変) ---
pieces = {cell(2, 2): mk_piece(0, CNT), cell(3, 2): mk_piece(1, DEF)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << CNT))
expect = {cell(3, 1), cell(3, 3), cell(4, 2), cell(1, 2)}
check('basic targets', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

# --- 4. 三方壁+後ろ壁では接敵行為が出来ない (通常の駒、不変) ---
opp = cell(3, 2)
walls = (wall_between(opp, cell(3, 1)) | wall_between(opp, cell(3, 3))
         | wall_between(opp, cell(4, 2)) | wall_between(cell(2, 2), cell(1, 2)))
pieces = {cell(2, 2): mk_piece(0, CNT), opp: mk_piece(1, DEF)}
ts = disp_targets(pieces, walls, cell(2, 2), opp, 1 << CNT)
check('walled-in no targets', ts == [], f'got {ts}')
acts = legal_actions(state(pieces, walls), 0)
check('walled-in no disp actions', all(a[2] < 0 for a in acts))

# --- 5. 通常の駒のずらしの流れ (不変) ---
pieces = {cell(2, 2): mk_piece(0, CNT), cell(3, 2): mk_piece(1, DEF)}
st = state(pieces)
acts = legal_actions(st, 0)
a = (cell(2, 2), cell(3, 2), cell(3, 2) * 49 + cell(4, 2), 0, 0)
check('disp action form (dest=opp cell)', a in acts)
nst, cap, gone = apply_action(st, 0, a)
check('after disp: mover on opp cell', nst[0].get(cell(3, 2), (None,))[0] == 0)
check('after disp: opp pushed', nst[0].get(cell(4, 2), (None,))[0] == 1)
check('after disp: src vacated', cell(2, 2) not in nst[0])

# --- 6. 通常の駒は移動では接敵を作れない (不変) ---
pieces = {cell(2, 2): mk_piece(0, CNT), cell(4, 2): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
check('normal piece: no disp across gap', all(a[2] < 0 for a in acts))

# --- 7. 横走: 横2マス先へ被さってずらす (ver.2.2) ---
pieces = {cell(2, 2): mk_piece(0, ARM), cell(4, 2): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
tgts = disp_targets_of(acts, cell(4, 2))
# 通ってきた側 (間のマス (3,2)) が置き先に含まれる。通り抜け先 (2,2) は含まない
expect = {cell(4, 1), cell(3, 2), cell(5, 2), cell(4, 3)}
check('yokoso entry targets v22', tgts == expect, f'got {sorted(tgts)} expect {sorted(expect)}')
check('yokoso entry dest = opp cell',
      all(a[1] == cell(4, 2) for a in acts if a[2] >= 0))

# --- 8. 横走: 移動先で隣接しただけでは接敵にならない (ver.2.2) ---
pieces = {cell(2, 2): mk_piece(0, ARM), cell(3, 3): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
check('yokoso: adjacency after move is not contact', all(a[2] < 0 for a in acts),
      f'got {[a for a in acts if a[2] >= 0]}')
check('yokoso: plain move next to opp exists',
      any(a[2] == -1 and a[1] == cell(3, 2) for a in acts))

# --- 9. 横走: 隣接する相駒へ直接被さる (ver.2.2) ---
pieces = {cell(2, 2): mk_piece(0, ARM), cell(3, 2): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
tgts = disp_targets_of(acts, cell(3, 2))
# 通ってきた側 = 元のマス (2,2) が置き先。通り抜け先 (1,2) は置き先にならない
expect = {cell(3, 1), cell(2, 2), cell(4, 2), cell(3, 3)}
check('yokoso adjacent entry targets v22', tgts == expect,
      f'got {sorted(tgts)} expect {sorted(expect)}')

# --- 10. 縦走: 縦2マス先へ被さる (ver.2.2) ---
pieces = {cell(2, 2): mk_piece(0, DEF), cell(2, 4): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
tgts = disp_targets_of(acts, cell(2, 4))
expect = {cell(2, 3), cell(1, 4), cell(3, 4), cell(2, 5)}
check('tateso entry targets v22', tgts == expect, f'got {sorted(tgts)} expect {sorted(expect)}')

# --- 11. 進入のずらしは《強打》を持っても1マスまで (ver.2.2) ---
p = (0, DEF, (1 << DEF) | (1 << ATK), 0, 0)
pieces = {cell(2, 2): p, cell(2, 4): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
tgts = disp_targets_of(acts, cell(2, 4))
expect = {cell(2, 3), cell(1, 4), cell(3, 4), cell(2, 5)}
check('entry with ATK still 1 square', tgts == expect,
      f'got {sorted(tgts)} expect {sorted(expect)}')

# --- 12. 進入のずらしは《八方》を持つと斜めも候補 (ver.2.2) ---
p = (0, ARM, (1 << ARM) | (1 << CHG), 0, 0)
pieces = {cell(2, 2): p, cell(4, 2): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
tgts = disp_targets_of(acts, cell(4, 2))
expect = {cell(4, 1), cell(3, 2), cell(5, 2), cell(4, 3),
          cell(3, 1), cell(5, 1), cell(3, 3), cell(5, 3)}
check('entry with CHG adds diagonals', tgts == expect,
      f'got {sorted(tgts)} expect {sorted(expect)}')

# --- 13. 進入は、通ってきた側のマスが常に置き先になる ---
opp = cell(4, 2)
walls = (wall_between(opp, cell(4, 1)) | wall_between(opp, cell(4, 3))
         | wall_between(opp, cell(5, 2)))
pieces = {cell(2, 2): mk_piece(0, ARM), opp: mk_piece(1, DEF)}
acts = legal_actions(state(pieces, walls), 0)
check('entry: came-through square is a target',
      cell(3, 2) in disp_targets_of(acts, opp))

# --- 14. 先壁 (通常の駒、不変) ---
pieces = {cell(2, 2): mk_piece(0, COR), cell(3, 2): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
pre_bit = wall_between(cell(2, 2), cell(3, 2))
check('senpeki disp exists without pre', any(a[2] >= 0 and a[3] == 0 for a in acts))
check('senpeki no disp with wall between', all(
    not (a[2] >= 0 and a[3] == pre_bit) for a in acts))

# --- 15. 強打の2マス押し出しは駒で止まる (通常の駒、不変) ---
pieces = {cell(2, 2): mk_piece(0, ATK), cell(3, 2): mk_piece(1, DEF),
          cell(3, 0): mk_piece(1, CHG)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << ATK))
check('kyoda 2-step stops at piece (1 only)', cell(3, 1) in ts and cell(3, 0) not in ts)

# --- 16. 移動範囲は従来どおり ---
pieces = {cell(2, 2): mk_piece(0, ARM)}
dests = move_dests(0, pieces, cell(2, 2), 1 << ARM)
check('yokoso move range', cell(2, 4) not in dests and cell(4, 2) in dests
      and cell(2, 3) in dests and cell(2, 1) in dests)
pieces = {cell(2, 2): mk_piece(0, DEF)}
dests = move_dests(0, pieces, cell(2, 2), 1 << DEF)
check('tateso move range', cell(4, 2) not in dests and cell(2, 4) in dests
      and cell(3, 2) in dests and cell(1, 2) in dests)

# --- 17. entry_targets 単体: 八方の斜めは角の経路で塞がれる ---
after = {cell(4, 2): mk_piece(0, CHG)}
ts = set(entry_targets(after, 0, cell(4, 2), 1 << CHG))
expect = {cell(4, 1), cell(3, 2), cell(5, 2), cell(4, 3),
          cell(3, 1), cell(5, 1), cell(3, 3), cell(5, 3)}
check('entry_targets happo alone', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

print()
if FAILED:
    print(f'{len(FAILED)} FAILURES: {FAILED}')
    sys.exit(1)
print('ALL PASS')

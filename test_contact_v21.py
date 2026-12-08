# ver.2.1 接敵モデルの単体テスト (2026-12-08 本人の確定形・確定図に基づく)
# 座標は (列,行) 0-indexed、cell = 行*7+列。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import (legal_actions, apply_action, disp_targets,
                          move_dests, mk_piece, VENT_MASK0)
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

# --- 1. 強打の確定図: 自 (2,2), 相 (3,2) ---
pieces = {cell(2, 2): mk_piece(0, ATK), cell(3, 2): mk_piece(1, DEF)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << ATK))
expect = {cell(3, 1), cell(3, 0), cell(3, 3), cell(3, 4),
          cell(4, 2), cell(5, 2), cell(1, 2), cell(0, 2)}
check('kyoda diagram targets', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

# --- 2. 八方の確定図: 自 (2,2), 相 (3,2) ---
pieces = {cell(2, 2): mk_piece(0, CHG), cell(3, 2): mk_piece(1, DEF)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << CHG))
expect = {cell(2, 1), cell(3, 1), cell(4, 1), cell(4, 2), cell(4, 3),
          cell(3, 3), cell(2, 3), cell(1, 2), cell(1, 1), cell(1, 3)}
check('happo diagram targets', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

# --- 3. 基本の駒: 四方1マス + 通り抜け ---
pieces = {cell(2, 2): mk_piece(0, CNT), cell(3, 2): mk_piece(1, DEF)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << CNT))
expect = {cell(3, 1), cell(3, 3), cell(4, 2), cell(1, 2)}
check('basic targets', ts == expect, f'got {sorted(ts)} expect {sorted(expect)}')

# --- 4. 三方壁+後ろ壁では接敵行為が出来ない ---
opp = cell(3, 2)
walls = (wall_between(opp, cell(3, 1)) | wall_between(opp, cell(3, 3))
         | wall_between(opp, cell(4, 2)) | wall_between(cell(2, 2), cell(1, 2)))
pieces = {cell(2, 2): mk_piece(0, CNT), opp: mk_piece(1, DEF)}
ts = disp_targets(pieces, walls, cell(2, 2), opp, 1 << CNT)
check('walled-in no targets', ts == [], f'got {ts}')
st = state(pieces, walls)
acts = legal_actions(st, 0)
check('walled-in no disp actions', all(a[2] < 0 for a in acts),
      f'got {[a for a in acts if a[2] >= 0]}')

# --- 5. 通常の駒のずらしの流れ: 自駒は相駒のあったマスへ ---
pieces = {cell(2, 2): mk_piece(0, CNT), cell(3, 2): mk_piece(1, DEF)}
st = state(pieces)
acts = legal_actions(st, 0)
disp_acts = [a for a in acts if a[2] >= 0]
check('normal piece has disp actions', len(disp_acts) > 0)
a = (cell(2, 2), cell(3, 2), cell(3, 2) * 49 + cell(4, 2), 0, 0)
check('disp action form (dest=opp cell)', a in acts, f'acts sample {disp_acts[:3]}')
nst, cap, gone = apply_action(st, 0, a)
check('after disp: mover on opp cell', nst[0].get(cell(3, 2), (None,))[0] == 0
      and nst[0][cell(3, 2)][1] == CNT)
check('after disp: opp pushed', nst[0].get(cell(4, 2), (None,))[0] == 1)
check('after disp: src vacated', cell(2, 2) not in nst[0])

# --- 6. 通常の駒は移動では接敵を作れない ---
pieces = {cell(2, 2): mk_piece(0, CNT), cell(4, 2): mk_piece(1, DEF)}
st = state(pieces)
acts = legal_actions(st, 0)
check('normal piece: no disp across gap', all(a[2] < 0 for a in acts))

# --- 7. 横走: 相駒のマスへ進入してずらせる ---
pieces = {cell(2, 2): mk_piece(0, ARM), cell(4, 2): mk_piece(1, DEF)}
st = state(pieces)
acts = legal_actions(st, 0)
disp_acts = [a for a in acts if a[2] >= 0]
check('yokoso entry disp actions exist', len(disp_acts) > 0)
check('yokoso disp dest = opp cell', all(a[1] == cell(4, 2) for a in disp_acts))
tgts = {a[2] % 49 for a in disp_acts}
expect = {cell(4, 1), cell(4, 3), cell(5, 2), cell(2, 2)}
check('yokoso entry targets', tgts == expect, f'got {sorted(tgts)} expect {sorted(expect)}')
# 横走は縦に2マス先の相駒のマスへは直接入れないが、縦1マス動いて
# 隣接すれば、その移動先からずらせる (ver.2.1: 移動先での接敵)
pieces = {cell(2, 2): mk_piece(0, ARM), cell(2, 4): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
check('yokoso vertical-2: no direct move into opp cell',
      cell(2, 4) not in move_dests(0, pieces, cell(2, 2), 1 << ARM))
check('yokoso vertical-2: disp via adjacent move exists',
      any(a[2] >= 0 and a[2] // 49 == cell(2, 4) for a in acts))
# 横走は真下の相駒 (隣接) はずらせる
pieces = {cell(2, 2): mk_piece(0, ARM), cell(2, 3): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
check('yokoso adjacent opp disp exists', any(a[2] >= 0 for a in acts))

# --- 8. 縦走: 縦2マス先の相駒へ進入 ---
pieces = {cell(2, 2): mk_piece(0, DEF), cell(2, 4): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
disp_acts = [a for a in acts if a[2] >= 0]
tgts = {a[2] % 49 for a in disp_acts}
expect = {cell(2, 2), cell(1, 4), cell(3, 4), cell(2, 5)}
check('tateso entry targets', tgts == expect, f'got {sorted(tgts)} expect {sorted(expect)}')
check('tateso disp dest = opp cell', all(a[1] == cell(2, 4) for a in disp_acts))
# 縦走は横に2マス先の相駒のマスへは直接入れないが、横1マス動いて
# 隣接すれば、その移動先からずらせる
pieces = {cell(2, 2): mk_piece(0, DEF), cell(4, 2): mk_piece(1, DEF)}
acts = legal_actions(state(pieces), 0)
check('tateso horizontal-2: no direct move into opp cell',
      cell(4, 2) not in move_dests(0, pieces, cell(2, 2), 1 << DEF))
check('tateso horizontal-2: disp via adjacent move exists',
      any(a[2] >= 0 and a[2] // 49 == cell(4, 2) for a in acts))

# --- 9. 先壁: 自駒と相駒の間に先壁を置くと接敵しない ---
pieces = {cell(2, 2): mk_piece(0, COR), cell(3, 2): mk_piece(1, DEF)}
st = state(pieces)
acts = legal_actions(st, 0)
pre_bit = wall_between(cell(2, 2), cell(3, 2))
check('senpeki disp exists without pre', any(a[2] >= 0 and a[3] == 0 for a in acts))
check('senpeki no disp with wall between', all(
    not (a[2] >= 0 and a[3] == pre_bit) for a in acts))

# --- 10. 強打の2マス押し出しは駒で止まる ---
pieces = {cell(2, 2): mk_piece(0, ATK), cell(3, 2): mk_piece(1, DEF),
          cell(3, 0): mk_piece(1, CHG)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << ATK))
check('kyoda 2-step stops at piece (1 only)', cell(3, 1) in ts and cell(3, 0) not in ts)
pieces = {cell(2, 2): mk_piece(0, ATK), cell(3, 2): mk_piece(1, DEF),
          cell(3, 1): mk_piece(1, CHG)}
ts = set(disp_targets(pieces, 0, cell(2, 2), cell(3, 2), 1 << ATK))
check('kyoda blocked at 1 step', cell(3, 1) not in ts and cell(3, 0) not in ts)

# --- 11. ずらし先が無い相駒には接敵できない (隣接進入の形) ---
opp = cell(3, 2)
walls = (wall_between(opp, cell(3, 1)) | wall_between(opp, cell(3, 3))
         | wall_between(opp, cell(4, 2)) | wall_between(cell(2, 2), cell(1, 2)))
pieces = {cell(2, 2): mk_piece(0, ARM), opp: mk_piece(1, DEF)}
acts = legal_actions(state(pieces, walls), 0)
check('no contact when opp cannot be displaced', all(a[2] < 0 for a in acts))
check('plain moves still exist', any(a[2] == -1 for a in acts))
# 対照: 後ろが開いていれば、2マス先の進入でも通り抜け先 (元のマス)
# へのずらしで接敵できる
opp = cell(4, 2)
walls = (wall_between(opp, cell(4, 1)) | wall_between(opp, cell(4, 3))
         | wall_between(opp, cell(5, 2)))
pieces = {cell(2, 2): mk_piece(0, ARM), opp: mk_piece(1, DEF)}
acts = legal_actions(state(pieces, walls), 0)
check('entry with pass-through to vacated start exists',
      any(a[2] >= 0 and a[2] % 49 == cell(2, 2) for a in acts))

# --- 12. 移動範囲は従来どおり (横走は縦2マスへ動けない) ---
pieces = {cell(2, 2): mk_piece(0, ARM)}
dests = move_dests(0, pieces, cell(2, 2), 1 << ARM)
check('yokoso move range', cell(2, 4) not in dests and cell(4, 2) in dests
      and cell(2, 3) in dests and cell(2, 1) in dests)
pieces = {cell(2, 2): mk_piece(0, DEF)}
dests = move_dests(0, pieces, cell(2, 2), 1 << DEF)
check('tateso move range', cell(4, 2) not in dests and cell(2, 4) in dests
      and cell(3, 2) in dests and cell(1, 2) in dests)

print()
if FAILED:
    print(f'{len(FAILED)} FAILURES: {FAILED}')
    sys.exit(1)
print('ALL PASS')

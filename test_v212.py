# ver.2.12 の単体テスト (2026-12-08 本人自身の正本 ver.2.12 に基づく)
# ・同時到達の裁定 (第8節): 双方が同一の処理で4点以上なら得点の多い方の
#   勝ち、同点なら手番を実行した陣営の負け
# ・初期配置 (第4節): 自軍同士4歩以上、敵と隣接なら間の扉に壁、敵との
#   最短経路が2歩なら全ての最短経路の2本の扉に壁、駒の健全性
# ・反則の仮判定 (第8節1): 孤立した呼吸点の消滅を反復した最終状態での
#   判定が、エンジンの一括判定と一致すること
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import (winner, new_state, components, is_foul_walls,
                          mk_piece, MANH, NB, VENT_CELLS, VENT_MASK0, _edge_bit)
import maze_engine4s as e4s

fails = []
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
    if not cond:
        fails.append(name)

# --- 同時到達の裁定 ---
pieces = {0: mk_piece(0, 0), 10: mk_piece(1, 0)}
check('both>=4, mover has more', winner(pieces, 5, 4, 0) == 0)
check('both>=4, opponent has more', winner(pieces, 4, 5, 0) == 1)
check('both>=4, tie -> mover loses (mover=0)', winner(pieces, 4, 4, 0) == 1)
check('both>=4, tie -> mover loses (mover=1)', winner(pieces, 4, 4, 1) == 0)
check('single side >=4', winner(pieces, 4, 3, 1) == 0)
check('no winner yet', winner(pieces, 3, 3, 0) is None)
check('annihilation still wins', winner({0: mk_piece(0, 0)}, 0, 0, 1) == 0)
# 小盤面エンジンも同じ裁定
pieces_s = {0: e4s.mk_piece(0, 0), 5: e4s.mk_piece(1, 0)}
check('small: both>=4 tie -> mover loses', e4s.winner(pieces_s, 4, 4, 0) == 1)
check('small: both>=4 more wins', e4s.winner(pieces_s, 6, 4, 1) == 0)

# --- 初期配置の性質 (7x7) ---
rng = random.Random(20261215)
bad_sep = bad_wall = bad_health = 0
for _ in range(30):
    pieces, walls, _vm, _t0, _t1, _turn = new_state(rng)
    cells = list(pieces)
    for i, a in enumerate(cells):
        for b in cells[i + 1:]:
            d = MANH[a][b]
            if pieces[a][0] == pieces[b][0]:
                if d < 4:
                    bad_sep += 1
            else:
                bit = _edge_bit(min(a, b), max(a, b))
                if d == 1 and not (walls & bit):
                    bad_wall += 1
                if d == 2:
                    for m, _bt in NB[a]:
                        if MANH[m][b] == 1:
                            if not (walls & _edge_bit(min(a, m), max(a, m))):
                                bad_wall += 1
                            if not (walls & _edge_bit(min(m, b), max(m, b))):
                                bad_wall += 1
    comp, _sz, vc = components(walls, VENT_MASK0)
    for cell in pieces:
        has_open = any(not (walls & bit) for _n, bit in NB[cell])
        if not has_open or vc[comp[cell]] == 0:
            bad_health += 1
check('placement: own pieces >=4 steps apart', bad_sep == 0, f'bad={bad_sep}')
check('placement: enemy adjacency & 2-step paths walled', bad_wall == 0, f'bad={bad_wall}')
check('placement: every piece healthy (open door, vent in region)', bad_health == 0, f'bad={bad_health}')

# --- 初期配置の性質 (4x7 小盤面も同じ間隔) ---
rng = random.Random(7)
bad_sep = 0
for _ in range(30):
    pieces, walls, _vm, _t0, _t1, _turn = e4s.new_state3(rng)
    cells = list(pieces)
    for i, a in enumerate(cells):
        for b in cells[i + 1:]:
            if pieces[a][0] == pieces[b][0] and e4s.MANH[a][b] < 4:
                bad_sep += 1
check('small placement: own pieces >=4 steps apart', bad_sep == 0, f'bad={bad_sep}')

# --- 反則の仮判定: 反復消滅の最終状態との一致 ---
def iterated_foul(walls, mask):
    while True:
        comp, _sz, vc = components(walls, mask)
        new_mask = mask
        for v in VENT_CELLS:
            if (mask >> v) & 1 and vc[comp[v]] < 2:
                new_mask &= ~(1 << v)
        if new_mask == mask:
            return mask == 0
        mask = new_mask

rng = random.Random(99)
mismatch = 0
for _ in range(400):
    walls = 0
    for a in range(49):
        for nb, bit in NB[a]:
            if nb > a and rng.random() < 0.18:
                walls |= bit
    if is_foul_walls(walls, VENT_MASK0) != iterated_foul(walls, VENT_MASK0):
        mismatch += 1
check('foul: one-pass equals iterated extinction (400 random boards)', mismatch == 0,
      f'mismatch={mismatch}')

print()
if fails:
    print('FAILURES:', fails); sys.exit(1)
print('ALL PASS')

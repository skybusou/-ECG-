# ver.3.1 計測エンジン (maze_engine5) の検証テスト (2026-12-09)
# 正本: ~/workspace/user/千響札×迷宮-ver3.1-2026-12-09.txt
# 座標は正本の (列,行) 1始まり表記。cell = (行-1)*7 + (列-1)。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
import maze_engine5 as E
import maze_engine4 as E4
from maze_engine2 import _edge_bit, VENT_CELLS, VENT_MASK0

def C(col, row):  # 正本表記 (列,行) -> cell
    return (row - 1) * 7 + (col - 1)

def edge(a, b):
    return _edge_bit(min(a, b), max(a, b))

def mkstate(pieces, walls=0, vents=VENT_MASK0):
    return (pieces, walls, vents, 0, 0, 0)

def disp_actions(acts, src):
    out = {}
    for a in acts:
        if a[0] == src and a[2] >= 0:
            opp, t = divmod(a[2], 49)
            out.setdefault(opp, set()).add(t)
    return out

def plain_dests(acts, src):
    return {a[1] for a in acts if a[0] == src and a[2] == -1}

fails = []
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond:
        fails.append(name)

# ---------- 例1: 通常の駒 (隣接) ----------
# 自駒 (4,4), 相手 (5,4)。P=(4,4), B=(5,4)。
P, B = C(4, 4), C(5, 4)
expect_normal = {C(6, 4), C(5, 3), C(5, 5), C(3, 4)}
expect_atk = expect_normal | {C(7, 4), C(5, 2), C(5, 6), C(2, 4)}
for base, expect, label in ((4, expect_normal, '通常(双壁)'), (0, expect_atk, '強打')):
    pieces = {P: E.mk_piece(0, base), B: E.mk_piece(1, 0)}
    acts = E.legal_actions(mkstate(pieces), 0)
    got = disp_actions(acts, P).get(B, set())
    check(f'例1 {label} のずらし先', got == expect, f'got={sorted(got)} expect={sorted(expect)}')
    check(f'例1 {label} Pには置けない', P not in got)

# ---------- 例2: 横走が横2マス先の相手に接敵 ----------
# 横走 (3,4), (4,4) 空き, 相手 (5,4)。P=(4,4) になる。
Y, MID, B2 = C(3, 4), C(4, 4), C(5, 4)
pieces = {Y: E.mk_piece(0, 3), B2: E.mk_piece(1, 0)}
acts = E.legal_actions(mkstate(pieces), 0)
got = disp_actions(acts, Y).get(B2, set())
expect2 = {C(6, 4), C(5, 3), C(5, 5), C(3, 4)}
check('例2 接近のずらし先', got == expect2, f'got={sorted(got)} expect={sorted(expect2)}')
check('例2 R1=(3,4) は元の位置だからではなくR1として含む', C(3, 4) in got)
check('例2 間のマスへの単独移動もある (2026-12-09 裁定: 接敵しない単なる1マス移動は可能)', MID in plain_dests(acts, Y))
# 適用後: 自駒は B (5,4)、相手は ずらし先へ
a = next(a for a in acts if a[0] == Y and a[2] == B2 * 49 + C(6, 4) and a[3] == 0 and a[4] == 0)
nst, cap, gone = E.apply_action(mkstate(pieces), 0, a)
check('例2 適用後の自駒位置', nst[0].get(B2, (None,))[0] == 0 and Y not in nst[0] and MID not in nst[0])
check('例2 適用後の相手位置', nst[0].get(C(6, 4), (None,))[0] == 1)
# 間の辺 (4,4)-(5,4) に壁がある場合は接敵できず、1マス移動だけが成立
w = edge(MID, B2)
acts = E.legal_actions(mkstate(pieces, walls=w), 0)
check('例2 辺に壁: 接近はずしは無い', B2 not in disp_actions(acts, Y))
check('例2 辺に壁: 間のマスへの1マス移動はある', MID in plain_dests(acts, Y))
# 横走が最初から隣接している場合は通常の駒と同じ (ずらしは任意)
pieces = {MID: E.mk_piece(0, 3), B2: E.mk_piece(1, 0)}
acts = E.legal_actions(mkstate(pieces), 0)
got = disp_actions(acts, MID).get(B2, set())
check('例2変形 隣接した横走のずらし先', got == expect2, f'got={sorted(got)}')
check('例2変形 隣接した横走は待機も選べる (ずらし任意)', MID in plain_dests(acts, MID))

# ---------- 八方: 後ろ側は両方とも置き先 (2026-12-09 裁定) ----------
pieces = {P: E.mk_piece(0, 1), B: E.mk_piece(1, 0)}
acts = E.legal_actions(mkstate(pieces), 0)
got = disp_actions(acts, P).get(B, set())
expect_happo = {C(6, 4), C(5, 3), C(5, 5),          # 前・左・右
                C(6, 3), C(6, 5),                  # Bの前斜め
                C(4, 3), C(4, 5),                  # Bの斜め後ろ
                C(3, 4),                           # R1
                C(3, 3), C(3, 5)}                  # R1の左右
check('八方 後ろ側の両方を含む10か所', got == expect_happo, f'got={sorted(got)} expect={sorted(expect_happo)}')
# R1を通る経路の壁判定: P-R1 の辺に壁 -> R1の左右は (別経路が開いていても) 置けない
w = edge(P, C(3, 4))
acts = E.legal_actions(mkstate(pieces, walls=w), 0)
got = disp_actions(acts, P).get(B, set())
check('八方 P-R1壁: R1の左右は置けない', C(3, 3) not in got and C(3, 5) not in got, f'got={sorted(got)}')
check('八方 P-R1壁: R1自体も置けない', C(3, 4) not in got)
check('八方 P-R1壁: Bの斜め後ろは残る', C(4, 3) in got and C(4, 5) in got)
# R1-横 の辺に壁 -> その側だけ置けない
w = edge(C(3, 4), C(3, 3))
acts = E.legal_actions(mkstate(pieces, walls=w), 0)
got = disp_actions(acts, P).get(B, set())
check('八方 R1-左壁: 左だけ置けない', C(3, 3) not in got and C(3, 5) in got and C(3, 4) in got, f'got={sorted(got)}')

# ---------- 爆壁: P=爆壁の現在地で通常のずらし ----------
BAK = 6
w = edge(P, B)
pieces = {P: (0, BAK, 1 << BAK, 0, 0), B: E.mk_piece(1, 0)}
acts = E.legal_actions(mkstate(pieces, walls=w), 0)
got = disp_actions(acts, P).get(B, set())
check('爆壁 壁越し接敵のずらし先 (P基準)', got == expect_normal, f'got={sorted(got)} expect={sorted(expect_normal)}')
a = next(a for a in acts if a[0] == P and a[2] == B * 49 + C(6, 4) and a[3] == 0 and a[4] == 0)
nst, cap, gone = E.apply_action(mkstate(pieces, walls=w), 0, a)
check('爆壁 適用後に壁が破壊されている', not (nst[1] & w))
check('爆壁 適用後の位置', nst[0].get(B, (None,))[0] == 0 and nst[0].get(C(6, 4), (None,))[0] == 1)
# 爆壁: 壁の向こうの自軍駒への合成 (辺の壁を取り除き、与え手は留まる)
pieces = {P: (0, BAK, 1 << BAK, 0, 0), B: E.mk_piece(0, 4)}
acts = E.legal_actions(mkstate(pieces, walls=w), 0)
synth = [a for a in acts if a[0] == P and a[1] == B and a[2] == -2]
check('爆壁 壁越し合成の手がある', len(synth) > 0)
if synth:
    nst, cap, gone = E.apply_action(mkstate(pieces, walls=w), 0, synth[0])
    check('爆壁 合成で壁が取り除かれる', not (nst[1] & w))
    check('爆壁 合成で与え手は留まる', nst[0].get(P, (None,))[0] == 0)
# 爆壁: 壁の向こうの空きマスへの移動
pieces = {P: (0, BAK, 1 << BAK, 0, 0)}
acts = E.legal_actions(mkstate(pieces, walls=w), 0)
check('爆壁 壁越しの空きマスへ移動できる', B in plain_dests(acts, P))

# ---------- 硬直解消 ----------
# 盤を左右に分け、唯一の接続を線通路上の扉 (4,2)-(5,2) とする。
# 左: 呼吸点 (2,2)(2,6)(4,4) = 3つ、右: (6,2)(6,6) = 2つ (正本 第2部 7. 例の形)
boundary = 0
for r in range(1, 8):
    if r == 2:
        continue  # (4,2)-(5,2) だけを開けておく
    boundary |= edge(C(4, r), C(5, r))
# 2026-12-10 本人の指摘: F区間は「通路」でなければならないため、
# F1=(4,2) と F2=(5,2) の横側の4辺も全て壁にする。
boundary |= edge(C(4, 2), C(4, 1)) | edge(C(4, 2), C(4, 3))
boundary |= edge(C(5, 2), C(5, 1)) | edge(C(5, 2), C(5, 3))
line_wall1 = edge(C(2, 2), C(3, 2))   # 線通路上の壁
line_wall2 = edge(C(6, 6), C(5, 6))   # 線通路上の壁
other_wall = edge(C(4, 1), C(5, 1))   # 線通路でない境界の壁 (boundary に含まれる)
walls = boundary | line_wall1 | line_wall2
# ver.3.5 の条件 (4): 部屋が両陣営で別れていることも必要になった
# ため、左の部屋 (列1〜4) に陣営0、右の部屋 (列5〜7) に陣営1の駒を
# 置く。駒が無い盤面では条件 (4) により発動しない (test_v35_release.py)。
pieces_rel = {C(2, 3): E.mk_piece(0, 0), C(6, 3): E.mk_piece(1, 0)}
st = mkstate(pieces_rel, walls=walls)
nst, rel = E.apply_release(st)
check('硬直解消 発動する (5呼吸点, 3+2, F区間のみ, 条件(4) 陣営分離)', rel)
check('硬直解消 線通路の壁だけが消える', rel and not (nst[1] & line_wall1) and not (nst[1] & line_wall2) and (nst[1] & other_wall))
# 橋が無ければ (開けた盤面では) 発動しない
st = mkstate({}, walls=0)
nst, rel = E.apply_release(st)
check('硬直解消 橋なし -> 発動しない', not rel)
# 注: 分け方が成立する局面では、線通路の壁が少なくとも1枚は必ず
# 存在する (輪の形の線通路を分けるには、その扉を塞ぐ必要があるため)。
# 「線通路上に壁が1枚も無い場合は発動しない」という正本の条項は、
# その場合でも発動しない事を apply_release が守る形で実装してある。
# 生存呼吸点が3つでは発動しない (条件 (4) を満たす駒配置でも、
# 発動しない理由が呼吸点の数だけになるように駒を置く)
vents3 = VENT_MASK0 & ~(1 << C(4, 4)) & ~(1 << C(6, 6))
st = mkstate(pieces_rel, walls=walls, vents=vents3)
nst, rel = E.apply_release(st)
check('硬直解消 呼吸点3つ -> 発動しない', not rel)
# 分け方が 1+4 になる橋だけでは発動しない: (2,2) の辺を1本だけ
# 残して塞ぎ、盤の他は開けておく。その橋を切ると (2,2) 側は
# 呼吸点1つだけになる。線通路の壁 (line_wall2) は置いてあるため、
# 発動しない理由は分け方だけになる。
w2 = line_wall2 | edge(C(2, 2), C(2, 3)) | edge(C(2, 2), C(1, 2)) | edge(C(2, 2), C(2, 1))
# 条件 (4) は満たす駒配置にする ((2,2) の部屋に陣営0、他方に陣営1)。
# これで発動しない理由は分け方 (1+4) だけになる。
pieces_14 = {C(2, 2): E.mk_piece(0, 0), C(6, 3): E.mk_piece(1, 0)}
st = mkstate(pieces_14, walls=w2)
nst, rel = E.apply_release(st)
check('硬直解消 1+4の橋のみ -> 発動しない', not rel, f'rel={rel}')

# ---------- 差分回帰: 白駒・爆壁・八方を含まない局面では engine4 と一致 ----------
rng = random.Random(20261209)
diff_games = 0
mismatch = 0
for g in range(60):
    st = E4.new_state(random.Random(1000 + g))
    side = 0
    for ply in range(120):
        pieces = st[0]
        mover_pieces = [p for p in pieces.values() if p[0] == side]
        if any(((p[2] >> 1) & 1) or ((p[2] >> 2) & 1) or ((p[2] >> 3) & 1) or ((p[2] >> 6) & 1) for p in mover_pieces):
            break  # 白・八方・爆壁を持つ側の手番は比較対象外
        a4 = set(E4.legal_actions(st, side))
        a5 = set(E.legal_actions(st, side))
        if a4 != a5:
            mismatch += 1
            if mismatch <= 2:
                print('  diff at game', g, 'ply', ply, 'only4:', sorted(a4 - a5)[:3], 'only5:', sorted(a5 - a4)[:3])
            break
        acts = E4.legal_actions(st, side)
        if not acts:
            break
        a = rng.choice(acts)
        st, cap, gone = E4.apply_action(st, side, a)
        if st[2] == 0 or E4.winner(st[0], st[3], st[4], side) is not None or E4.separation_result(st, side):
            break
        side = 1 - side
    diff_games += 1
check('差分回帰 (対象外能力なしの手番で engine4 と完全一致)', mismatch == 0, f'games={diff_games} mismatch={mismatch}')

# ---------- ランダム対局スモーク (engine5 単独) ----------
rng = random.Random(777)
err = 0
for g in range(120):
    st = E.new_state(random.Random(5000 + g))
    side = 0
    for ply in range(800):
        acts = E.legal_actions(st, side)
        if not acts:
            break
        a = rng.choice(acts)
        n0 = len(st[0])
        st2, cap, gone = E.apply_action(st, side, a)
        if len(st2[0]) + sum(1 for _ in cap) != n0 and len(cap) == 0 and len(st2[0]) != n0:
            err += 1
            break
        # 勝敗が決まらなければ⑦硬直解消
        if st2[2] != 0 and E.winner(st2[0], st2[3], st2[4], side) is None \
           and E.separation_result(st2, side) is None and E.blockade_result(st2) is None:
            st2, rel = E.apply_release(st2)
        st = st2
        if st[2] == 0 or E.winner(st[0], st[3], st[4], side) is not None:
            break
        side = 1 - side
check('ランダム対局スモーク 120局 (例外・不整合なし)', err == 0)

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

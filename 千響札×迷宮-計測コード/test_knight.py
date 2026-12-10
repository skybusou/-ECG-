# 《跳走》の桂馬 (ナイト) の動きの要点テスト (2026-12-10 本人の
# 裁定による最終設計)。
# 桂馬の動き (縦2マス・横1マス、または横2マス・縦1マスのL字、
# 8方向) は、壁の跳び越えと並ぶ《跳走》の移動手段である。
# ※ 2026-12-10 の追加裁定 (ver.3.14) で、基本の跳走は四方1マス
# 移動と隣接した相手への接敵ができなくなり、移動は桂馬だけに
# なった。このファイルの桂馬の確認は、その裁定の後もそのまま
# 成り立つ (基本の跳走の移動手段として桂馬が残るため)。
# 途中の壁や駒に関係なく跳ぶ。着地の判定は跳び越えと同じ扱い
# (移動先に相手の駒がいれば通常のずらし。ただし壁がある方向には
# 相手の駒を移動できない。自軍の駒なら通常の合成判定。活動不能
# 領域へは移動できない)。合成で「跳」の性質を得た駒も、跳び越え
# と桂馬の動きの両方ができる。
# 爆との関係は移動の形で分かれる: 縦横の移動では爆が壁を破壊
# する (跳び越えは上書きされて消える) が、桂馬の動きでは爆を
# 持っていても壁を破壊しない。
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
KNIGHT_TARGETS = [C(3, 2), C(5, 2), C(6, 3), C(6, 5),
                  C(5, 6), C(3, 6), C(2, 5), C(2, 3)]

# --- 1. 桂馬の8方向へ移動できる ---
st = mkstate({SRC: E.mk_piece(0, E.CHO), C(7, 7): E.mk_piece(1, 0)})
acts = E.legal_actions(st, 0)
for t in KNIGHT_TARGETS:
    check(f'桂馬の移動先 ({t}) への手がある',
          bool([a for a in acts if a[0] == SRC and a[1] == t and a[2] == -1]))

# --- 2. 途中の壁や駒に関係なく跳ぶ ---
w = 0
for nb, bit in E.NB[SRC]:
    w |= bit  # 四方の辺全てに壁
pieces = {SRC: E.mk_piece(0, E.CHO)}
for nb, _bit in E.NB[SRC]:
    pieces[nb] = E.mk_piece(1, 0)  # 隣接マスは相手の駒で埋める
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
t = C(6, 5)
check('桂馬 周囲が壁と駒でも跳べる',
      bool([a for a in acts if a[0] == SRC and a[1] == t and a[2] == -1]))

# --- 3. 跳の性質を持たない駒に桂馬の手はない ---
st = mkstate({SRC: E.mk_piece(0, 0), C(7, 7): E.mk_piece(1, 0)})
acts = E.legal_actions(st, 0)
check('通常駒 桂馬の手はない',
      not [a for a in acts if a[0] == SRC and a[1] in KNIGHT_TARGETS])

# --- 4. 桂馬の着地: 相手の駒を通常のずらしでずらせる ---
land = C(6, 5)
pieces = {SRC: E.mk_piece(0, E.CHO), land: E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
entry = [a for a in acts if a[0] == SRC and a[1] == land and a[2] >= 0]
check('桂馬 着地の進入ずらし手がある', len(entry) > 0)
if entry:
    nst, _c, _g = E.apply_action(st, 0, entry[0])
    check('桂馬 着地後に跳走が着地先にいる', nst[0].get(land, (None,))[1] == E.CHO)
    check('桂馬 相手の駒がずらされた', land not in
          [c for c, p in nst[0].items() if p[0] == 1] or
          nst[0].get(land, (0,))[0] == 0)

# --- 5. 桂馬の着地: 自軍の駒なら通常の合成判定 ---
recv = C(5, 6)
pieces = {SRC: E.mk_piece(0, E.CHO), recv: E.mk_piece(0, 0),
          C(7, 7): E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
synth = [a for a in acts if a[0] == SRC and a[1] == recv and a[2] == -2]
check('桂馬 着地の合成手がある', len(synth) > 0)
if synth:
    nst, _c, _g = E.apply_action(st, 0, synth[0])
    check('桂馬 合成で受け手が「跳」の性質を得る',
          bool(nst[0][recv][2] & (1 << E.CHO)))

# --- 6. 桂馬でも活動不能領域へは移動できない ---
corner = C(1, 1)
src2 = C(2, 3)  # 桂馬の関係: (列-1, 行-2)
w_dead = edge(corner, C(2, 1)) | edge(corner, C(1, 2))
pieces = {src2: E.mk_piece(0, E.CHO), C(6, 6): E.mk_piece(1, 0)}
st = mkstate(pieces, w_dead)
acts = E.legal_actions(st, 0)
check('桂馬 活動不能領域へは跳べない',
      not [a for a in acts if a[0] == src2 and a[1] == corner])

# --- 7. 合成で「跳」を得た駒も桂馬の動きができる ---
comp_piece = (0, 0, (1 << E.ATK) | (1 << E.CHO), 0, 0)  # 《強打・跳走》
st = mkstate({SRC: comp_piece, C(7, 7): E.mk_piece(1, 0)})
acts = E.legal_actions(st, 0)
check('合成駒 (強打・跳走) も桂馬で跳べる',
      bool([a for a in acts if a[0] == SRC and a[1] == C(6, 5) and a[2] == -1]))

# --- 8. 本人の例示: 《縦走・跳・爆》の複合駒 ---
# 縦走の移動範囲 (縦1〜2マスと横1マス) の移動では壁が破壊され、
# 桂馬の動きでは壁は破壊されない。
JU_CB = (0, 2, (1 << E.DEF) | (1 << E.CHO) | (1 << E.BAK), 0, 0)
MID_V = C(4, 3)
FAR_V = C(4, 2)
w1 = edge(SRC, MID_V)
w2 = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_CB, C(2, 6): E.mk_piece(1, 0)}, w1 | w2)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == SRC and a[1] == FAR_V and a[2] == -1]
check('例示 縦2マス先への手がある', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('例示 縦2マス移動で間の辺と先の辺の壁が両方壊れる',
          not (nst[1] & w1) and not (nst[1] & w2))
# 桂馬の着地先との間の壁は残る
kt = C(6, 5)
w_side = edge(SRC, C(5, 4)) | edge(SRC, C(4, 3))
st = mkstate({SRC: JU_CB, C(2, 6): E.mk_piece(1, 0)}, w_side)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == SRC and a[1] == kt and a[2] == -1]
check('例示 桂馬の手がある', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('例示 桂馬の動きでは壁が残る',
          (nst[1] & w_side) == w_side)
    check('例示 桂馬で着地先へ進んだ', nst[0].get(kt) == JU_CB)
# 横1マスの移動でも壁は破壊される
dst_h = C(5, 4)
wh = edge(SRC, dst_h)
st = mkstate({SRC: JU_CB, C(2, 6): E.mk_piece(1, 0)}, wh)
acts = E.legal_actions(st, 0)
m = [a for a in acts if a[0] == SRC and a[1] == dst_h and a[2] == -1]
check('例示 横1マスの手がある', len(m) > 0)
if m:
    nst, _c, _g = E.apply_action(st, 0, m[0])
    check('例示 横1マスの移動で壁が破壊される', not (nst[1] & wh))

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

# 基本の跳走 (「跳」の性質だけを持つ駒) の弱体化 (2026-12-10 本人の
# 裁定、ver.3.14) の要点テスト。
# ・四方への1マス移動はできない。移動は桂馬の動きだけ。
# ・隣接した相手の駒への接敵 (ずらし) はできない。1マス先の味方にも
#   相手にも何もできない。
# ・ずらしの仕組み自体は従来どおり。桂馬の着地で相手の駒をずらす
#   場合のずらし先も従来どおり。ただし、ずらし先 (壁がなく駒もない
#   場所) が1つも無い相手の駒は、桂馬の着地でずらす対象として
#   選べない。
# ・合成の受け手には従来どおりなれる。与え手は特殊で、跳走は移動
#   せず、受け手は跳走から桂馬の動きで届くマスにいる味方に限る。
#   与えると受け手が「跳」を得て、与え手の跳走は元のマスに留まり、
#   駒数は減らない。その後の壁設置は通常どおり。通常の合成との
#   違いは、与え手が受け手のマスへ移動しようとしない点だけ。
# ・壁の設置1枚は従来どおり (その場に留まって置くこともできる)。
# ・合成して別の性質を得た駒 (跳を含む上位駒) は、四方1マスの移動
#   (跳躍つき)・接敵・与え手が通常どおりできる。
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
ADJ = [C(3, 4), C(5, 4), C(4, 3), C(4, 5)]
KNIGHT = [C(3, 2), C(5, 2), C(6, 3), C(6, 5),
          C(5, 6), C(3, 6), C(2, 5), C(2, 3)]

# --- (a) 基本の跳走には四方1マスの移動手が出ない ---
pieces = {SRC: E.mk_piece(0, E.CHO), C(7, 7): E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
check('(a) 基本の跳走 四方1マスの移動手はない',
      not [a for a in acts if a[0] == SRC and a[1] in ADJ and a[2] == -1])
# 壁があっても (跳躍でも) 出ない
w = edge(SRC, C(5, 4))
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
check('(a) 基本の跳走 壁越しの1マス移動手もない',
      not [a for a in acts if a[0] == SRC and a[1] in ADJ and a[2] == -1])

# --- (b) 基本の跳走には、隣接する相手へのずらし手が出ない ---
opp = C(5, 4)
pieces = {SRC: E.mk_piece(0, E.CHO), opp: E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
check('(b) 基本の跳走 隣接する相手へのずらし手はない',
      not [a for a in acts if a[0] == SRC and a[1] == opp])
# 壁越しの進入もない
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
check('(b) 基本の跳走 壁越しに隣接する相手への手はない',
      not [a for a in acts if a[0] == SRC and a[1] == opp])

# --- (d) 基本の跳走の桂馬の手は出る (移動・着地のずらし) ---
st = mkstate({SRC: E.mk_piece(0, E.CHO), C(7, 7): E.mk_piece(1, 0)})
acts = E.legal_actions(st, 0)
check('(d) 基本の跳走 桂馬の移動手は全方向に出る',
      all([a for a in acts if a[0] == SRC and a[1] == t and a[2] == -1]
          for t in KNIGHT))
land = C(6, 5)
pieces = {SRC: E.mk_piece(0, E.CHO), land: E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
entry = [a for a in acts if a[0] == SRC and a[1] == land and a[2] >= 0]
check('(d) 基本の跳走 桂馬の着地ずらし手がある', len(entry) > 0)
if entry:
    nst, _c, _g = E.apply_action(st, 0, entry[0])
    check('(d) 着地ずらし後に跳走が着地先にいる',
          nst[0].get(land, (None,))[1] == E.CHO)
    check('(d) ずらし先は従来どおり (相手の駒が四方の空きマスへ)',
          any(p[0] == 1 for cell, p in nst[0].items()
              if cell in [C(5, 5), C(7, 5), C(6, 4), C(6, 6)]))

# --- (f) ずらし先が1つも無い相手の駒は、桂馬の着地で選べない ---
# 着地先の相手の駒の四方を全て他の駒で埋める (壁は使わない。
# 領域は繋がったままなので、選べない理由は「ずらし先が無い」こと
# だけになる)。
land = C(6, 5)
pieces = {SRC: E.mk_piece(0, E.CHO), land: E.mk_piece(1, 0)}
for nb in (C(5, 5), C(7, 5), C(6, 4), C(6, 6)):
    pieces[nb] = E.mk_piece(1, 0)
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
check('(f) ずらし先のない相手の駒への桂馬ずらし手はない',
      not [a for a in acts if a[0] == SRC and a[1] == land])
# 対照: 四方の1つが空いていれば、ずらし手が出る
pieces2 = dict(pieces)
del pieces2[C(6, 6)]
st = mkstate(pieces2)
acts = E.legal_actions(st, 0)
check('(f) 対照 ずらし先があれば桂馬ずらし手が出る',
      bool([a for a in acts if a[0] == SRC and a[1] == land and a[2] >= 0]))

# --- (c) 与え手: 桂馬の範囲の味方へ、跳走が動かずに与えられる ---
recv = C(5, 6)  # SRC から桂馬の関係
pieces = {SRC: E.mk_piece(0, E.CHO), recv: E.mk_piece(0, 0),
          C(7, 7): E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
synth = [a for a in acts if a[0] == SRC and a[1] == recv and a[2] == -2]
check('(c) 基本の跳走 桂馬の範囲の味方への合成手がある', len(synth) > 0)
plain = [a for a in synth if a[4] == 0]
if plain:
    nst, _cap, _gone = E.apply_action(st, 0, plain[0])
    check('(c) 受け手が「跳」の性質を得る',
          bool(nst[0][recv][2] & (1 << E.CHO)))
    check('(c) 与えた跳走は元のマスに留まる',
          nst[0].get(SRC, (None,))[1] == E.CHO)
    check('(c) 跳走は受け手のマスへ移動していない',
          nst[0][recv][1] == 0)
    check('(c) 駒の総数は減らない', len(nst[0]) == len(pieces))
check('(c) 与えた後の壁設置は通常どおり (建てる手もある)',
      any(a[4] != 0 for a in synth))
# 1マス先の味方には与えられない
adj_ally = C(5, 4)
pieces = {SRC: E.mk_piece(0, E.CHO), adj_ally: E.mk_piece(0, 0),
          C(7, 7): E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
check('(c) 基本の跳走 1マス先の味方への合成手はない',
      not [a for a in acts if a[0] == SRC and a[1] == adj_ally and a[2] == -2])

# --- 受け手: 基本の跳走は従来どおり受け取れる ---
giver = C(4, 4)
jump_recv = C(5, 4)
pieces = {giver: E.mk_piece(0, 0), jump_recv: E.mk_piece(0, E.CHO),
          C(7, 7): E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
synth = [a for a in acts if a[0] == giver and a[1] == jump_recv and a[2] == -2]
check('受け手 基本の跳走への合成手がある (従来どおり)', len(synth) > 0)
if synth:
    nst, _c, _g = E.apply_action(st, 0, synth[0])
    check('受け手 跳走が与え手の性質を得る',
          bool(nst[0][jump_recv][2] & (1 << E.ATK)))
    check('受け手 与え手 (通常駒) は元のマスに残る', giver in nst[0])

# --- その場に留まる手と壁設置は従来どおり ---
st = mkstate({SRC: E.mk_piece(0, E.CHO), C(7, 7): E.mk_piece(1, 0)})
acts = E.legal_actions(st, 0)
stay = [a for a in acts if a[0] == SRC and a[1] == SRC and a[2] == -1]
check('基本の跳走 その場に留まる手がある', len(stay) > 0)
check('基本の跳走 留まったまま壁を置く手もある',
      any(a[4] != 0 for a in stay))

# --- (e) 跳+他の性質の駒には1マス移動手と接敵の手が出る ---
comp = (0, 0, (1 << E.ATK) | (1 << E.CHO), 0, 0)  # 《強打・跳走》
opp = C(5, 4)
pieces = {SRC: comp, opp: E.mk_piece(1, 0)}
st = mkstate(pieces)
acts = E.legal_actions(st, 0)
check('(e) 合成駒 (強打・跳走) 四方1マスの移動手がある',
      bool([a for a in acts if a[0] == SRC and a[1] == C(3, 4) and a[2] == -1]))
check('(e) 合成駒 (強打・跳走) 隣接する相手へのずらし手がある',
      bool([a for a in acts if a[0] == SRC and a[1] == opp and a[2] >= 0]))
# 壁越しの跳躍移動も従来どおり
st = mkstate({SRC: comp, C(2, 2): E.mk_piece(1, 0)}, w)
acts = E.legal_actions(st, 0)
check('(e) 合成駒 (強打・跳走) 壁越しの移動手がある',
      bool([a for a in acts if a[0] == SRC and a[1] == C(5, 4) and a[2] == -1]))

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

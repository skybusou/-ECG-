# 「爆」を持つ白駒の接近と、直線2マス先への合成の例外が、間の
# 2つの辺の壁を破壊して成立することの要点テスト
# (2026-12-10 本人の裁定、ルール正本 ver.3.12)。
# ・爆を持つ白駒 (《縦走》《横走》の能力を持ち「爆」の性質を持つ
#   駒) は、接敵のための接近でも、間の2つの辺の壁を破壊して
#   接近できる。両方の辺に壁がある場合は、両方とも破壊して、
#   間のマスへ進み、通常のずらしを行う。ずらし先は破壊後の
#   盤面で計算する。
# ・直線2マス先の自軍の駒への合成 (与え手が間のマスへ1マス
#   近づく例外) でも、「爆」の性質を持つ場合は、2つの辺の壁を
#   同時に破壊して近づいて合成できる。破壊した辺が壁設置の
#   基準位置 (間のマス) の四方に含まれれば、その出番の壁設置で
#   作り直せる。ただし、与え手の可否は通常の合成制限に従い、
#   合成で能力を得た駒 (爆を持つ白駒を含む) は、例外合成でも
#   与え手にはなれない (受け手にはなれる。2026-12-10 本人の
#   確認。当初置いた特例は撤回した)。そのため両辺破壊は、生成
#   される合法手としては到達しない (素の《爆壁》には直線
#   2マスの移動がなく、爆を持つ白駒は与え手になれない) ため、
#   破壊処理 (_bak_bits) の維持を、能力を得ていない「爆」を
#   持つ駒 (素の《爆壁》) を与え手にした適用レベルで確認する。
# ・爆を持たない白駒は従来どおり、辺に壁がある場合は接近も
#   合成の例外もできない。「跳」を持つだけの白駒の接近は
#   跳躍のままで、壁は破壊されない。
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
JU_V = (0, 2, (1 << E.DEF) | (1 << E.BAK), 0, 0)   # 《縦走・爆》
YO_B = (0, 3, (1 << E.ARM) | (1 << E.BAK), 0, 0)   # 《横走・爆》
JU = (0, 2, 1 << E.DEF, 0, 0)                      # 《縦走》のみ
JU_C = (0, 2, (1 << E.DEF) | (1 << E.CHO), 0, 0)   # 《縦走・跳》
OPP = E.mk_piece(1, 0)
FILLER = E.mk_piece(1, 1)
OWN_FAR = E.mk_piece(0, 0)  # 受け手 (攻撃・未強化)

def disp_acts(st, src, far):
    acts = E.legal_actions(st, 0)
    return [a for a in acts if a[0] == src and a[1] == far and a[2] >= 0]

def syn_acts(st, src, far):
    acts = E.legal_actions(st, 0)
    return [a for a in acts if a[0] == src and a[1] == far and a[2] == -2]

# --- (a) 爆を持つ縦走: 間の辺 (1つ目の辺) に壁がある状態で
#         接近してずらせる ---
w = edge(SRC, MID_V)
st = mkstate({SRC: JU_V, FAR_V: OPP, C(2, 6): FILLER}, w)
ds = disp_acts(st, SRC, FAR_V)
check('(a) 縦走・爆 1つ目の辺の壁を破壊して接近する手がある', len(ds) > 0)
a = next((x for x in ds if x[2] == FAR_V * 49 + SRC and x[3] == 0 and x[4] == 0), None)
check('(a) 縦走・爆 相駒を元のマスへずらす手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('(a) 縦走・爆 適用後に自駒が相駒のマスへ進んだ', nst[0].get(FAR_V) == JU_V)
    check('(a) 縦走・爆 適用後に相駒が元のマスへずれた', nst[0].get(SRC) == OPP)
    check('(a) 縦走・爆 間の辺の壁が破壊された', not (nst[1] & w))

# --- (a2) 爆を持つ縦走: 先の辺 (2つ目の辺) に壁がある状態で
#          接近でき、破壊した2つ目の辺は作り直せる ---
w = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_V, FAR_V: OPP, C(2, 6): FILLER}, w)
ds = disp_acts(st, SRC, FAR_V)
check('(a2) 縦走・爆 2つ目の辺の壁を破壊して接近する手がある', len(ds) > 0)
a = next((x for x in ds if x[2] == FAR_V * 49 + SRC and x[3] == 0 and x[4] == 0), None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('(a2) 縦走・爆 2つ目の辺の壁が破壊された', not (nst[1] & w))
check('(a2) 縦走・爆 破壊した2つ目の辺を作り直す手がある',
      any(x[4] & w for x in ds))
a = next((x for x in ds if x[2] == FAR_V * 49 + SRC and x[3] == 0 and (x[4] & w)), None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('(a2) 縦走・爆 作り直した壁が残る', bool(nst[1] & w))

# --- (a3) 爆を持つ横走: 間の辺に壁がある状態で接近できる ---
w = edge(SRC, MID_H)
st = mkstate({SRC: YO_B, FAR_H: OPP, C(2, 6): FILLER}, w)
ds = disp_acts(st, SRC, FAR_H)
check('(a3) 横走・爆 間の辺の壁を破壊して接近する手がある', len(ds) > 0)
a = next((x for x in ds if x[2] == FAR_H * 49 + SRC and x[3] == 0 and x[4] == 0), None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('(a3) 横走・爆 適用後に自駒が相駒のマスへ進んだ', nst[0].get(FAR_H) == YO_B)
    check('(a3) 横走・爆 間の辺の壁が破壊された', not (nst[1] & w))

# --- (b) 爆を持つ縦走: 両方の辺に壁がある状態でも接近でき、
#         両方の壁が壊れている ---
w1 = edge(SRC, MID_V)
w2 = edge(MID_V, FAR_V)
st = mkstate({SRC: JU_V, FAR_V: OPP, C(2, 6): FILLER}, w1 | w2)
ds = disp_acts(st, SRC, FAR_V)
check('(b) 縦走・爆 両方の辺に壁があっても接近する手がある', len(ds) > 0)
a = next((x for x in ds if x[2] == FAR_V * 49 + SRC and x[3] == 0 and x[4] == 0), None)
check('(b) 縦走・爆 相駒を元のマスへずらす手がある', a is not None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('(b) 縦走・爆 両方の壁が破壊された',
          not (nst[1] & w1) and not (nst[1] & w2))
    check('(b) 縦走・爆 適用後に自駒が相駒のマスへ進んだ', nst[0].get(FAR_V) == JU_V)

# --- (c) 能力を得ていない「爆」を持つ駒 (素の《爆壁》) が
#         直線2マス先の味方へ例外合成で近づく場合、2つの辺の
#         壁を両方とも破壊できる (破壊処理の維持を適用レベルで
#         確認する。生成経路では到達しない理由は冒頭の注記) ---
BAK1 = E.mk_piece(0, E.BAK)  # 素の《爆壁》 (能力を得ていない)
check('(c) 爆壁 与え手になれる (can_synth)', E.can_synth(BAK1, OWN_FAR))
st = mkstate({SRC: BAK1, FAR_V: OWN_FAR, C(2, 6): FILLER}, w1 | w2)
nst, _c, _g = E.apply_action(st, 0, (SRC, FAR_V, -2, 0, 0))
giver = nst[0].get(MID_V)
check('(c) 爆壁 与え手は間のマスへ近づいた',
      giver is not None and giver[0] == 0 and giver[1] == E.BAK
      and giver[3] == 1)
check('(c) 爆壁 受け手が爆の性質を得た',
      bool(nst[0][FAR_V][2] & (1 << E.BAK)))
check('(c) 爆壁 両方の壁が破壊された',
      not (nst[1] & w1) and not (nst[1] & w2))
# 破壊した辺は、基準位置 (間のマス) の四方に含まれるため、
# どちらの辺もその出番の壁設置で作り直せる
nst, _c, _g = E.apply_action(st, 0, (SRC, FAR_V, -2, 0, w2))
check('(c) 爆壁 作り直した2つ目の辺が残り、1つ目は壊れたまま',
      bool(nst[1] & w2) and not (nst[1] & w1))
nst, _c, _g = E.apply_action(st, 0, (SRC, FAR_V, -2, 0, w1))
check('(c) 爆壁 作り直した1つ目の辺が残り、2つ目は壊れたまま',
      bool(nst[1] & w1) and not (nst[1] & w2))
# 1つ目の辺だけに壁がある場合も、その壁を破壊して近づける
st = mkstate({SRC: BAK1, FAR_V: OWN_FAR, C(2, 6): FILLER}, w1)
nst, _c, _g = E.apply_action(st, 0, (SRC, FAR_V, -2, 0, 0))
check('(c) 爆壁 1つ目の辺の壁だけでも破壊して近づけた',
      nst[0].get(MID_V) is not None and not (nst[1] & w1))

# --- (c2) 能力を得た駒 (爆を持つ白駒) は、壁があっても例外合成の
#          与え手になれない (受け手にはなれる) ---
BAK_DEF = (0, 6, (1 << E.BAK) | (1 << E.DEF), 0, 0)  # 《爆壁・縦走》
st = mkstate({SRC: JU_V, FAR_V: OWN_FAR, C(2, 6): FILLER}, w1 | w2)
check('(c2) 縦走・爆 両方の辺に壁があっても例外合成の手は出ない',
      len(syn_acts(st, SRC, FAR_V)) == 0)
st = mkstate({SRC: JU_V, FAR_V: OWN_FAR, C(2, 6): FILLER}, w1)
check('(c2) 縦走・爆 1つ目の辺の壁だけでも例外合成の手は出ない',
      len(syn_acts(st, SRC, FAR_V)) == 0)
st = mkstate({SRC: JU_V, FAR_V: OWN_FAR, C(2, 6): FILLER}, 0)
check('(c2) 縦走・爆 壁がなくても例外合成の手は出ない',
      len(syn_acts(st, SRC, FAR_V)) == 0)
st = mkstate({SRC: BAK_DEF, FAR_V: OWN_FAR, C(2, 6): FILLER}, w1 | w2)
check('(c2) 爆壁・縦走 両方の辺に壁があっても例外合成の手は出ない',
      len(syn_acts(st, SRC, FAR_V)) == 0)
check('(c2) 縦走・爆 can_synth でも与え手になれない',
      not E.can_synth(JU_V, OWN_FAR))
# 受け手にはなれる: 未強化の縦走から、直線2マス先の縦走・爆へ
# 壁なしで例外合成できる
st = mkstate({SRC: JU, FAR_V: JU_V, C(2, 6): FILLER}, 0)
check('(c2) 縦走・爆 受け手にはなれる (例外合成の手がある)',
      len(syn_acts(st, SRC, FAR_V)) > 0)

# --- (d) 爆を持たない白駒: 辺に壁がある場合は、接近も合成の
#         例外もできない (従来どおり) ---
st = mkstate({SRC: JU, FAR_V: OPP, C(2, 6): FILLER}, w1)
check('(d) 縦走のみ 間の辺の壁で接近できない',
      len(disp_acts(st, SRC, FAR_V)) == 0)
st = mkstate({SRC: JU, FAR_V: OPP, C(2, 6): FILLER}, w1 | w2)
check('(d) 縦走のみ 両方の辺の壁で接近できない',
      len(disp_acts(st, SRC, FAR_V)) == 0)
st = mkstate({SRC: JU, FAR_V: OWN_FAR, C(2, 6): FILLER}, w1)
check('(d) 縦走のみ 間の辺の壁で例外合成できない',
      len(syn_acts(st, SRC, FAR_V)) == 0)
st = mkstate({SRC: JU, FAR_V: OPP, C(2, 6): FILLER}, 0)
check('(d) 縦走のみ 壁がなければ接近できる (対照)',
      len(disp_acts(st, SRC, FAR_V)) > 0)

# --- (参考) 「跳」を持つだけの白駒の接近は跳躍のままで、
#           壁は破壊されない ---
st = mkstate({SRC: JU_C, FAR_V: OPP, C(2, 6): FILLER}, w2)
ds = disp_acts(st, SRC, FAR_V)
check('(参考) 縦走・跳 壁があっても跳躍で接近する手がある', len(ds) > 0)
a = next((x for x in ds if x[3] == 0 and x[4] == 0), None)
if a:
    nst, _c, _g = E.apply_action(st, 0, a)
    check('(参考) 縦走・跳 接近しても壁は破壊されない', bool(nst[1] & w2))

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

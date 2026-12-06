# 接敵判定の再改訂 (開始時点モデル) の確認局面テスト
# 本人の定義 (2026-12-06 確定):
#  ・接敵は行動開始時点で成立している状態。移動で新たに作れない。
#  ・隣接していれば全駒が接敵できる。
#  ・横1マス空きは横走だけ、縦1マス空きは縦走だけが接敵できる。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import legal_actions, mk_piece, ATK, CHG, DEF, ARM, CNT, COR
from maze_engine2 import VENT_MASK0, _edge_bit

ok = []
def check(name, cond):
    ok.append((name, bool(cond)))
    print(('PASS' if cond else 'FAIL'), name)

def C(r, c):
    return r * 7 + c

def state(pieces, walls=0):
    return (pieces, walls, VENT_MASK0, 0, 0, 0)

def disps(acts, src):
    """src の駒のずらし手 (opp, t) の一覧"""
    return [(a[2] // 49, a[2] % 49) for a in acts if a[0] == src and a[2] >= 0]

# (a) 歩いて近づいた駒にはずらしが出ない
# 攻撃 (3,1) と相駒 (3,3) の間に空き (3,2)。攻撃は (3,2) へ歩けるが、
# 開始時点で接敵していないので、どの手にもずらしは無い。
st = state({C(3, 1): mk_piece(0, ATK), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(a) 歩いて近づく駒にずらし無し', disps(acts, C(3, 1)) == [])
check('(a) (3,2) への移動手自体は存在する',
      any(a[0] == C(3, 1) and a[1] == C(3, 2) and a[2] == -1 for a in acts))

# (b) 開始時に隣接している駒にはずらしが出る
st = state({C(3, 2): mk_piece(0, ATK), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(b) 隣接した攻撃はずらせる', (C(3, 3), C(3, 4)) in disps(acts, C(3, 2))
      or len([d for d in disps(acts, C(3, 2)) if d[0] == C(3, 3)]) > 0)
# (b2) ずらしは移動の代わり: ずらし手では自駒は動かない (dest = src)
check('(b2) ずらし手は全て dest=src (自駒は動かない)',
      all(a[1] == a[0] for a in acts if a[2] >= 0) and len(disps(acts, C(3, 2))) > 0)
check('(b2) 離れる移動とずらしの組み合わせ手は無い',
      not any(a[0] == C(3, 2) and a[1] != a[0] and a[2] >= 0 for a in acts))
# (b4) ずらした後も自駒の四方に壁を作れる
check('(b4) ずらし+壁の手が存在する',
      any(a[0] == C(3, 2) and a[2] >= 0 and a[4] != 0 for a in acts))
# (b3) ずらさない手も常にある
check('(b3) ずらさない手が存在する',
      any(a[0] == C(3, 2) and a[2] == -1 for a in acts))

# (c) 横走は横に1マス空いた相手に接敵できる
st = state({C(3, 1): mk_piece(0, ARM), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(c) 横走は横の空き越しに接敵できる',
      len([d for d in disps(acts, C(3, 1)) if d[0] == C(3, 3)]) > 0)

# (d) 縦走は縦に1マス空いた相手に接敵できる
st = state({C(1, 3): mk_piece(0, DEF), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(d) 縦走は縦の空き越しに接敵できる',
      len([d for d in disps(acts, C(1, 3)) if d[0] == C(3, 3)]) > 0)

# (e) それ以外の駒は1マス空いた相手に接敵できない
for base, nm in ((ATK, '攻撃'), (CHG, '溜撃'), (CNT, '対策'), (COR, '腐蝕')):
    st = state({C(3, 1): mk_piece(0, base), C(3, 3): mk_piece(1, ATK)})
    acts = legal_actions(st, 0)
    check(f'(e) {nm}は横の空き越しに接敵できない', disps(acts, C(3, 1)) == [])
# 縦走は横の空きには接敵できない / 横走は縦の空きには接敵できない
st = state({C(3, 1): mk_piece(0, DEF), C(3, 3): mk_piece(1, ATK)})
check('(e) 縦走は横の空き越しに接敵できない',
      disps(legal_actions(st, 0), C(3, 1)) == [])
st = state({C(1, 3): mk_piece(0, ARM), C(3, 3): mk_piece(1, ATK)})
check('(e) 横走は縦の空き越しに接敵できない',
      disps(legal_actions(st, 0), C(1, 3)) == [])

# 間に駒がある場合は空き越し接敵にならない (横走・間に自駒)
st = state({C(3, 1): mk_piece(0, ARM), C(3, 2): mk_piece(0, CNT),
            C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('間に駒があると横走も空き越し接敵できない',
      [d for d in disps(acts, C(3, 1)) if d[0] == C(3, 3)] == [])
# 間に相駒がいれば、その相駒とは隣接で接敵する (奥の相駒とはしない)
st = state({C(3, 1): mk_piece(0, ARM), C(3, 2): mk_piece(1, DEF),
            C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
d = disps(acts, C(3, 1))
check('間の相駒とは接敵し、奥の相駒とは接敵しない',
      len([x for x in d if x[0] == C(3, 2)]) > 0
      and [x for x in d if x[0] == C(3, 3)] == [])

# 壁があると隣接でも接敵しない / 空き越しも届かない
w = _edge_bit(C(3, 2), C(3, 3))
st = state({C(3, 2): mk_piece(0, ATK), C(3, 3): mk_piece(1, ATK)}, walls=w)
check('壁で隔てられた隣接は接敵しない',
      disps(legal_actions(st, 0), C(3, 2)) == [])
w = _edge_bit(C(3, 1), C(3, 2))
st = state({C(3, 1): mk_piece(0, ARM), C(3, 3): mk_piece(1, ATK)}, walls=w)
check('壁があると横走も空き越しに届かない',
      disps(legal_actions(st, 0), C(3, 1)) == [])

# 例外: 横走・縦走の駒は移動とずらしが両立する (本人の補足)
st = state({C(3, 1): mk_piece(0, ARM), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(h) 横走は移動しながらずらせる',
      any(a[0] == C(3, 1) and a[1] != a[0] and a[2] >= 0 and a[2] // 49 == C(3, 3)
          for a in acts))
check('(h) 横走にも留まってずらす手がある',
      any(a[0] == C(3, 1) and a[1] == a[0] and a[2] >= 0 and a[2] // 49 == C(3, 3)
          for a in acts))
st = state({C(1, 3): mk_piece(0, DEF), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(i) 縦走は移動しながらずらせる',
      any(a[0] == C(1, 3) and a[1] != a[0] and a[2] >= 0 and a[2] // 49 == C(3, 3)
          for a in acts))
# 長距離の無い駒 (溜撃) は隣接接敵でも移動+ずらしの組み合わせ手を持たない
st = state({C(3, 2): mk_piece(0, CHG), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
check('(j) 溜撃はずらし手では動かない (dest=src のみ)',
      len(disps(acts, C(3, 2))) > 0
      and all(a[1] == a[0] for a in acts if a[0] == C(3, 2) and a[2] >= 0))

# 先壁と接敵の順序 (2026-12-06 本人の裁定): 接敵の判定は先壁を
# 置いた後の盤面で行う。先壁を自駒と相駒の間の辺に置けば、その
# 相駒には接敵しない。置かない場合は開始時点の配置どおり。
# 先壁 (腐蝕) が (3,2)、相駒が (3,3) で隣接している局面。
st = state({C(3, 2): mk_piece(0, COR), C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
bit_between = _edge_bit(C(3, 2), C(3, 3))
bit_above = _edge_bit(C(2, 2), C(3, 2))
check('(k) 先壁を置かなければ接敵できる (pre=0 のずらし手がある)',
      any(a[0] == C(3, 2) and a[2] >= 0 and a[3] == 0 for a in acts))
check('(k) 間の辺に先壁を置くと接敵できない (その pre のずらし手は無い)',
      not any(a[0] == C(3, 2) and a[2] >= 0 and a[3] == bit_between for a in acts))
check('(k) 別の辺の先壁では接敵したまま (その pre のずらし手がある)',
      any(a[0] == C(3, 2) and a[2] >= 0 and a[3] == bit_above for a in acts))
check('(k) 間の辺に先壁を置いても移動手は通常通りある',
      any(a[0] == C(3, 2) and a[2] == -1 and a[3] == bit_between for a in acts))
# 横走+先壁の合成駒: 横の空き越しの接敵も、間の辺の先壁で消える
combo = (0, COR, (1 << COR) | (1 << ARM), 0, 0)
st = state({C(3, 1): combo, C(3, 3): mk_piece(1, ATK)})
acts = legal_actions(st, 0)
bit_gap = _edge_bit(C(3, 1), C(3, 2))
check('(l) 横走+先壁は先壁なしでは空き越しに接敵できる',
      any(a[0] == C(3, 1) and a[2] >= 0 and a[3] == 0 for a in acts))
check('(l) 間の辺に先壁を置くと空き越し接敵も消える',
      not any(a[0] == C(3, 1) and a[2] >= 0 and a[3] == bit_gap for a in acts))

print('---')
print(f"{sum(1 for _, c in ok if c)}/{len(ok)} passed")
sys.exit(0 if all(c for _, c in ok) else 1)

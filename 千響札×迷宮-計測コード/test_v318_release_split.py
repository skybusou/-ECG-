# 硬直解消b「二つの区画への分断による条件」の検証テスト
# (元は ver.3.18 の発動条件 (B) のテスト。ver.3.20 で (B) が硬直解消b に
# 置き換えられたため、2026-12-10 に ver.3.20 仕様へ更新した)
# 正本: ~/workspace/user/千響札×迷宮-ver3.20-2026-12-10.txt 第2部 3.(b)
# 硬直解消b の条件は次の2つだけである:
#   (1) 盤面が既に二つの区画に分かれ、区画を繋ぐ経路が存在しない
#       (区画が完全に切り離されている)。
#   (2) 両陣営の駒の数が同数である。
# 生存呼吸点の数は条件ではない (発動する盤面では物理的に4つ以上に
# なるという本人の観察)。b が発動するのは二つの区画がどちらも
# 混ざっている盤面に限る (駒が混ざっていない盤面は第1部8節の (一)
# で、片方だけが混合の盤面は (三) で、それぞれ先に判定される)。
# 具体例 a/b/c の配置は figwork/make_ronten7.py の SPEC_A/B/C と同一。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
sys.path.insert(0, '/home/hatch/workspace/maze-sim/figwork')
import maze_engine5 as E
from maze_engine2 import _edge_bit, VENT_MASK0
import make_ronten7 as R

def C(col, row):
    return (row - 1) * 7 + (col - 1)

def edge(a, b):
    return _edge_bit(min(a, b), max(a, b))

fails = []
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra)
    if not cond:
        fails.append(name)

def spec_state(spec):
    t0, t1 = spec['taken']
    return (spec['pieces'], spec['walls'], VENT_MASK0, t0, t1, 0)

def alive_of(mask):
    return [v for v in E.VENT_CELLS if (mask >> v) & 1]

# ---------------- 具体例b: 硬直解消b で発動する ----------------
# 上の成分 (自軍3・相手2) も下の成分 (自軍2・相手3) も混合。呼吸点は
# 上3つ・下2つに分かれて経路なし。駒数は 5 対 5 で同数。
st = spec_state(R.SPEC_B)
pieces, walls = st[0], st[1]
check('(b) 具体例b: _split_release_ok が True',
      E._split_release_ok(pieces, walls, alive_of(VENT_MASK0)))
nst, rel = E.apply_release(st)
line_wall_b = edge(C(2, 4), C(2, 5))    # 線通路上の境界壁
other_wall_b = edge(C(4, 4), C(4, 5))   # 線通路でない境界壁
check('(b) 具体例b: 発動する', rel)
check('(b) 具体例b: 線通路の壁だけが消え、他の境界壁は残る',
      rel and not (nst[1] & line_wall_b) and (nst[1] & other_wall_b))
check('(b) 具体例b: 発動しても駒は変わらない', rel and nst[0] == pieces)

# ---------------- 具体例b から相手を1つ減らす: 同数でなくなり発動しない ----------------
pieces2 = dict(pieces)
del pieces2[C(5, 5)]  # 下の成分の相手 (5,5) を除く -> 5 対 4
st2 = (pieces2, walls, VENT_MASK0, 1, 1, 0)
check('(b) 具体例b改: 駒数が同数でない -> _split_release_ok が False',
      not E._split_release_ok(pieces2, walls, alive_of(VENT_MASK0)))
nst, rel = E.apply_release(st2)
check('(b) 具体例b改: 発動しない', not rel)

# ---------------- 具体例a: 片方だけが混合で駒数も同数でない -> 発動しない ----------------
st = spec_state(R.SPEC_A)
check('(b) 具体例a: _split_release_ok が False (左の区画が混ざっていない)',
      not E._split_release_ok(st[0], st[1], alive_of(VENT_MASK0)))
nst, rel = E.apply_release(st)
check('(b) 具体例a: 発動しない', not rel)

# ---------------- 具体例c: 駒のある区画が1つだけ -> 発動しない ----------------
# 駒数は 6 対 6 で同数だが、右の区画には駒が1つも無く、駒は全て
# 左の区画 (混合) にある。
st = spec_state(R.SPEC_C)
check('(b) 具体例c: _split_release_ok が False (駒のある区画が1つだけ)',
      not E._split_release_ok(st[0], st[1], alive_of(VENT_MASK0)))
nst, rel = E.apply_release(st)
check('(b) 具体例c: 発動しない', not rel)

# ---------------- 生存呼吸点4つ (2+2) でも発動する ----------------
# 具体例b の配置で中央の呼吸点 (4,4) を消滅扱いにすると、生存呼吸点は
# 上2つ・下2つの 2+2 分割になる。駒数は 5 対 5 のまま。
vents4 = VENT_MASK0 & ~(1 << C(4, 4))
st = (R.SPEC_B['pieces'], R.SPEC_B['walls'], vents4, 1, 1, 0)
check('(b) 呼吸点4つ (2+2): _split_release_ok が True',
      E._split_release_ok(st[0], st[1], alive_of(vents4)))
nst, rel = E.apply_release(st)
check('(b) 呼吸点4つ (2+2): 発動する', rel)

# ---------------- 生存呼吸点の数は条件ではない ----------------
# 具体例b の配置で生存呼吸点を3つにしても、(b) の条件 (完全に切り
# 離されていること + 駒数同数) は呼吸点を含まないため発動する。
# ただしこの盤面は、生存確認を経た実盤面では到達しない形である
# (孤立した呼吸点は消滅するため)。ここでは「呼吸点の数が条件では
# ない」という ver.3.20 の仕様そのものを確認する。
vents3 = VENT_MASK0 & ~(1 << C(2, 2)) & ~(1 << C(4, 4))
st = (R.SPEC_B['pieces'], R.SPEC_B['walls'], vents3, 1, 1, 0)
check('(b) 呼吸点3つ: _split_release_ok が True (呼吸点は条件ではない)',
      E._split_release_ok(st[0], st[1], alive_of(vents3)))
nst, rel = E.apply_release(st)
check('(b) 呼吸点3つ: 発動する ((A) は呼吸点数の前提で発動しない)', rel)

# ---------------- 区画分断 + 同数でも、片方の区画に駒が無ければ発動しない ----------------
# 具体例b の壁 (上下分断) で、駒を全て上の区画に置く。
pieces_up = {C(1, 2): E.mk_piece(0, 0), C(3, 4): E.mk_piece(0, 2),
             C(7, 2): E.mk_piece(1, 0), C(4, 1): E.mk_piece(1, 1)}
st = (pieces_up, R.SPEC_B['walls'], vents4, 0, 0, 0)
check('(b) 下の区画に駒が無い: _split_release_ok が False',
      not E._split_release_ok(pieces_up, st[1], alive_of(vents4)))
nst, rel = E.apply_release(st)
check('(b) 下の区画に駒が無い: 発動しない', not rel)

# ---------------- 従来の (A) F区間の盤面は (A) で発動し、(b) ではない ----------------
# test_v35_release.py と同じ盤面: 唯一の接続が線通路上の扉 (4,2)-(5,2)
# で、部屋が陣営で分離している。盤面は1つの成分なので (b) は不成立。
boundary = 0
for r in range(1, 8):
    if r == 2:
        continue
    boundary |= edge(C(4, r), C(5, r))
boundary |= edge(C(4, 2), C(4, 1)) | edge(C(4, 2), C(4, 3))
boundary |= edge(C(5, 2), C(5, 1)) | edge(C(5, 2), C(5, 3))
walls_f = boundary | edge(C(2, 2), C(3, 2)) | edge(C(6, 6), C(5, 6))
pieces_f = {C(2, 3): E.mk_piece(0, 0), C(3, 5): E.mk_piece(0, 0),
            C(6, 3): E.mk_piece(1, 0), C(6, 5): E.mk_piece(1, 0)}
check('(A) F盤面: _split_release_ok が False (盤面は1つの成分)',
      not E._split_release_ok(pieces_f, walls_f, alive_of(VENT_MASK0)))
nst, rel = E.apply_release((pieces_f, walls_f, VENT_MASK0, 0, 0, 0))
check('(A) F盤面: 発動する', rel)

# ---------------- 完全分断・同数: (一) の反則負けで決着し、(b) は発動しない ----------------
# 左右に完全分断し、各区画が一方の陣営のみで、駒数が同数 (2 対 2)。
# ver.3.18 の (B) では硬直解消が分断より先に発動したが、ver.3.20 では
# 分類 (一) により「閉じた陣営の反則負け (逃亡扱い)」で決着し、
# 硬直解消b は発動しない。
pieces_sep = {C(1, 1): E.mk_piece(0, 0), C(3, 3): E.mk_piece(0, 1),
              C(6, 4): E.mk_piece(1, 0), C(7, 1): E.mk_piece(1, 3)}
st = (pieces_sep, R.SPEC_A['walls'], VENT_MASK0, 0, 0, 0)
sep = E.separation_result(st, 0)
check('(一) 完全分断・同数: separation_result は閉じた側の反則負けを返す',
      sep == (1, 'foul_closed'), str(sep))
check('(一) 完全分断・同数: _split_release_ok が False (区画が混ざっていない)',
      not E._split_release_ok(pieces_sep, st[1], alive_of(VENT_MASK0)))
nst, rel = E.apply_release(st)
check('(一) 完全分断・同数: 硬直解消は発動しない', not rel)

# ---------------- どちらでも発動しない盤面 ----------------
# 壁の無い開けた盤面 (成分は1つ、F区間も無い) では発動しない。
pieces_open = {C(1, 1): E.mk_piece(0, 0), C(7, 7): E.mk_piece(1, 0)}
nst, rel = E.apply_release((pieces_open, 0, VENT_MASK0, 0, 0, 0))
check('開けた盤面: 発動しない', not rel)

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

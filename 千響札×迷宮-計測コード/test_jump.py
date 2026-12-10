# 《跳走》 (ビット7、基本駒) の要点テスト (2026-12-10 本人の決定)
# 正本 ver.3.7 第4部: 性能は基本の駒と変わらない (四方1マスの移動、
# 接敵によるずらし、壁の設置1枚)。通常の移動範囲内であれば、移動先
# との間に壁があっても、その壁を破壊せずに越えて移動できる。移動先
# に相手の駒がいる場合は相手の駒をずらせるが、壁がある方向には相手
# の駒を移動できない。自軍の駒がいる場合は通常の合成判定を行う。
# 活動不能領域へは移動できない。接敵した時のずらしは通常どおり。
# 合成で「跳」の性質を得た駒も同じ跳躍ができる。
# ※ 2026-12-10 の追加裁定 (ver.3.14) で基本の跳走は弱体化された:
# 「跳」の性質だけを持つ駒は四方1マスへ移動できず (壁越しの跳躍
# 移動・壁越しの進入ずらしも不可)、隣接した相手への接敵もでき
# ない。移動は桂馬の動きだけ。下の §1・§3・§6 はこの裁定に合わせ
# て「手が無い」ことの確認に書き換えた。合成で別の性質を得た駒
# (§5・§7) は従来どおり。合成の与え手も特殊で、受け手は桂馬の
# 範囲の味方に限られ、与えた跳走は元のマスに留まる (§4 は隣接する
# 味方へ与えられないことの確認に書き換えた。与え手の形そのもの
# の確認は test_pure_jump.py にある)。
# 座標は正本の (列,行) 1始まり表記。cell = (行-1)*7 + (列-1)。
import sys, random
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

# --- 1. 基本の跳走は壁を越えて空きマスへ移動できない (ver.3.14) ---
src = C(4, 4)
dst = C(5, 4)
w = edge(src, dst)
pieces = {src: E.mk_piece(0, E.CHO), C(2, 2): E.mk_piece(1, 0)}
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
jump = [a for a in acts if a[0] == src and a[1] == dst and a[2] == -1]
check('基本の跳走 壁越しの移動手はない (ver.3.14)', len(jump) == 0)
# 壁がなくても四方1マスの移動手はない
st = mkstate(pieces, 0)
acts = E.legal_actions(st, 0)
check('基本の跳走 四方1マスの移動手はない (ver.3.14)',
      not [a for a in acts if a[0] == src and a[1] == dst and a[2] == -1])

# --- 2. 跳走でない駒は壁を越えられない ---
pieces = {src: E.mk_piece(0, 0), C(2, 2): E.mk_piece(1, 0)}
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
check('通常駒 壁越しの移動手はない',
      not [a for a in acts if a[0] == src and a[1] == dst])

# --- 3. 基本の跳走は壁の向こうの相駒へ跳んで入れない (ver.3.14)。
#        隣接した相手への接敵は、壁の有無によらずできない ---
opp = C(5, 4)
pieces = {src: E.mk_piece(0, E.CHO), opp: E.mk_piece(1, 0)}
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
entry = [a for a in acts if a[0] == src and a[1] == opp and a[2] >= 0]
check('基本の跳走 壁越しの進入ずらし手はない (ver.3.14)', len(entry) == 0)
st = mkstate(pieces, 0)
acts = E.legal_actions(st, 0)
check('基本の跳走 隣接した相手へのずらし手はない (ver.3.14)',
      not [a for a in acts if a[0] == src and a[1] == opp and a[2] >= 0])

# --- 4. 基本の跳走は、壁の向こうでも隣接する味方へは与えられない
#        (ver.3.14。与え手は桂馬の範囲の味方に限る) ---
recv = C(5, 4)
pieces = {src: E.mk_piece(0, E.CHO), recv: E.mk_piece(0, 0),
          C(2, 2): E.mk_piece(1, 0)}
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
synth = [a for a in acts if a[0] == src and a[1] == recv and a[2] == -2]
check('基本の跳走 壁越しの合成手はない (ver.3.14)', len(synth) == 0)
st = mkstate(pieces, 0)
acts = E.legal_actions(st, 0)
check('基本の跳走 隣接する味方への合成手はない (ver.3.14)',
      not [a for a in acts if a[0] == src and a[1] == recv and a[2] == -2])

# --- 5. 合成で「跳」を得た駒も跳躍できる ---
comp_piece = (0, 0, (1 << E.ATK) | (1 << E.CHO), 0, 0)  # 《強打・跳走》
pieces = {src: comp_piece, C(2, 2): E.mk_piece(1, 0)}
st = mkstate(pieces, w)
acts = E.legal_actions(st, 0)
check('合成駒 (強打・跳走) も壁を越えられる',
      bool([a for a in acts if a[0] == src and a[1] == dst and a[2] == -1]))

# --- 6. 活動不能領域へは移動できない ---
corner = C(1, 1)
src2 = C(2, 1)
w_dead = edge(corner, C(2, 1)) | edge(corner, C(1, 2))
pieces = {src2: E.mk_piece(0, E.CHO), C(5, 5): E.mk_piece(1, 0)}
st = mkstate(pieces, w_dead)
acts = E.legal_actions(st, 0)
check('跳走 活動不能領域 (呼吸点0の領域) へは跳べない',
      not [a for a in acts if a[0] == src2 and a[1] == corner])
# 片方の辺だけなら領域は盤全体と繋がっていて活動可能だが、
# 基本の跳走は四方1マスへ移動できないため、それでも跳べない
# (ver.3.14)。壁を越える1マス移動は合成駒 (§5) の側で確認する。
st = mkstate(pieces, edge(corner, C(2, 1)))
acts = E.legal_actions(st, 0)
check('基本の跳走 繋がった領域へも1マスでは跳べない (ver.3.14)',
      not [a for a in acts if a[0] == src2 and a[1] == corner])

# --- 7. 縦走との合成駒は直線2マス先へも壁を越えて跳べる ---
long_piece = (0, 2, (1 << E.DEF) | (1 << E.CHO), 0, 0)  # 《縦走・跳走》
mid = C(4, 3)
far = C(4, 2)
w_long = edge(src, mid)
pieces = {src: long_piece, C(2, 6): E.mk_piece(1, 0)}
st = mkstate(pieces, w_long)
acts = E.legal_actions(st, 0)
check('縦走・跳走 2マス先へ壁を越えて跳べる',
      bool([a for a in acts if a[0] == src and a[1] == far and a[2] == -1]))
plain_long = (0, 2, 1 << E.DEF, 0, 0)  # 《縦走》のみ
pieces = {src: plain_long, C(2, 6): E.mk_piece(1, 0)}
st = mkstate(pieces, w_long)
acts = E.legal_actions(st, 0)
check('縦走のみ 壁がある2マス先へは進めない',
      not [a for a in acts if a[0] == src and a[1] == far])

# --- 8. 名前と1文字表記 ---
check('跳走の名前', E.piece_name(E.mk_piece(0, E.CHO)) == '跳走')
check('爆壁・跳走の名前の序列',
      E.piece_name((0, 6, (1 << E.BAK) | (1 << E.CHO), 0, 0)) == '爆壁・跳走')
check('跳の1文字表記', E.NICK1[E.CHO] == '跳' and E.NICK1[E.BAK] == '爆')

# --- 9. ランダム対局スモーク (跳走・爆壁を含む初期配置) ---
rng = random.Random(20261210)
errors = 0
for g in range(40):
    st = E.new_state(rng)
    pieces = dict(st[0])
    cells = list(pieces.keys())
    for i, cell in enumerate(cells):
        side = pieces[cell][0]
        if i % 6 == 0:
            pieces[cell] = E.mk_piece(side, E.CHO)
        elif i % 6 == 1:
            pieces[cell] = E.mk_piece(side, E.BAK)
    st = (pieces, st[1], st[2], 0, 0, 0)
    n0 = len(st[0])
    removed = 0
    try:
        for _ply in range(300):
            side = st[5]
            acts = E.legal_actions(st, side, exclude_foul=True)
            if not acts:
                break
            a = rng.choice(acts)
            st, cap, _gone = E.apply_action(st, side, a)
            removed += len(cap)
            assert len(st[0]) + removed == n0
            if st[2] == 0 or E.winner(st[0], st[3], st[4], side) is not None:
                break
    except Exception:
        errors += 1
        import traceback; traceback.print_exc()
        break
check('ランダム対局スモーク 40局 (跳走・爆壁入り)', errors == 0)

print()
print('FAILED:', fails if fails else 'none')
sys.exit(1 if fails else 0)

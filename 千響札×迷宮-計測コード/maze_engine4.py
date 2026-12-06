# 千響札×迷宮 エンジン v4 (ver.1.4 裁定対応)
# 正本: ~/workspace/user/千響札×迷宮-ver1.3-2026-11-30.txt ＋ 2026-11-30 本人の合成裁定
# v3 (maze_engine3.py) からの差分は合成のみ:
#  ・与えるのは未強化の基本駒だけ・一度だけ・元の能力のみ (全能力の連鎖伝播なし)
#  ・受け取りは2回まで、能力は3つが限度 (無制限の積み上げなし)
# v2 (maze_engine2.py) からの差分:
#  ・合成(能力の譲渡): 自軍の駒のマスへ移動すると、移動元の駒は元のマスに留まり
#    自分の属性を移動先へ与える (能力は加算、与えた側は属性を失わない)。
#    与えられるのは一度だけ。一度与えた駒は受け取ることもできない。
#    一度合成に関わった駒同士はそれ以上合成できない。
#  ・反則負け: 全ての呼吸点を同時に消滅させた側の負け。
#    legal_actions(exclude_foul=True) ではそのような手を合法手から除外する。
#  ・縦走・横走の2マス移動は、途中の1マス目に他の駒があれば飛び越せずそこで止まる
#    (駒がいればそのマスで相駒ずらし/合成の判定)。壁は従来どおり両辺が条件。
#  ・八方の斜め経路は、壁だけでなく角のマスにいる他の駒にも塞がれる。
#    (強打の直線ずらしは v2 でも駒で止まる仕様だったので不変)
#  ・先壁(腐蝕): 移動前1枚 + 移動後と合わせて計0〜2枚。
#  ・相駒ずらしがパス扱いの場合も壁設置は通常通り
#    (= その場待機+壁設置の行動と等価であり、行動生成上は待機行動がそれを担う)。
# 2026-12-06 本人の定義による接敵処理の改訂 (実プレイで本人が発見):
#  ・接敵とは、自駒が相駒に隣接している状態を指す。自駒は相駒のマスへ
#    入らない。移動後に隣接した相駒をずらすかどうかは任意であり、
#    ずらしても自駒が相駒のいた位置へ移動することはない。
#  ・壁設置は常に自駒の場所 (移動先、合成時は移動元) の四方から判定する。
#    (旧処理は「自駒が相駒のマスへ入り、自駒がそのマスへ移動し、壁も
#     そのマス = 相駒のいた場所から判定する」モデルだった)
#  ・ずらし先は相駒の位置から計算する。強打は自駒のマスを通り抜けて
#    その後ろの空きマスへ置ける (止まることはできない)。八方の斜めは
#    角の経路が駒のあるマス (自駒のマスを含む) を通る場合は開かない。
#  ・action の disp は (ずらす相駒のマス * 49 + ずらし先) に符号化する。
# 2026-12-06 本人の定義の確定による接敵判定の再改訂 (実プレイで本人が発見):
#  ・接敵は、行動の開始時点で既に成立している状態である。移動によって
#    新たに接敵は作れない (移動後に隣接しても、その手番ではずらしは
#    発生しない。歩いて近づいた後に更に相駒まで動かせるのは間違い)。
#  ・開始時点で、間に空きがなければ (隣接していれば) 全ての駒が接敵できる。
#  ・横に1マス空いている相手には横走だけが、縦に1マス空いている相手には
#    縦走だけが接敵できる (横走は横2・縦1、縦走は縦2・横1 の移動の届く
#    範囲が、そのまま接敵の範囲になる)。他の駒は接敵できない。
#  ・ずらしの処理そのもの (ずらし先は相駒の位置から計算、壁設置は
#    自駒の場所から判定) は上の改訂のまま変えない。
#  ・追加の確定 (本人のおさらい): ずらしは「移動の代わり」に行う。
#    ずらしを選んだ時、自駒は動かない (disp >= 0 の手は dest = src)。
#    相手の駒を動かした後も、自駒の四方に壁を作ることは従来どおり
#    できる。合法手の構造は「移動して壁」か「ずらして壁」かになる。
#  ・その例外 (本人の補足): 横走・縦走の能力を持つ駒は、必ずしも
#    自駒が動かないわけではない。自駒の移動とずらしが両立する。
#  ・先壁と接敵の順序 (2026-12-06 本人の裁定): 先壁で壁を作ったら、
#    接敵出来ない。接敵の判定は先壁を置いた後の盤面で行う
#    (自駒と相駒の間の辺に先壁を置けば、その手番ではその相駒に
#    接敵しない)。先壁を置かない場合は開始時点の配置どおり。
#    legal_actions では pre の選択ごとに contact_cells を w1
#    (先壁適用後の壁) で計算する。
#
# 駒の表現: piece = (side, base, attrs_mask, gave, partners_mask)
#   side: 0/1, base: 0..5 (攻撃/溜撃/防御/重鎧/対策/腐蝕), attrs_mask: 能力の集合 (bit)
#   gave: 1 なら既に属性を与えた, partners_mask: 合成に関わった相手の base の集合
# state = (pieces: dict cell->piece, walls: int, vents_mask: int, taken0, taken1, turn)
import random
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine2 import NB, LONG2, MANH, VENT_CELLS, VENT_MASK0, VENT_SET, components, _edge_bit

N = 7
NAMES = ['攻撃', '溜撃', '防御', '重鎧', '対策', '腐蝕']
NICK = ['強打', '八方', '縦走', '横走', '双壁', '先壁']
ATK, CHG, DEF, ARM, CNT, COR = range(6)
CENTER = 24  # (3,3) 0-indexed = (列4,行4)

# DIAG2[cell] = [(target, bitA1, bitA2, bitB1, bitB2, cornerA, cornerB)]
#   経路A: cell -> cornerA -> target / 経路B: cell -> cornerB -> target
DIAG2 = []
for _cell in range(49):
    _r, _c = divmod(_cell, N)
    _lst = []
    for _dr, _dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        _nr, _nc = _r + _dr, _c + _dc
        if 0 <= _nr < N and 0 <= _nc < N:
            _t = _nr * N + _nc
            _va = (_r + _dr) * N + _c
            _vb = _r * N + (_c + _dc)
            _lst.append((_t,
                         _edge_bit(min(_cell, _va), max(_cell, _va)),
                         _edge_bit(min(_va, _t), max(_va, _t)),
                         _edge_bit(min(_cell, _vb), max(_cell, _vb)),
                         _edge_bit(min(_vb, _t), max(_vb, _t)),
                         _va, _vb))
    DIAG2.append(_lst)

ALL_EDGES = []
for _a in range(49):
    for _b, _bit in NB[_a]:
        if _a < _b:
            ALL_EDGES.append((_a, _b, _bit))

def mk_piece(side, base):
    return (side, base, 1 << base, 0, 0)

def piece_name(p):
    return '・'.join(NICK[i] for i in range(6) if (p[2] >> i) & 1)

def piece_attrs(p):
    return [i for i in range(6) if (p[2] >> i) & 1]

# ---------------- 初期配置 (v2 と同じ基準) ----------------

def gen_walls(pieces):
    walls = 0
    cells = list(pieces.keys())
    for i, a in enumerate(cells):
        sa = pieces[a][0]
        for b in cells[i + 1:]:
            if pieces[b][0] == sa:
                continue
            d = MANH[a][b]
            if d == 1:
                walls |= _edge_bit(min(a, b), max(a, b))
            elif d == 2:
                for m, _bit in NB[a]:
                    if MANH[m][b] == 1:
                        walls |= _edge_bit(min(a, m), max(a, m))
                        walls |= _edge_bit(min(m, b), max(m, b))
    return walls

def generate(rng, max_attempt=300):
    allcells = list(range(49))
    pieces = None
    walls = 0
    for _attempt in range(max_attempt):
        pieces = None
        for _t in range(400):
            chosen = rng.sample(allcells, 12)
            ok = True
            for s in (0, 1):
                mine = chosen[s * 6:(s + 1) * 6]
                for i in range(6):
                    for j in range(i + 1, 6):
                        if MANH[mine[i]][mine[j]] < 3:
                            ok = False
            if ok:
                pieces = {cell: mk_piece(0 if idx < 6 else 1, idx % 6)
                          for idx, cell in enumerate(chosen)}
                break
        if pieces is None:
            continue
        walls = gen_walls(pieces)
        success = False
        for _rep in range(500):
            comp, _sizes, vc = components(walls, VENT_MASK0)
            bad = None
            for cell in pieces:
                has_open = False
                for _nb, bit in NB[cell]:
                    if not (walls & bit):
                        has_open = True
                        break
                if not has_open or vc[comp[cell]] == 0:
                    bad = cell
                    break
            if bad is None:
                success = True
                break
            piece = pieces.pop(bad)
            side = piece[0]
            cands = [c for c in allcells if c not in pieces]
            rng.shuffle(cands)
            placed = None
            for cd in cands:
                good = True
                for c2, pp in pieces.items():
                    if pp[0] == side and MANH[cd][c2] < 3:
                        good = False
                        break
                if good:
                    placed = cd
                    break
            if placed is None:
                break
            pieces[placed] = piece
            walls = gen_walls(pieces)
        if success:
            return pieces, walls
    return pieces, walls

def new_state(rng):
    pieces, walls = generate(rng)
    return (pieces, walls, VENT_MASK0, 0, 0, 0)

# 区切り壁ありの初期配置 (2026-12-06 本人の案で追加):
# 通常の初期配置に、上から3行目と4行目の間の横の境目の壁7本を
# 最初から加えた形。盤は上3行x7列と下4行x7列の2領域に分かれる。
# 駒の割り当ては通常と同じ (generate の結果に壁を足すだけ)。
DIVIDE_WALLS = 0
for _c in range(N):
    DIVIDE_WALLS |= _edge_bit(2 * N + _c, 3 * N + _c)

def _start_healthy(pieces, walls):
    """初期配置の健全性: 全駒に開いた扉があり、呼吸点2つ以上を含む
    領域にいること (settle で即座に取り除かれる駒が無いこと)。
    通常の開始局面が実質満たしている条件を、区切りありでも保つ。"""
    comp, _sizes, vc = components(walls, VENT_MASK0)
    for cell in pieces:
        has_open = False
        for _nb, bit in NB[cell]:
            if not (walls & bit):
                has_open = True
                break
        if not has_open or vc[comp[cell]] < 2:
            return False
    return True

def new_state_divided(rng, max_attempt=300):
    pieces, walls = None, 0
    for _attempt in range(max_attempt):
        pieces, walls = generate(rng)
        if pieces is None:
            continue
        w2 = walls | DIVIDE_WALLS
        if _start_healthy(pieces, w2):
            return (pieces, w2, VENT_MASK0, 0, 0, 0)
    return (pieces, walls | DIVIDE_WALLS, VENT_MASK0, 0, 0, 0)

def winner(pieces, t0, t1, just):
    taken = (t0, t1)
    counts = [0, 0]
    for p in pieces.values():
        counts[p[0]] += 1
    for s in (just, 1 - just):
        if taken[s] >= 4 or counts[1 - s] == 0:
            return s
    return None

# ---------------- 移動・ずらし ----------------

def move_dests(walls, pieces, src, attrs):
    dests = [src]
    for nb, bit in NB[src]:
        if not (walls & bit):
            dests.append(nb)
    for mid, b1, b2, d2, ax in LONG2[src]:
        if ax == 'v' and not (attrs >> DEF) & 1:
            continue
        if ax == 'h' and not (attrs >> ARM) & 1:
            continue
        if (walls & b1) or (walls & b2):
            continue
        if mid in pieces:
            continue  # v1.3: 途中の駒は飛び越せない (そのマスで判定する)
        dests.append(d2)
    return dests

def contact_cells(walls, pieces, src, p):
    """行動開始時点で自駒 (src の駒 p) が接敵している相駒のマス一覧。
    接敵は開始時点で既に成立している状態であり、範囲は移動の届く範囲
    そのもの (move_dests の到達可能マスにいる相駒):
    ・四方の隣接 (壁なし) は全ての駒が接敵できる。
    ・横に1マス空いた先の相駒には横走だけ、縦に1マス空いた先の相駒には
      縦走だけが接敵できる (間のマスが空きで、壁がない場合のみ。
      move_dests が間の駒・壁で2マス先を閉じるのと正確に対応する)。
    walls は判定する盤面の壁を渡す。先壁を持つ駒については、呼び出し側
    (legal_actions) が先壁を置いた後の壁を渡す (本人の裁定:
    先壁で壁を作ったら接敵出来ない)。"""
    side = p[0]
    out = []
    for c in move_dests(walls, pieces, src, p[2]):
        if c == src:
            continue
        q = pieces.get(c)
        if q is not None and q[0] != side:
            out.append(c)
    return out

def disp_targets(pieces, walls, mover_cell, opp_cell, attrs):
    """接敵時のずらし先候補 (2026-12-06 本人の定義で改訂)。
    接敵とは、行動開始時点で自駒が相駒に届く範囲にいる状態を指す。
    ずらしは相駒の位置 (opp_cell) から計算する。pieces は自駒が
    mover_cell にいる配置として渡す (通常の駒のずらしでは開始時点の
    配置そのまま、横走・縦走の駒が移動と両立させる場合は移動後の配置)。
    ・強打: 四方へ最大2マス。自駒のマスは通り抜けられるが止まれない
      (空・自・相 と並んだ時、相は自の後ろの空に置かれる)。
      他の駒があるマスには止まれず、通り抜けもできない。
    ・基本: 四方へ1マス。空きマスのみ。
    ・八方: 斜め1マスも可。角の経路が駒のあるマス (自駒のマスを含む)
      を通る場合は、その経路では斜めは開かない。"""
    out = []
    if (attrs >> ATK) & 1:
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cur = opp_cell
            for _step in range(2):
                cr, cc = divmod(cur, N)
                nr, nc = cr + dr, cc + dc
                if not (0 <= nr < N and 0 <= nc < N):
                    break
                t = nr * N + nc
                if walls & _edge_bit(min(cur, t), max(cur, t)):
                    break
                if t in pieces:
                    if t == mover_cell:
                        cur = t  # 自駒のマスは通り抜けるだけ (止まれない)
                        continue
                    break
                out.append(t)
                cur = t
    else:
        for nb, bit in NB[opp_cell]:
            if walls & bit:
                continue
            if nb in pieces:
                continue
            out.append(nb)
    if (attrs >> CHG) & 1:
        for t, a1, a2, b1, b2, va, vb in DIAG2[opp_cell]:
            if t in pieces:
                continue
            # 角のマスに駒がいる経路は塞がれる (自駒のマスも含む)
            route_a = (not (walls & a1)) and (not (walls & a2)) and (va not in pieces)
            route_b = (not (walls & b1)) and (not (walls & b2)) and (vb not in pieces)
            if route_a or route_b:
                out.append(t)
    return out

# ---------------- 合成 ----------------

def can_synth(giver, receiver):
    # ver.1.4 裁定 (2026-11-30 本人):
    # ・与えることができるのは、まだ［強化］されていない基本駒だけ
    #   (一度も受けておらず、一度も与えていない駒)。上位駒は与えられない。
    # ・与えるのは一度だけ、しかも元の能力のみ (apply_action 側で base のみ渡す)。
    # ・［強化］を行った駒は、再度［強化］することも、されることもできない。
    # ・受けられるのは2回まで、能力は3つが限度。
    if giver[3]:
        return False  # 与えられるのは一度だけ
    if giver[2] != (1 << giver[1]):
        return False  # 受けたことのある駒 (上位・超越) は与えられない
    if receiver[3]:
        return False  # 一度与えた駒は受け取ることもできない
    if bin(receiver[2]).count("1") >= 3:
        return False  # 受け取りは2回まで、能力3つが限度
    if (giver[4] >> receiver[1]) & 1:
        return False  # 一度合成に関わった駒同士はそれ以上合成できない
    if (receiver[4] >> giver[1]) & 1:
        return False
    return True

# ---------------- 壁 ----------------

def _wall_subsets(open_bits, maxn):
    opts = [0]
    if maxn >= 1:
        opts.extend(open_bits)
    if maxn >= 2:
        for i in range(len(open_bits)):
            for j in range(i + 1, len(open_bits)):
                opts.append(open_bits[i] | open_bits[j])
    return opts

_FOUL_CACHE = {}

def is_foul_walls(walls, vents_mask):
    """その壁配置で全ての呼吸点が同時に消滅するか (反則負けになるか)"""
    key = (walls, vents_mask)
    r = _FOUL_CACHE.get(key)
    if r is not None:
        return r
    _comp, _sizes, vc = components(walls, vents_mask)
    foul = True
    for v in VENT_CELLS:
        if (vents_mask >> v) & 1:
            if vc[_comp[v]] >= 2:
                foul = False
                break
    _FOUL_CACHE[key] = foul
    return foul

# ---------------- 合法手 ----------------

def legal_actions(state, side, exclude_foul=False):
    """action = (src, dest, disp, pre_bit, wall_bits)
       dest = 自駒の移動先 (相駒のマスには入らない)
       disp = -1: ずらし無し / -2: 合成 (dest は受け手のマス)
              >=0: ずらし (disp = ずらす相駒のマス * 49 + ずらし先)
       壁設置は常に自駒の場所 (dest、合成時は src) の四方から選ぶ。
       合法手の構造は「移動して壁」か「ずらして壁」かである:
       ずらしは移動の代わりに行うもので、ずらしを選んだ手では
       原則として自駒は動かない (disp >= 0 の手は dest = src)。
       例外は横走・縦走の能力を持つ駒で、この駒は自駒の移動と
       ずらしが両立する (disp >= 0 でも dest != src になり得る)。
       ずらしの対象は、行動開始時点で接敵していた相駒だけである
       (接敵の範囲は contact_cells を参照。移動後に隣接しても
        その手番ではずらせるようにはならない)。
       ずらしは任意であり、接敵していても「ずらさない」手が常に存在する。"""
    pieces, walls, _vents, _t0, _t1, _turn = state
    acts = []
    for src, p in pieces.items():
        if p[0] != side:
            continue
        attrs = p[2]
        has_cor = (attrs >> COR) & 1
        has_cnt = (attrs >> CNT) & 1
        # 横走・縦走の駒は、ずらしの「自駒は動かない」の例外
        has_long = ((attrs >> DEF) & 1) or ((attrs >> ARM) & 1)
        maxpost = 2 if has_cnt else 1
        pre_opts = [0]
        if has_cor:
            for _nb, bit in NB[src]:
                if not (walls & bit):
                    pre_opts.append(bit)
        for pre in pre_opts:
            w1 = walls | pre
            # 接敵は行動開始時点の状態で決まる (移動では新たに作れない)。
            # 判定は先壁を置いた後の盤面 (w1) で行う: 先壁を自駒と
            # 相駒の間の辺に置けば、その相駒には接敵しない (本人の裁定)
            contacts = contact_cells(w1, pieces, src, p)
            pre_n = 1 if pre else 0
            post_max = min(maxpost, 2 - pre_n) if has_cor else maxpost
            for dest in move_dests(w1, pieces, src, attrs):
                occ = pieces.get(dest) if dest != src else None
                if occ is not None and occ[0] == side:
                    # 合成: 移動元は留まり、壁は移動元 (src) の四方に置く
                    if can_synth(p, occ):
                        open_bits = [bit for _nb, bit in NB[src] if not (w1 & bit)]
                        for wb in _wall_subsets(open_bits, post_max):
                            acts.append((src, dest, -2, pre, wb))
                    continue
                if occ is not None:
                    # 相駒のマスには入らない
                    continue
                # 壁設置は自駒の場所 (dest) の四方から選ぶ
                open_bits = [bit for _nb, bit in NB[dest] if not (w1 & bit)]
                wsubs = _wall_subsets(open_bits, post_max)
                for wb in wsubs:
                    acts.append((src, dest, -1, pre, wb))
                # 例外: 横走・縦走の駒は移動とずらしが両立する。
                # 開始時点で接敵していた相駒を、移動先からずらせる。
                if contacts and has_long:
                    moved = dict(pieces)
                    del moved[src]
                    moved[dest] = p
                    for opp in contacts:
                        for t in disp_targets(moved, w1, dest, opp, attrs):
                            for wb in wsubs:
                                acts.append((src, dest, opp * (N * N) + t, pre, wb))
            # ずらし: 原則として移動の代わりに行う (自駒は動かない、
            # dest = src)。対象は開始時点で接敵していた相駒だけ。
            # ずらした後も、自駒の四方へ壁を作ることは従来どおりできる。
            # (横走・縦走の駒は上の例外側で生成するため、ここでは扱わない)
            if contacts and not has_long:
                open_bits = [bit for _nb, bit in NB[src] if not (w1 & bit)]
                wsubs = _wall_subsets(open_bits, post_max)
                for opp in contacts:
                    for t in disp_targets(pieces, w1, src, opp, attrs):
                        for wb in wsubs:
                            acts.append((src, src, opp * (N * N) + t, pre, wb))
    if exclude_foul:
        filtered = [a for a in acts
                    if not is_foul_walls(walls | a[3] | a[4], state[2])]
        if filtered:
            acts = filtered
    return acts

# ---------------- 生存確認・適用 ----------------

def settle(pieces, walls, vents_mask, t0, t1):
    comp, _sizes, vc = components(walls, vents_mask)
    gone = [v for v in VENT_CELLS if (vents_mask >> v) & 1 and vc[comp[v]] <= 1]
    if gone:
        for v in gone:
            vents_mask &= ~(1 << v)
    captured = []
    dead = [cell for cell in pieces if vc[comp[cell]] < 2]
    for cell in dead:
        p = pieces.pop(cell)
        captured.append((cell, p))
        if p[0] == 0:
            t1 += 1
        else:
            t0 += 1
    return pieces, vents_mask, t0, t1, captured, gone

def apply_action(state, side, action):
    pieces, walls, vents_mask, t0, t1, _turn = state
    src, dest, disp, pre, wb = action
    pieces = dict(pieces)
    p = pieces[src]
    if disp == -2:  # 合成: 移動元は留まり、属性を受け手へ与える (与えた側は失わない)
        r = pieces[dest]
        pieces[dest] = (r[0], r[1], r[2] | (1 << p[1]), r[3], r[4] | (1 << p[1]))
        pieces[src] = (p[0], p[1], p[2], 1, p[4] | (1 << r[1]))
    elif disp >= 0:  # ずらし: 原則として移動の代わりであり、自駒は
        # 動かない (dest = src)。ただし横走・縦走の駒は例外で、移動と
        # 両立する (dest != src になり得る)。開始時に接敵した相駒だけが
        # opp から t へ動く
        opp, t = divmod(disp, N * N)
        e = pieces.pop(opp)
        del pieces[src]
        pieces[t] = e
        pieces[dest] = p
    elif dest != src:
        del pieces[src]
        pieces[dest] = p
    walls2 = walls | pre | wb
    pieces, vents_mask, t0, t1, captured, gone = settle(pieces, walls2, vents_mask, t0, t1)
    nstate = (pieces, walls2, vents_mask, t0, t1, 1 - side)
    return nstate, captured, gone

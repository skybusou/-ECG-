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
# 2026-12-08 本人の確定による接敵の根本訂正と ver.2.1 への書き直し:
#  ・接敵とは、移動した後に、移動先で相手の駒と接している事を指す。
#    行動の開始時点で接敵しているかの判定は無い (従来の「開始時点で
#    成立している状態」という定義は誤りだったと本人が訂正)。
#  ・通常の駒は移動とずらしが両立しない (ずらしは移動の代わり。
#    その場で隣接している相駒をずらす)。《横走》《縦走》とその能力を
#    引き継いだ駒が特別で、移動した先で接した相駒をずらせる。相駒の
#    マス自体も移動先になり、そのマスへ移動する事が接敵になる。
#  ・ずらした後、自駒は相駒のあった位置へ移動する。その後に壁を置く
#    (壁設置は相駒のあったマスの四方から判定する。全ての駒に共通)。
#  ・接敵が可能なのは、接敵した駒を実際に移動させられる時だけ
#    (ずらし先が無い相駒には接敵行為が出来ず、そのマスへの進入も
#    生成しない)。
#  ・ずらし先の原則は、相駒から見て移動可能な四方か、自分のマスの
#    後ろ (通り抜け先)。《強打》は自分の方向を除く3方へ1マスでも
#    2マスでも押し出せ、後ろ方向も後ろと更に先の2マス目まで。
#    《八方》は斜めを含む八方へ1マス、自分の後ろとその左右
#    (斜め後ろ) にも置ける。
#  ・旧来の軸またぎ接敵 (ver.1.10) と1マス越し接敵の枠組み
#    (contact_cells / gap_mid_cell) は新定義では不要となり、削除した。
#
# 2026-12-08 本人自身の手による正本 ver.2.2 への追随 (同日、ver.2.1 から差し替え):
#  ・《縦走》《横走》の接敵は、相駒のマス自体に被さる (入る) 事だけが
#    接敵になる。移動先で相駒に隣接しただけでは接敵にならない
#    (ver.2.1 の隣接接敵は廃止)。
#  ・被さった後のずらしは必ず行う。ずらし先は相駒の四方1マスで、
#    自駒が通ってきた側のマス (隣接進入なら元のマス、直線2マス進入
#    なら間のマス) も含む。《縦走》《横走》は相駒を2マス先へは
#    ずらせない (《強打》を持つ場合も、進入のずらしは1マスまで)。
#    《八方》を持つ場合は斜め1マスも候補になる (角の二経路判定は
#    通常のずらしと同じ)。
#  ・通常の駒のずらし (移動の代わり、その場で隣接する相駒) は
#    ver.2.1 のまま。接敵の定義は「相駒をずらせる状態のことで、
#    ずらしを行う時に成立する」。
#
# 駒の表現: piece = (side, base, attrs_mask, gave, partners_mask)
#   side: 0/1, base: 0..5 (攻撃/溜撃/防御/重鎧/対策/腐蝕), attrs_mask: 能力の集合 (bit)
#   gave: 1 なら既に属性を与えた, partners_mask: 合成に関わった相手の base の集合
# 2026-12-07 ver.1.8 裁定対応 (実プレイで本人が発見した2件のバグへの対処):
#  ・分断デッドロック: 壁で両軍が互いに行き来できなくなった状態を
#    検知する仕組みが無く、対戦が膠着していた。本人の裁定は2段階:
#    第1に行き来不能になったら残った駒の数が多い陣営の勝ち、第2に
#    同数なら閉じた陣営の負け (戦意喪失)。「閉じた陣営」の定義は
#    「初めて行き来出来なくなった (移動しても何も変えられなくなった)
#    陣営の、前の陣営」であり、分断を初めて成立させた手の実行者が
#    それに当たる (separation_result を参照)。
#  ・縦走・横走の1マス越し接敵: 判定だけ接敵となり自駒が元のマスから
#    動かず、壁の設置も移動前の四方で判定されていた。本人の裁定:
#    直し方は「動いてから、相手の駒をずらす」。1マス越しの接敵では
#    間のマス (相駒に隣接する位置) へ動いてからずらす形に限定し、
#    留まってのずらしと、他のマスへ動いてのずらしはできない
#    (legal_actions の gap_mid_cell による制限を参照)。
# 2026-12-08 本人の裁定による、ずらしの通り抜けの拡張 (実プレイで本人が発見):
#  ・通り抜けは《強打》だけの能力ではない。どの駒でも、相駒から見た
#    直線の先に自駒がある場合、そのマスを通り抜けて真っ直ぐ後ろの
#    空きマスへ相駒を置ける (自駒のマス自体には止まれない。後ろの
#    マスが盤内で、辺に壁がなく、空きの時だけ)。自駒以外の駒は
#    通り抜けられない。スペース側の修正 (修正記録 項目19) と同形。
# 2026-12-08 本人の承認による接敵の拡張 (ver.1.10。実プレイで本人が発見):
#  ・《縦走》《横走》のどちらかを持つ駒は、持っていない側の軸でも、
#    間のマスが空きで両辺 (自駒→間のマス、間のマス→相駒) に壁が
#    なければ、直線2マス先の相手を1マス越し接敵として扱う。
#    ずらしは従来どおり間のマスへ移動する手に限る (留まったままの
#    ずらしは無し)。駒の移動範囲そのものは変えない (縦走が横に
#    2マス動けるようにはならない)。先にスペース側へ実装された形と
#    同形 (contact_cells の追加分と gap_mid_cell の条件緩和)。
# 2026-12-08 本人の裁定による新しい勝ち方「封殺勝ち」:
#  ・行き来できない空間が出来て、片側が一方の陣営の駒のみ・もう一方が
#    混合 (片側陣営の駒が少なくとも1つ混じっている。完全に分かれた
#    分断 = 判定勝ち・判定負けの状態ではない) になった時、片側陣営
#    のみの空間の駒の数と、混合側の相手の駒の数を比べて、4対3以下
#    または5対4以下の2通りのどちらかなら片側陣営の封殺勝ち。
#    混合側の陣営は駒が減ることはあっても増えることがなく、4駒取りに
#    届かないため勝ち目がない (blockade_result を参照)。
#  ・併せて、実装済みの分断の決着 (separation_result) は「判定勝ち」
#    「判定負け」と呼ぶことが決まった (名前付けのみで判定は不変)。
#
# state = (pieces: dict cell->piece, walls: int, vents_mask: int, taken0, taken1, turn)
import random
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine2 import NB, LONG2, MANH, VENT_CELLS, VENT_MASK0, VENT_SET, components, _edge_bit

N = 7
NAMES = ['攻撃', '溜撃', '防御', '重鎧', '対策', '腐蝕']
NICK = ['強打', '八方', '縦走', '横走', '双壁', '先壁', '爆壁']
ATK, CHG, DEF, ARM, CNT, COR = range(6)
BAK = 6  # 《爆壁》 (駒の編集で入れ替える駒。壁を破壊して進む)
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
    return '・'.join(NICK[i] for i in range(7) if (p[2] >> i) & 1)

def piece_attrs(p):
    return [i for i in range(7) if (p[2] >> i) & 1]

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
        # 自軍の駒同士は4歩以上離れる (ver.2.12 第4節)。条件を満たす
        # 配置は一様サンプリングでは滅多に得られないため、置けるマス
        # から1つずつランダムに選ぶ構成的な配置にする
        for _t in range(200):
            chosen = []
            ok = True
            for idx in range(12):
                own = chosen[6:idx] if idx >= 6 else chosen[:idx]
                cands = [c for c in allcells if c not in chosen
                         and all(MANH[c][o] >= 4 for o in own)]
                if not cands:
                    ok = False
                    break
                chosen.append(rng.choice(cands))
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
                    if pp[0] == side and MANH[cd][c2] < 4:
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
    # 双方が同一の処理で4点以上に到達した場合は、得点の多い陣営の
    # 勝ち。同点なら、その手番を実行した陣営の負け (ver.2.12 第8節)
    if taken[0] >= 4 and taken[1] >= 4:
        if taken[0] != taken[1]:
            return 0 if taken[0] > taken[1] else 1
        return 1 - just
    for s in (just, 1 - just):
        if taken[s] >= 4 or counts[1 - s] == 0:
            return s
    return None

def separation_result(state, mover):
    """分断の検知と決着 (2026-12-07 本人の裁定、ルール正本 ver.1.8 第8節)。
    壁によって両軍の駒が互いに行き来できなくなった状態 (= どの連結成分
    にも両軍の駒が共存していない状態) であれば勝者を返す。
    駒は開いた扉の上しか移動・ずらしができず、壁は増える一方なので、
    一度分断が成立すれば二度と解けることはない。したがって「分断が
    初めて成立した手」は一局の中で一意に定まり、その実行者が
    「閉じた陣営」になる:
      ・壁で完成した場合: 最後の壁を置いた手の実行者が閉じた側。
      ・取得で完成した場合: 共有領域から相手の最後の駒を取り除いた
        手の実行者が閉じた側。
    どちらの場合も、分断成立の直後に手番となる側が「移動しても何も
    変えられなくなった陣営」であり、その前の陣営 (= 実行者) が
    定義の指す「閉じた陣営」に一致する。
    戻り値: None (分断なし) または (勝者, 理由)
      理由 'majority': 残った駒の数が多い陣営の勝ち (第1段階)
      理由 'closed':   同数のため閉じた陣営 (mover) の負け (第2段階)
    呼び出し側は、通常の勝敗 (winner) と反則負け (全呼吸点の消滅) を
    先に判定すること。"""
    pieces, walls, vents_mask, _t0, _t1, _turn = state
    if not pieces:
        return None
    comp, _sizes, _vc = components(walls, vents_mask)
    sides_in_comp = {}
    counts = [0, 0]
    for cell, p in pieces.items():
        counts[p[0]] += 1
        sset = sides_in_comp.get(comp[cell])
        if sset is None:
            sides_in_comp[comp[cell]] = {p[0]}
        else:
            sset.add(p[0])
    for sset in sides_in_comp.values():
        if len(sset) == 2:
            return None  # 共存する領域がある = まだ行き来できる
    if counts[0] != counts[1]:
        return (0 if counts[0] > counts[1] else 1), 'majority'
    return (1 - mover), 'closed'

def blockade_result(state):
    """封殺勝ちの判定 (2026-12-08 本人の裁定)。
    行き来できない空間が出来て、片方の空間が片側陣営の駒のみに
    なり、もう一方が混合の空間 (両軍の駒が共存し、片側陣営の駒が
    少なくとも1つ混じっている) になった時、その片側陣営について:
      ・片側陣営のみの空間の駒が4つで、混合側の相手の駒が3以下
      ・片側陣営のみの空間の駒が5つで、混合側の相手の駒が4以下
    のどちらかなら、片側陣営の封殺勝ち。混合側の陣営は、駒が減る
    ことはあっても増えることがなく、4駒取りに届かないため、
    何をしても勝ち目がない。
    「混合側の相手の駒の数」は、相手の駒の総数で数える。相手の駒は
    片側陣営のみの空間には存在せず、相手だけの空間が別に分かれる
    局面は呼吸点の数 (5つ) の制約から実戦では生じないため、実戦では
    「相手の駒は全て混合側にある」形と一致する。
    戻り値: None (封殺なし) または (勝者, 'blockade')
    呼び出し側は、通常の勝敗 (winner) と反則負け (全呼吸点の消滅) を
    先に判定すること。混合の空間が1つも無い完全な分断は
    separation_result (判定勝ち・判定負け) の領分であり、ここでは
    None を返す (両者は排他)。"""
    pieces, walls, vents_mask, _t0, _t1, _turn = state
    if not pieces:
        return None
    comp, _sizes, _vc = components(walls, vents_mask)
    counts_by_comp = {}
    totals = [0, 0]
    for cell, p in pieces.items():
        totals[p[0]] += 1
        cc = counts_by_comp.get(comp[cell])
        if cc is None:
            counts_by_comp[comp[cell]] = cc = [0, 0]
        cc[p[0]] += 1
    has_mixed = False
    for a, b in counts_by_comp.values():
        if a > 0 and b > 0:
            has_mixed = True
            break
    if not has_mixed:
        return None  # 混合の空間が無い = 完全な分断であり、封殺ではない
    for s in (0, 1):
        pure = 0
        for cc in counts_by_comp.values():
            if cc[1 - s] == 0 and cc[s] > pure:
                pure = cc[s]
        opp = totals[1 - s]
        if (pure == 4 and opp <= 3) or (pure == 5 and opp <= 4):
            return s, 'blockade'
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

def disp_targets(pieces, walls, mover_cell, opp_cell, attrs):
    """接敵時のずらし先候補 (ver.2.1、2026-12-08 本人の確定形)。
    接敵とは、移動した後に、移動先で相駒と接している事を指す。
    ずらし先は相駒の位置 (opp_cell) から計算する。pieces は自駒が
    mover_cell にいる配置として渡す (通常の駒は開始位置、横走・縦走の
    駒は移動先、相駒のマスへ進入する場合は進入直前の隣接マス)。
    mover_cell と opp_cell は四方に隣接し、間の辺に壁がない前提。
    ・基本: 相駒から見て移動可能な四方のいずれか (盤内・辺に壁なし・
      空き)。自分のマスの方向は、自分のマスを通り抜けた真っ直ぐ
      後ろの空きマスだけが候補になる (自駒のマス自体には止まれない)。
      自駒以外の駒は通り抜けられない。
    ・強打: 自分の駒のある方向を除く3方へ、1マスでも2マスでも
      押し出せる (2マス目は、1マス目が空いていて辺に壁がない場合
      のみ)。自分の後ろの方向も同様に、自分の後ろと、その更に先の
      2マス目まで置ける。
    ・八方: 斜め1マスも可。角の経路が駒のあるマス (自駒のマスを含む)
      を通る場合は、その経路では斜めは開かない。加えて、自分の
      後ろの左右 (自駒のマスから見た斜め後ろ) にも置ける。斜め後ろの
      経路判定は自駒のマスからの斜めと同じ (角の二経路のうち壁や
      駒のない経路が1つでもあれば通れる)。
    候補が空なら、その相駒への接敵行為は出来ない (legal_actions 側で
    ずらし手そのものを生成しない)。"""
    out = []
    orr, occ = divmod(opp_cell, N)
    mrr, mcc = divmod(mover_cell, N)
    dr = mrr - orr  # 相駒から自駒への方向 (四方の単位ベクトル)
    dc = mcc - occ
    if (attrs >> ATK) & 1:
        for drr, dcc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (drr, dcc) == (dr, dc):
                continue  # 自分の駒のある方向は押し出しの対象外
            cur = opp_cell
            for _step in range(2):
                cr, cc = divmod(cur, N)
                nr, nc = cr + drr, cc + dcc
                if not (0 <= nr < N and 0 <= nc < N):
                    break
                t = nr * N + nc
                if walls & _edge_bit(min(cur, t), max(cur, t)):
                    break
                if t in pieces:
                    break  # 他の駒があるマスには止まれず、通り抜けもできない
                out.append(t)
                cur = t
        # 自分の後ろと、その更に先の2マス目 (自分のマスは通り抜ける)
        br, bc = mrr + dr, mcc + dc
        if 0 <= br < N and 0 <= bc < N:
            b = br * N + bc
            if b not in pieces and not (
                    walls & _edge_bit(min(mover_cell, b), max(mover_cell, b))):
                out.append(b)
                br2, bc2 = br + dr, bc + dc
                if 0 <= br2 < N and 0 <= bc2 < N:
                    b2 = br2 * N + bc2
                    if b2 not in pieces and not (
                            walls & _edge_bit(min(b, b2), max(b, b2))):
                        out.append(b2)
    else:
        for nb, bit in NB[opp_cell]:
            if walls & bit:
                continue
            if nb in pieces:
                if nb == mover_cell:
                    # 自分のマスは通り抜けられる (止まれない)。
                    # 真っ直ぐ後ろの空きマスが候補になる。
                    br, bc = mrr + dr, mcc + dc
                    if 0 <= br < N and 0 <= bc < N:
                        t = br * N + bc
                        if t not in pieces and not (
                                walls & _edge_bit(min(nb, t), max(nb, t))):
                            out.append(t)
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
        # 自分の斜め後ろ: 自駒のマスから見て、相駒と反対側の斜め
        for t, a1, a2, b1, b2, va, vb in DIAG2[mover_cell]:
            tr, tc = divmod(t, N)
            if dr != 0:
                if tr - mrr != dr:
                    continue
            elif tc - mcc != dc:
                continue
            if t in pieces:
                continue
            route_a = (not (walls & a1)) and (not (walls & a2)) and (va not in pieces)
            route_b = (not (walls & b1)) and (not (walls & b2)) and (vb not in pieces)
            if route_a or route_b:
                out.append(t)
    return out

def entry_targets(pieces_after, walls, opp_cell, attrs):
    """被さり (進入) 時のずらし先候補 (ver.2.2)。
    pieces_after は自駒が相駒のマス (opp_cell) にいる配置として渡す
    (相駒は取り除いてある)。自駒が通ってきた側のマスは、この配置では
    空いているため、通常の四方の候補にそのまま含まれる。
    ・四方1マス (盤内・辺に壁なし・空き)。
    ・《八方》を持つ場合は斜め1マスも候補 (角の二経路のうち、壁や
      駒のない経路が1つでもあれば通れる。通常のずらしと同じ判定)。
    ・原則として2マス先へはずらせない。ただし《強打》を併せ持つ
      白駒は、四方のいずれにも1マスでも2マスでもずらせる (四方は
      対等で、自分の方向を除く制限は白駒には適用しない。ver.2.7) (《強打》の2マス押し出し、通り抜けの
      2マス先は、進入のずらしには使わない)。"""
    out = []
    if (attrs >> ATK) & 1:
        # 《強打》を併せ持つ白駒は、四方のいずれにも1マスでも2マスでも
        # ずらせる (四方は対等で、通ってきた側も同様。ver.2.7)
        orr, occ = divmod(opp_cell, N)
        for drr, dcc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cur = opp_cell
            for _step in range(2):
                cr, cc = divmod(cur, N)
                nr, nc = cr + drr, cc + dcc
                if not (0 <= nr < N and 0 <= nc < N):
                    break
                t = nr * N + nc
                if walls & _edge_bit(min(cur, t), max(cur, t)):
                    break
                if t in pieces_after:
                    break
                out.append(t)
                cur = t
    else:
        for nb, bit in NB[opp_cell]:
            if walls & bit:
                continue
            if nb in pieces_after:
                continue
            out.append(nb)
    if (attrs >> CHG) & 1:
        for t, a1, a2, b1, b2, va, vb in DIAG2[opp_cell]:
            if t in pieces_after:
                continue
            route_a = (not (walls & a1)) and (not (walls & a2)) and (va not in pieces_after)
            route_b = (not (walls & b1)) and (not (walls & b2)) and (vb not in pieces_after)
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
       dest = 自駒の最終位置 (通常の移動は移動先、合成は受け手のマス、
              ずらしは相駒のあったマス)
       disp = -1: ずらし無し / -2: 合成 (dest は受け手のマス)
              >=0: ずらし (disp = ずらす相駒のマス * 49 + ずらし先)
       ver.2.2 の接敵モデル (2026-12-08 本人自身の正本):
       ・接敵とは、相駒をずらせる状態のことで、ずらしを行う時に
         成立する。行動の開始時点で接敵しているかの判定は無い。
       ・通常の駒は移動とずらしが両立しない。ずらしは移動の代わりに
         行うもので、その場で隣接している相駒をずらす (任意)。
       ・横走・縦走の能力を持つ駒は、相駒のマス自体に被さる (入る)
         事だけが接敵になる。移動先で相駒に隣接しただけでは接敵に
         ならない。被さった場合は、ずらしを必ず行う。ずらし先は
         相駒の四方1マス (自駒が通ってきた側のマスを含む) で、
         2マス先へはずらせない。
       ・ずらした後、自駒は相駒のあったマスにいる。壁設置は
         そのマスの四方から判定する (全ての駒に共通)。
       ・接敵が可能なのは、接敵した駒を実際に移動させられる時だけ
         である。ずらし先が1つも無い相駒については、ずらし手を
         生成せず、そのマスへの進入も生成しない。
       ・通常の駒のずらしは任意であり、接敵していても
         「ずらさない」手が常に存在する。
       ・接敵とずらし先の判定は、先壁を置いた後の盤面 (w1) で行う
         (自駒と相駒の間の辺に先壁を置けば、その相駒とは接して
         いないことになる)。"""
    pieces, walls, _vents, _t0, _t1, _turn = state
    acts = []
    for src, p in pieces.items():
        if p[0] != side:
            continue
        attrs = p[2]
        has_cor = (attrs >> COR) & 1
        has_cnt = (attrs >> CNT) & 1
        # 横走・縦走の駒は移動とずらしが両立する (通常の駒は代わり)
        has_long = ((attrs >> DEF) & 1) or ((attrs >> ARM) & 1)
        maxpost = 2 if has_cnt else 1
        pre_opts = [0]
        if has_cor:
            for _nb, bit in NB[src]:
                if not (walls & bit):
                    pre_opts.append(bit)
        nb_src = {nb for nb, _bit in NB[src]}
        for pre in pre_opts:
            w1 = walls | pre
            pre_n = 1 if pre else 0
            post_max = min(maxpost, 2 - pre_n) if has_cor else maxpost
            # ずらし候補 (opp -> ずらし先の集合)。参照マス (接敵の
            # 基準になる自駒の位置) ごとに集め、結果の盤面が同じに
            # なる手は1つにまとめる。
            disp_map = {}

            def add_disp(ref, opp):
                if ref == src:
                    ref_pieces = pieces
                else:
                    ref_pieces = dict(pieces)
                    del ref_pieces[src]
                    ref_pieces[ref] = p
                ts = disp_targets(ref_pieces, w1, ref, opp, attrs)
                if ts:
                    disp_map.setdefault(opp, set()).update(ts)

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
                    # 相駒のマス: 横走・縦走の駒だけが入れる (接敵)。
                    # 被さった後は必ずずらす。ずらし先は、自駒が相駒の
                    # マスにいる配置から計算する (entry_targets)。
                    if has_long:
                        after = dict(pieces)
                        del after[src]
                        del after[dest]
                        after[dest] = p
                        ts = entry_targets(after, w1, dest, attrs)
                        if ts:
                            disp_map.setdefault(dest, set()).update(ts)
                    continue
                # 空きマスへの移動 (その場待機を含む)。移動先で相駒に
                # 隣接しても、それだけでは接敵にならない (ver.2.2)。
                open_bits = [bit for _nb, bit in NB[dest] if not (w1 & bit)]
                wsubs = _wall_subsets(open_bits, post_max)
                for wb in wsubs:
                    acts.append((src, dest, -1, pre, wb))

            if (attrs >> BAK) & 1:
                # 《爆壁》: 元から壁のある辺を破壊して隣接マスへ進める
                # (ver.2.14 変更点、本人の裁定)。進む先に駒がある場合も
                # 移動でき、自軍の駒なら合成判定 (通常の合成と同じ)、
                # 相手の駒なら接敵として扱い、そのマスへ入って相手の
                # 駒を通常のずらしの規則でずらす。ずらし先が無ければ、
                # その移動自体を選べない。壁の破壊は apply_action 側で
                # 行う (合成の場合は、破壊して進む先への合成として
                # 辺の壁を取り除く)。
                for nb, bit in NB[src]:
                    if not (walls & bit):
                        continue
                    occ = pieces.get(nb)
                    if occ is not None and occ[0] == side:
                        if can_synth(p, occ):
                            open_bits = [b for _n, b in NB[src]
                                         if not (w1 & b)]
                            for wb in _wall_subsets(open_bits, post_max):
                                acts.append((src, nb, -2, pre, wb))
                        continue
                    if occ is not None:
                        after = dict(pieces)
                        del after[src]
                        del after[nb]
                        after[nb] = p
                        ts = entry_targets(after, w1, nb, attrs)
                        if ts:
                            disp_map.setdefault(nb, set()).update(ts)
                        continue
                    open_bits = [b for _n, b in NB[nb] if not (w1 & b)]
                    for wb in _wall_subsets(open_bits, post_max):
                        acts.append((src, nb, -1, pre, wb))
            if not has_long:
                # 通常の駒: ずらしは移動の代わり。その場で隣接する
                # 相駒だけが対象になる。
                for nb, bit in NB[src]:
                    if w1 & bit:
                        continue
                    q = pieces.get(nb)
                    if q is not None and q[0] != side:
                        add_disp(src, nb)
            # ずらし手: 自駒は相駒のあったマスへ移動し、壁設置は
            # そのマスの四方から判定する。
            for opp, ts in disp_map.items():
                open_bits = [bit for _nb, bit in NB[opp] if not (w1 & bit)]
                wsubs = _wall_subsets(open_bits, post_max)
                for t in ts:
                    for wb in wsubs:
                        acts.append((src, opp, opp * (N * N) + t, pre, wb))
    if exclude_foul:
        def _eff_walls(a):
            w = walls | a[3] | a[4]
            pp = pieces.get(a[0])
            if (pp is not None and (pp[2] >> BAK) & 1 and a[1] != a[0]
                    and MANH[a[0]][a[1]] == 1):
                _bit = _edge_bit(min(a[0], a[1]), max(a[0], a[1]))
                if walls & _bit:
                    w &= ~_bit
            return w
        filtered = [a for a in acts
                    if not is_foul_walls(_eff_walls(a), state[2])]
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
    # 全ての呼吸点が消滅した場合は、呼吸点から切り離されて取り除か
    # れる駒を取った数に数えない (ver.2.7 第8節。反則負けが優先する)
    credit = vents_mask != 0
    for cell in dead:
        p = pieces.pop(cell)
        captured.append((cell, p))
        if credit:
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
    elif disp >= 0:  # ずらし (ver.2.1): 相駒が opp から t へ動き、
        # 自駒は相駒のあったマス (dest = opp) へ移動する
        opp, t = divmod(disp, N * N)
        e = pieces.pop(opp)
        del pieces[src]
        pieces[t] = e
        pieces[dest] = p
    elif dest != src:
        del pieces[src]
        pieces[dest] = p
    walls2 = walls | pre | wb
    if (p[2] >> BAK) & 1 and dest != src and MANH[src][dest] == 1:
        # 《爆壁》が壁を破壊して進む (ver.2.14 変更点): 隣接マスへの
        # 移動・進入・合成で、元から壁だった辺は取り除かれる
        _bit = _edge_bit(min(src, dest), max(src, dest))
        if walls & _bit:
            walls2 &= ~_bit
    pieces, vents_mask, t0, t1, captured, gone = settle(pieces, walls2, vents_mask, t0, t1)
    nstate = (pieces, walls2, vents_mask, t0, t1, 1 - side)
    return nstate, captured, gone

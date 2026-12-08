# 千響札×迷宮 エンジン 小型版 (4行x7列, 呼吸点3つ, 3対3) — 計測専用
# 由来: maze_engine4.py (ver.1.4 裁定対応) の盤面テーブルだけを 4x7 に差し替えた
# 複製。移動・ずらし・合成・壁・生存確認・反則負けの判定コードは engine4 と
# 同一であり、ルール判定そのものは変更していない。
# 2026-12-06 追記: 接敵処理の新モデル (本人の定義による改訂) を engine4 から
# 移植した。それまでの本ファイルは旧モデル (自駒が相駒のマスへ入り、壁も
# そのマスから判定する) のままで、旧モデル版は maze_engine4s_oldmodel.py.bak
# に保管してある。新モデルの要点:
#  ・接敵とは、自駒が相駒に隣接している状態を指す。自駒は相駒のマスへ
#    入らない。移動後に隣接した相駒をずらすかどうかは任意であり、
#    ずらしても自駒が相駒のいた位置へ移動することはない。
#  ・壁設置は常に自駒の場所 (移動先、合成時は移動元) の四方から判定する。
#  ・ずらし先は相駒の位置から計算する。強打は自駒のマスを通り抜けて
#    その後ろの空きマスへ置ける (止まることはできない)。八方の斜めは
#    角の経路が駒のあるマス (自駒のマスを含む) を通る場合は開かない。
#  ・action の disp は (ずらす相駒のマス * 28 + ずらし先) に符号化する。
# 2026-12-06 追記 (本人の定義の確定による接敵判定の再改訂を engine4 から移植):
#  ・接敵は、行動の開始時点で既に成立している状態である。移動によって
#    新たに接敵は作れない (移動後に隣接しても、その手番ではずらしは
#    発生しない)。
#  ・開始時点で、間に空きがなければ (隣接していれば) 全ての駒が接敵できる。
#  ・横に1マス空いている相手には横走だけが、縦に1マス空いている相手には
#    縦走だけが接敵できる (移動の届く範囲がそのまま接敵の範囲になる)。
#  ・ずらしは「移動の代わり」に行う。ずらしを選んだ時、自駒は動かない
#    (disp >= 0 の手は dest = src)。ただし横走・縦走の能力を持つ駒は
#    例外で、自駒の移動とずらしが両立する。
#  ・先壁と接敵の順序 (2026-12-06 本人の裁定、engine4 から移植):
#    先壁で壁を作ったら、接敵出来ない。接敵の判定は先壁を置いた後の
#    盤面で行う (自駒と相駒の間の辺に先壁を置けば、その手番ではその
#    相駒に接敵しない)。legal_actions では pre の選択ごとに
#    contact_cells を w1 (先壁適用後の壁) で計算する。
# 2026-12-07 追記 (ver.1.8 裁定対応を engine4 から移植):
#  ・分断の検知と決着 (separation_result): 壁で両軍が互いに行き来
#    できなくなったら、残った駒の数が多い陣営の勝ち、同数なら
#    閉じた陣営 (分断を初めて成立させた手の実行者) の負け。
#    なお本盤面 (呼吸点3つ) では、生存できる領域が呼吸点2つ以上を
#    要するため、両軍が別々の生存領域に分かれる形は構造的に
#    成立しない (検知が発火することはない見込み)。
#  ・縦走・横走の1マス越し接敵は、間のマスへ動いてからずらす形に
#    限定 (gap_mid_cell による制限)。留まってのずらしは生成しない。
# 2026-12-08 追記 (本人の裁定による、ずらしの通り抜けの拡張を engine4 から移植):
#  ・通り抜けは《強打》だけの能力ではない。どの駒でも、相駒から見た
#    直線の先に自駒がある場合、そのマスを通り抜けて真っ直ぐ後ろの
#    空きマスへ相駒を置ける (自駒のマス自体には止まれない。後ろの
#    マスが盤内で、辺に壁がなく、空きの時だけ)。自駒以外の駒は
#    通り抜けられない。
# 2026-12-08 追記 (本人の承認による接敵の拡張、ver.1.10 を engine4 から移植):
#  ・《縦走》《横走》のどちらかを持つ駒は、持っていない側の軸でも、
#    間のマスが空きで両辺に壁がなければ、直線2マス先の相手を
#    1マス越し接敵として扱う。ずらしは間のマスへ移動する手に限る。
#    駒の移動範囲そのものは変えない。
# 2026-12-08 追記 (本人の裁定による新しい勝ち方「封殺勝ち」を engine4 から移植):
#  ・行き来できない空間が出来て、片側が一方の陣営の駒のみ・もう一方が
#    混合になった時、片側陣営のみの空間の駒の数と、混合側の相手の駒の
#    数を比べて、4対3以下または5対4以下のどちらかなら片側陣営の
#    封殺勝ち (blockade_result)。分断の決着 (separation_result) は
#    「判定勝ち」「判定負け」と呼ぶことも併せて決まった。
#    なお本盤面は3対3のため、条件の駒数 (4つ・5つ) には届かず、
#    封殺が発火することはない。engine4 と同形に保つための移植である。
# 盤面の定義 (今回の計測条件として明記):
#  ・4行 x 7列 = 28マス。区切り配置 (上3行/下4行) の下側領域と同じ大きさ。
#  ・呼吸点は3つ: 区切り配置で下側領域に含まれる呼吸点そのもの。
#    全体盤 (7x7) の呼吸点 (行,列) 0-indexed (3,3),(5,1),(5,5) を
#    下側領域の局所座標に直した (0,3),(2,1),(2,5)。
#    1-indexed (列,行) では (4,1),(2,3),(6,3)。相互のマンハッタン距離は全て4。
#  ・駒は3対3: 各ゲームで基本6種から3種をランダムに選び、両軍とも同じ
#    3種を使う (ミラー構成)。配置はランダム。
#  ・初期配置の健全条件は engine4 の区切り配置 (_start_healthy) と同じ:
#    全駒に開いた扉があり、呼吸点2つ以上を含む領域にいること。
#    自軍同士の間隔 (マンハッタン3以上) も engine4.generate と同じ基準。
#  ・初期壁は engine4.gen_walls と同じ (敵同士の距離1は直接、距離2は中間経由)。
#  ・勝利判定は engine4.winner のまま (相手の駒を4つ取るか全滅)。
#    3対3では「4つ取る」は到達不能なため、実質は全滅勝ちのみ。
# 駒の表現・state の形式は engine4 と同一。
# 2026-12-08 追記 (ver.2.1 の接敵モデルを engine4 から移植):
#  ・接敵とは、移動した後に、移動先で相駒と接している事を指す。
#    開始時点で接敵しているかの判定は無い。通常の駒は移動とずらしが
#    両立せず、ずらしは移動の代わり (その場で隣接する相駒をずらす)。
#    横走・縦走の駒は移動とずらしが両立し、相駒のマス自体も移動先に
#    なる (そのマスへ移動する事が接敵)。
#  ・ずらした後、自駒は相駒のあったマスへ移動し、壁はその四方から。
#  ・ずらし先が無い相駒には接敵行為が出来ない。強打は自分の方向を
#    除く3方へ1マスでも2マスでも、後ろも後ろと更に先まで。八方は
#    斜めを含む八方と、自分の後ろとその左右 (斜め後ろ)。
#  ・旧来の contact_cells / gap_mid_cell は新定義では不要となり削除。
#
# 2026-12-08 追記 (正本 ver.2.2 への追随、engine4 と同一):
#  ・《縦走》《横走》の接敵は、相駒のマス自体に被さる (入る) 事だけが
#    接敵になる。移動先で相駒に隣接しただけでは接敵にならない
#    (ver.2.1 の隣接接敵は廃止)。被さった後のずらしは必ず行い、
#    ずらし先は相駒の四方1マス (自駒が通ってきた側のマスを含む) で、
#    2マス先へはずらせない。《八方》を持つ場合は斜め1マスも候補。
#  ・通常の駒のずらし (移動の代わり) は ver.2.1 のまま。
#
import random
import sys

R, C = 4, 7
NCELL = R * C
NAMES = ['攻撃', '溜撃', '防御', '重鎧', '対策', '腐蝕']
NICK = ['強打', '八方', '縦走', '横走', '双壁', '先壁', '爆壁']
ATK, CHG, DEF, ARM, CNT, COR = range(6)
BAK = 6  # 《爆壁》 (駒の編集で入れ替える駒。壁を破壊して進む)
CENTER = 1 * C + 3  # (1,3): 中央制圧の基準 (もう1つの中央マス (2,3) と併用は cpu 側)

def _cid(r, c): return r * C + c

VENT_CELLS = [_cid(0, 3), _cid(2, 1), _cid(2, 5)]
VENT_MASK0 = 0
for _v in VENT_CELLS:
    VENT_MASK0 |= (1 << _v)
VENT_SET = frozenset(VENT_CELLS)

def _edge_bit(a, b):
    """a<b の隣接セル間の扉ビット。横: 0..23, 縦: 24..44"""
    if b == a + 1:
        r, c = divmod(a, C)
        return 1 << (r * (C - 1) + c)
    r, c = divmod(a, C)  # b == a + C
    return 1 << (R * (C - 1) + r * C + c)

NB = []
for _cell in range(NCELL):
    _r, _c = divmod(_cell, C)
    _lst = []
    for _dr, _dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        _nr, _nc = _r + _dr, _c + _dc
        if 0 <= _nr < R and 0 <= _nc < C:
            _t = _nr * C + _nc
            _lst.append((_t, _edge_bit(min(_cell, _t), max(_cell, _t))))
    NB.append(_lst)

# LONG2[cell] = [(mid, bit_src_mid, bit_mid_dest, dest, axis)]
LONG2 = []
for _cell in range(NCELL):
    _r, _c = divmod(_cell, C)
    _lst = []
    for _dr, _dc, _ax in ((1, 0, 'v'), (-1, 0, 'v'), (0, 1, 'h'), (0, -1, 'h')):
        _r1, _c1 = _r + _dr, _c + _dc
        _r2, _c2 = _r + 2 * _dr, _c + 2 * _dc
        if 0 <= _r2 < R and 0 <= _c2 < C:
            _m = _r1 * C + _c1
            _d = _r2 * C + _c2
            _lst.append((_m, _edge_bit(min(_cell, _m), max(_cell, _m)),
                         _edge_bit(min(_m, _d), max(_m, _d)), _d, _ax))
    LONG2.append(_lst)

# DIAG2[cell] = [(target, bitA1, bitA2, bitB1, bitB2, cornerA, cornerB)]
DIAG2 = []
for _cell in range(NCELL):
    _r, _c = divmod(_cell, C)
    _lst = []
    for _dr, _dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        _nr, _nc = _r + _dr, _c + _dc
        if 0 <= _nr < R and 0 <= _nc < C:
            _t = _nr * C + _nc
            _va = (_r + _dr) * C + _c
            _vb = _r * C + (_c + _dc)
            _lst.append((_t,
                         _edge_bit(min(_cell, _va), max(_cell, _va)),
                         _edge_bit(min(_va, _t), max(_va, _t)),
                         _edge_bit(min(_cell, _vb), max(_cell, _vb)),
                         _edge_bit(min(_vb, _t), max(_vb, _t)),
                         _va, _vb))
    DIAG2.append(_lst)

ALL_EDGES = []
for _a in range(NCELL):
    for _b, _bit in NB[_a]:
        if _a < _b:
            ALL_EDGES.append((_a, _b, _bit))

MANH = [[abs(a // C - b // C) + abs(a % C - b % C) for b in range(NCELL)]
        for a in range(NCELL)]

def components(walls, vents_mask):
    """連結成分を返す: (comp[NCELL], sizes, vent_counts) — engine2 と同一手順"""
    comp = [-1] * NCELL
    sizes = []
    vcounts = []
    for s in range(NCELL):
        if comp[s] >= 0:
            continue
        ci = len(sizes)
        stack = [s]
        comp[s] = ci
        cnt = 0
        while stack:
            cur = stack.pop()
            cnt += 1
            for nb, bit in NB[cur]:
                if comp[nb] < 0 and not (walls & bit):
                    comp[nb] = ci
                    stack.append(nb)
        sizes.append(cnt)
        vcounts.append(0)
    for v in VENT_CELLS:
        if (vents_mask >> v) & 1:
            vcounts[comp[v]] += 1
    return comp, sizes, vcounts

def mk_piece(side, base):
    return (side, base, 1 << base, 0, 0)

def piece_name(p):
    return '・'.join(NICK[i] for i in range(7) if (p[2] >> i) & 1)

def piece_attrs(p):
    return [i for i in range(7) if (p[2] >> i) & 1]

# ---------------- 初期配置 (engine4.generate と同じ基準, 3対3版) ----------------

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

def _healthy(pieces, walls):
    """engine4._start_healthy と同じ: 全駒に開いた扉があり、呼吸点2つ以上を
    含む領域にいること。"""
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

def generate3(rng, max_attempt=300):
    """3対3の初期配置を生成する。失敗したら None。
    駒種は基本6種から3種をランダムに選び両軍で共用 (ミラー)。"""
    allcells = list(range(NCELL))
    for _attempt in range(max_attempt):
        types = rng.sample(range(6), 3)
        pieces = None
        for _t in range(400):
            chosen = rng.sample(allcells, 6)
            ok = True
            for s in (0, 1):
                mine = chosen[s * 3:(s + 1) * 3]
                for i in range(3):
                    for j in range(i + 1, 3):
                        if MANH[mine[i]][mine[j]] < 4:
                            ok = False
            if ok:
                pieces = {}
                for idx, cell in enumerate(chosen):
                    side = 0 if idx < 3 else 1
                    order = idx % 3
                    pieces[cell] = mk_piece(side, types[order])
                break
        if pieces is None:
            continue
        walls = gen_walls(pieces)
        success = False
        for _rep in range(500):
            if _healthy(pieces, walls):
                success = True
                break
            comp, _sizes, vc = components(walls, VENT_MASK0)
            bad = None
            for cell in pieces:
                has_open = False
                for _nb, bit in NB[cell]:
                    if not (walls & bit):
                        has_open = True
                        break
                if not has_open or vc[comp[cell]] < 2:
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
    return None

def new_state3(rng):
    while True:
        got = generate3(rng)
        if got is not None:
            pieces, walls = got
            return (pieces, walls, VENT_MASK0, 0, 0, 0)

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
    """分断の検知と決着 (2026-12-07 本人の裁定、engine4 と同一)。
    どの連結成分にも両軍の駒が共存していなければ分断成立。
    戻り値: None または (勝者, 理由 'majority' / 'closed')。
    'closed' の場合は閉じた陣営 (= 分断を初めて成立させた手の
    実行者 mover) の負け。詳細な根拠は engine4 側の docstring を参照。"""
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
            return None
    if counts[0] != counts[1]:
        return (0 if counts[0] > counts[1] else 1), 'majority'
    return (1 - mover), 'closed'

def blockade_result(state):
    """封殺勝ちの判定 (2026-12-08 本人の裁定、engine4 と同一)。
    行き来できない空間が出来て、片方の空間が片側陣営の駒のみに
    なり、もう一方が混合の空間になった時、その片側陣営について:
      ・片側陣営のみの空間の駒が4つで、混合側の相手の駒が3以下
      ・片側陣営のみの空間の駒が5つで、混合側の相手の駒が4以下
    のどちらかなら、片側陣営の封殺勝ち。「混合側の相手の駒の数」は
    相手の駒の総数で数える (根拠は engine4 側の docstring を参照)。
    戻り値: None または (勝者, 'blockade')。混合の空間が無ければ
    None (完全な分断は separation_result の領分)。
    なお本盤面は3対3のため、条件の駒数には届かず発火しない。"""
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

# ---------------- 移動・ずらし (engine4 と同一) ----------------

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
            continue
        dests.append(d2)
    return dests

def disp_targets(pieces, walls, mover_cell, opp_cell, attrs):
    """接敵時のずらし先候補 (ver.2.1、engine4 と同一)。
    接敵とは、移動した後に、移動先で相駒と接している事を指す。
    ずらし先は相駒の位置 (opp_cell) から計算する。pieces は自駒が
    mover_cell にいる配置として渡す (通常の駒は開始位置、横走・縦走の
    駒は移動先、相駒のマスへ進入する場合は進入直前の隣接マス)。
    mover_cell と opp_cell は四方に隣接し、間の辺に壁がない前提。
    ・基本: 相駒から見て移動可能な四方のいずれか。自分のマスの方向は、
      自分のマスを通り抜けた真っ直ぐ後ろの空きマスだけが候補になる
      (自駒のマス自体には止まれない)。自駒以外の駒は通り抜けられない。
    ・強打: 自分の駒のある方向を除く3方へ、1マスでも2マスでも
      押し出せる。自分の後ろの方向も同様に、自分の後ろと、その更に
      先の2マス目まで置ける。
    ・八方: 斜め1マスも可 (角の経路が駒のあるマスを通る場合は、その
      経路では斜めは開かない)。加えて、自分の後ろの左右 (自駒のマス
      から見た斜め後ろ) にも置ける (経路判定は斜めと同じ)。
    候補が空なら、その相駒への接敵行為は出来ない。"""
    out = []
    orr, occ = divmod(opp_cell, C)
    mrr, mcc = divmod(mover_cell, C)
    dr = mrr - orr  # 相駒から自駒への方向 (四方の単位ベクトル)
    dc = mcc - occ
    if (attrs >> ATK) & 1:
        for drr, dcc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (drr, dcc) == (dr, dc):
                continue  # 自分の駒のある方向は押し出しの対象外
            cur = opp_cell
            for _step in range(2):
                cr, cc = divmod(cur, C)
                nr, nc = cr + drr, cc + dcc
                if not (0 <= nr < R and 0 <= nc < C):
                    break
                t = nr * C + nc
                if walls & _edge_bit(min(cur, t), max(cur, t)):
                    break
                if t in pieces:
                    break  # 他の駒があるマスには止まれず、通り抜けもできない
                out.append(t)
                cur = t
        # 自分の後ろと、その更に先の2マス目 (自分のマスは通り抜ける)
        br, bc = mrr + dr, mcc + dc
        if 0 <= br < R and 0 <= bc < C:
            b = br * C + bc
            if b not in pieces and not (
                    walls & _edge_bit(min(mover_cell, b), max(mover_cell, b))):
                out.append(b)
                br2, bc2 = br + dr, bc + dc
                if 0 <= br2 < R and 0 <= bc2 < C:
                    b2 = br2 * C + bc2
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
                    if 0 <= br < R and 0 <= bc < C:
                        t = br * C + bc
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
            tr, tc = divmod(t, C)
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
    """被さり (進入) 時のずらし先候補 (ver.2.2、engine4 と同一)。
    pieces_after は自駒が相駒のマス (opp_cell) にいる配置として渡す
    (相駒は取り除いてある)。自駒が通ってきた側のマスは、この配置では
    空いているため、通常の四方の候補にそのまま含まれる。
    ・四方1マス (盤内・辺に壁なし・空き)。
    ・《八方》を持つ場合は斜め1マスも候補 (角の二経路のうち、壁や
      駒のない経路が1つでもあれば通れる)。
    ・原則として2マス先へはずらせない。ただし《強打》を併せ持つ
      白駒は、四方のいずれにも1マスでも2マスでもずらせる (四方は
      対等で、自分の方向を除く制限は白駒には適用しない。ver.2.7)。"""
    out = []
    if (attrs >> ATK) & 1:
        # 《強打》を併せ持つ白駒は、四方のいずれにも1マスでも2マスでも
        # ずらせる (四方は対等で、通ってきた側も同様。ver.2.7)
        orr, occ = divmod(opp_cell, C)
        for drr, dcc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cur = opp_cell
            for _step in range(2):
                cr, cc = divmod(cur, C)
                nr, nc = cr + drr, cc + dcc
                if not (0 <= nr < R and 0 <= nc < C):
                    break
                t = nr * C + nc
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

# ---------------- 合成 (engine4 と同一) ----------------

def can_synth(giver, receiver):
    if giver[3]:
        return False
    if giver[2] != (1 << giver[1]):
        return False
    if receiver[3]:
        return False
    if bin(receiver[2]).count("1") >= 3:
        return False
    if (giver[4] >> receiver[1]) & 1:
        return False
    if (receiver[4] >> giver[1]) & 1:
        return False
    return True

# ---------------- 壁 (engine4 と同一) ----------------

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

# ---------------- 合法手 (engine4 と同一) ----------------

def legal_actions(state, side, exclude_foul=False):
    """action = (src, dest, disp, pre_bit, wall_bits)
       dest = 自駒の最終位置 (通常の移動は移動先、合成は受け手のマス、
              ずらしは相駒のあったマス)
       disp = -1: ずらし無し / -2: 合成 (dest は受け手のマス)
              >=0: ずらし (disp = ずらす相駒のマス * 28 + ずらし先)
       ver.2.2 の接敵モデル (engine4 と同一):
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
       ・接敵とずらし先の判定は、先壁を置いた後の盤面 (w1) で行う。"""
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
            # ずらし候補 (opp -> ずらし先の集合)。参照マスごとに集め、
            # 結果の盤面が同じになる手は1つにまとめる。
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
                        acts.append((src, opp, opp * NCELL + t, pre, wb))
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

# ---------------- 生存確認・適用 (engine4 と同一) ----------------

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
    if disp == -2:
        r = pieces[dest]
        pieces[dest] = (r[0], r[1], r[2] | (1 << p[1]), r[3], r[4] | (1 << p[1]))
        pieces[src] = (p[0], p[1], p[2], 1, p[4] | (1 << r[1]))
    elif disp >= 0:  # ずらし (ver.2.1): 相駒が opp から t へ動き、
        # 自駒は相駒のあったマス (dest = opp) へ移動する
        opp, t = divmod(disp, NCELL)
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

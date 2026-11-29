# 千響札×迷宮 エンジン v2 (現行ルール: 相駒=相手の駒, 駒の能力あり)
# スペース版 (qian-xiang-zha-xmi-gong/index.html) の実装と意味論を一致させた計測用エンジン。
# 壁は84本の扉を int ビットマスクで表現し、旧エンジン (frozenset) より高速化している。
#
# ルール要点:
#  7x7, 呼吸点5つ (2,2),(2,6),(4,4),(6,2),(6,6) [1-indexed (列,行)]
#  両軍とも基本6種 (攻撃/溜撃/防御/重鎧/対策/腐蝕) x1, 計12駒
#  手番: [腐蝕のみ移動前に壁0-1] -> 移動 -> 接敵時ずらし -> 壁設置 -> 生存確認
#  移動: 防御=縦2マスまで/横1, 重鎧=横2マスまで/縦1, 他=1マス (スペース版準拠:
#        2マス先は「途中の扉に壁がない」ことだけが条件で、中間マスの駒は飛び越える)
#  ずらし: 相手の駒のマスに入ったら相手をずらす。ずらす先が無ければその移動は無い。
#        攻撃=四方へ最大2マス (直線, 壁/駒で止まる), 溜撃=四方1マス+斜め1マス
#        (斜めは角の二経路のうち壁のない経路が1つでもあれば可), 他=四方1マス。
#        ずらす先として自分のいたマス (src) も可 (スペース版準拠)。
#  壁設置: 動かした駒の四方の扉 0-1枚。対策=0-2枚。腐蝕=移動前にも四方の扉 0-1枚。
#  生存確認: 他の呼吸点に届かない呼吸点は消滅。呼吸点に接続しない駒は取り除かれる。
#  勝利: 相手の駒を4つ取るか、相手の駒を全て無くす。
import random

N = 7
NAMES = ['攻撃', '溜撃', '防御', '重鎧', '対策', '腐蝕']
ATK, CHG, DEF, ARM, CNT, COR = range(6)
# code = side*6 + name_idx ; side = code//6, name = code%6

def _cid(r, c): return r * N + c

VENT_CELLS = [_cid(1, 1), _cid(1, 5), _cid(3, 3), _cid(5, 1), _cid(5, 5)]
VENT_MASK0 = 0
for _v in VENT_CELLS:
    VENT_MASK0 |= (1 << _v)
VENT_SET = frozenset(VENT_CELLS)

def _edge_bit(a, b):
    """a<b の隣接セル間の扉ビット。横: 0..41, 縦: 42..83"""
    if b == a + 1:
        r, c = divmod(a, N)
        return 1 << (r * 6 + c)
    r, c = divmod(a, N)  # b == a + N
    return 1 << (42 + r * N + c)

# NB[cell] = [(nbr, edge_bit), ...] 四方
NB = []
for _cell in range(49):
    _r, _c = divmod(_cell, N)
    _lst = []
    for _dr, _dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        _nr, _nc = _r + _dr, _c + _dc
        if 0 <= _nr < N and 0 <= _nc < N:
            _t = _cid(_nr, _nc)
            _lst.append((_t, _edge_bit(min(_cell, _t), max(_cell, _t))))
    NB.append(_lst)

# LONG2[cell] = [(mid, bit_src_mid, bit_mid_dest, dest, axis)] axis: 'v' or 'h'
LONG2 = []
for _cell in range(49):
    _r, _c = divmod(_cell, N)
    _lst = []
    for _dr, _dc, _ax in ((1, 0, 'v'), (-1, 0, 'v'), (0, 1, 'h'), (0, -1, 'h')):
        _r1, _c1 = _r + _dr, _c + _dc
        _r2, _c2 = _r + 2 * _dr, _c + 2 * _dc
        if 0 <= _r2 < N and 0 <= _c2 < N:
            _m = _cid(_r1, _c1)
            _d = _cid(_r2, _c2)
            _lst.append((_m, _edge_bit(min(_cell, _m), max(_cell, _m)),
                         _edge_bit(min(_m, _d), max(_m, _d)), _d, _ax))
    LONG2.append(_lst)

# DIAG[cell] = [(target, bitA1, bitA2, bitB1, bitB2)]
#   経路A: cell -> (r+dr, c) -> target / 経路B: cell -> (r, c+dc) -> target
DIAG = []
for _cell in range(49):
    _r, _c = divmod(_cell, N)
    _lst = []
    for _dr, _dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        _nr, _nc = _r + _dr, _c + _dc
        if 0 <= _nr < N and 0 <= _nc < N:
            _t = _cid(_nr, _nc)
            _va = _cid(_r + _dr, _c)
            _vb = _cid(_r, _c + _dc)
            _lst.append((_t,
                         _edge_bit(min(_cell, _va), max(_cell, _va)),
                         _edge_bit(min(_va, _t), max(_va, _t)),
                         _edge_bit(min(_cell, _vb), max(_cell, _vb)),
                         _edge_bit(min(_vb, _t), max(_vb, _t))))
    DIAG.append(_lst)

MANH = [[abs(a // N - b // N) + abs(a % N - b % N) for b in range(49)] for a in range(49)]

def components(walls, vents_mask):
    """連結成分を返す: (comp[49], sizes, vent_counts)"""
    comp = [-1] * 49
    sizes = []
    vcounts = []
    for s in range(49):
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

def gen_walls(pieces):
    walls = 0
    cells = list(pieces.keys())
    for i, a in enumerate(cells):
        sa = pieces[a] // 6
        for b in cells[i + 1:]:
            if pieces[b] // 6 == sa:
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
    """開始盤面生成 (スペース版 generateBoard と同じ基準:
    自軍同士3歩以上 + 全駒が「開いた扉を持ち、かつ呼吸点に接続」するまで再配置)"""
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
                pieces = {cell: (0 if idx < 6 else 6) + idx % 6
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
            code = pieces.pop(bad)
            side = code // 6
            cands = [c for c in allcells if c not in pieces]
            rng.shuffle(cands)
            placed = None
            for cd in cands:
                good = True
                for c2, cc in pieces.items():
                    if cc // 6 == side and MANH[cd][c2] < 3:
                        good = False
                        break
                if good:
                    placed = cd
                    break
            if placed is None:
                break
            pieces[placed] = code
            walls = gen_walls(pieces)
        if success:
            return pieces, walls
    return pieces, walls

# state = (pieces: dict cell->code, walls: int, vents_mask: int, taken0, taken1, turn)
def new_state(rng):
    pieces, walls = generate(rng)
    return (pieces, walls, VENT_MASK0, 0, 0, 0)

def winner(pieces, t0, t1, just):
    """just = 直前に動かした側。スペース版 winnerOf と同じ順序で判定。"""
    taken = (t0, t1)
    counts = [0, 0]
    for code in pieces.values():
        counts[code // 6] += 1
    for s in (just, 1 - just):
        if taken[s] >= 4 or counts[1 - s] == 0:
            return s
    return None

def move_dests(walls, src, name):
    dests = [src]
    for nb, bit in NB[src]:
        if not (walls & bit):
            dests.append(nb)
    if name == DEF or name == ARM:
        axis = 'v' if name == DEF else 'h'
        for _mid, b1, b2, d2, ax in LONG2[src]:
            if ax == axis and not (walls & b1) and not (walls & b2):
                dests.append(d2)
    return dests

def disp_targets(pieces, walls, src, dest, name):
    out = []
    if name == ATK:
        r, c = divmod(dest, N)
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cur = dest
            for _step in range(2):
                cr, cc = divmod(cur, N)
                nr, nc = cr + dr, cc + dc
                if not (0 <= nr < N and 0 <= nc < N):
                    break
                t = nr * N + nc
                if walls & _edge_bit(min(cur, t), max(cur, t)):
                    break
                if t in pieces and t != src:
                    break
                out.append(t)
                cur = t
        return out
    for nb, bit in NB[dest]:
        if walls & bit:
            continue
        if nb in pieces and nb != src:
            continue
        out.append(nb)
    if name == CHG:
        for t, a1, a2, b1, b2 in DIAG[dest]:
            if t in pieces and t != src:
                continue
            if (not (walls & a1) and not (walls & a2)) or (not (walls & b1) and not (walls & b2)):
                out.append(t)
    return out

def wall_options(walls, base, name):
    open_bits = [bit for _nb, bit in NB[base] if not (walls & bit)]
    opts = [0]
    opts.extend(open_bits)
    if name == CNT:
        for i in range(len(open_bits)):
            for j in range(i + 1, len(open_bits)):
                opts.append(open_bits[i] | open_bits[j])
    return opts

def legal_actions(state, side):
    """action = (src, dest, disp, pre_bit, wall_bits) ; disp=-1 はずらし無し"""
    pieces, walls, _vents, _t0, _t1, _turn = state
    acts = []
    for src, code in pieces.items():
        if code // 6 != side:
            continue
        name = code % 6
        pre_opts = [0]
        if name == COR:
            for _nb, bit in NB[src]:
                if not (walls & bit):
                    pre_opts.append(bit)
        for pre in pre_opts:
            w1 = walls | pre
            for dest in move_dests(w1, src, name):
                occ = pieces.get(dest) if dest != src else None
                if occ is not None and occ // 6 == side:
                    continue
                wopts = wall_options(w1, dest, name)
                if occ is not None:  # 相手の駒がいる: ずらす先ごとに分岐
                    for t in disp_targets(pieces, w1, src, dest, name):
                        for wb in wopts:
                            acts.append((src, dest, t, pre, wb))
                else:
                    for wb in wopts:
                        acts.append((src, dest, -1, pre, wb))
    return acts

def settle(pieces, walls, vents_mask, t0, t1):
    """生存確認。戻り値: (pieces, vents_mask, t0, t1, captured[(cell,code)], vents_gone)"""
    comp, _sizes, vc = components(walls, vents_mask)
    gone = [v for v in VENT_CELLS if (vents_mask >> v) & 1 and vc[comp[v]] <= 1]
    if gone:
        for v in gone:
            vents_mask &= ~(1 << v)
    captured = []
    dead = [cell for cell in pieces if vc[comp[cell]] < 2]
    for cell in dead:
        code = pieces.pop(cell)
        captured.append((cell, code))
        if code // 6 == 0:
            t1 += 1
        else:
            t0 += 1
    return pieces, vents_mask, t0, t1, captured, gone

def apply_action(state, side, action):
    pieces, walls, vents_mask, t0, t1, _turn = state
    src, dest, disp, pre, wb = action
    pieces = dict(pieces)
    code = pieces[src]
    if disp >= 0:
        ecode = pieces.pop(dest)
        del pieces[src]
        pieces[disp] = ecode
        pieces[dest] = code
    elif dest != src:
        del pieces[src]
        pieces[dest] = code
    walls2 = walls | pre | wb
    pieces, vents_mask, t0, t1, captured, gone = settle(pieces, walls2, vents_mask, t0, t1)
    nstate = (pieces, walls2, vents_mask, t0, t1, 1 - side)
    return nstate, captured, gone

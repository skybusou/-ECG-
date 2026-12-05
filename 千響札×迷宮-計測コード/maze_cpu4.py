# 迷宮CPU v4 (ver.1.4 裁定対応)
# ・eval2_base / eval2_mob: 昨夜のスペース版評価 (BASE / BASE+mob0.8) を v3 エンジンへ移植
# ・design_policy: 本人の第2部「強化CPU思考ルーチン設計」の実装
#   急所(橋)検出・リーチ判定・反則負け完全回避・2手先読みミニマックス
#   (1手目を静的評価で絞り込み → 相手の最善応手 → 最終盤面を評価)
#   速度のため、相手応手の走査だけ到達評価 (リーチ項なし) で行い、
#   自分の候補評価と最終盤面評価ではリーチ項まで含める。
import sys, random
from collections import deque
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import (NAMES, NICK, ATK, CHG, DEF, ARM, CNT, COR, CENTER,
                          VENT_CELLS, VENT_SET, NB, MANH, ALL_EDGES,
                          components, legal_actions, apply_action, winner, new_state)

# ============ 昨夜の評価関数 (スペース版BASE) の v3 移植 ============

BASE = dict(cap=100.0, base=14.0, coef=1.5, b2=18.0, b4=9.0, b7=4.0,
            novent=60.0, ventb=6.0, ownvf=0.3, ownw=1.0, multi=0.0,
            mob=0.0, race=0.0)
MOB08 = dict(BASE, mob=0.8)

def evaluate_base(state, side, P=BASE):
    pieces, walls, vents_mask, t0, t1, turn = state
    if vents_mask == 0:  # 反則負け (直前に動かした側の負け)
        just = 1 - turn
        return -100000.0 if just == side else 100000.0
    just = 1 - turn
    w = winner(pieces, t0, t1, just)
    if w is not None:
        return 100000.0 if w == side else -100000.0
    taken = (t0, t1)
    score = (taken[side] - taken[1 - side]) * P['cap']
    comp, sizes, vc = components(walls, vents_mask)
    mob = P['mob']
    multi = P['multi']
    open_cnt = None
    if mob:
        open_cnt = [0] * 49
        for cell in range(49):
            n = 0
            for _nb, bit in NB[cell]:
                if not (walls & bit):
                    n += 1
            open_cnt[cell] = n
    for cell, p in pieces.items():
        ci = comp[cell]
        size = sizes[ci]
        nv = vc[ci]
        pressure = 0.0
        if nv == 1:
            pressure += max(0.0, P['base'] - min(size, P['base'])) * P['coef']
            if size <= 2:
                pressure += P['b2']
            elif size <= 4:
                pressure += P['b4']
            elif size <= 7:
                pressure += P['b7']
        elif nv == 0:
            pressure += P['novent']
        elif multi:
            pressure -= multi
        if mob:
            pressure -= mob * open_cnt[cell]
        on_vent = cell in VENT_SET and ((vents_mask >> cell) & 1)
        if on_vent:
            pressure -= P['ventb']
        if p[0] != side:
            score += pressure
        else:
            score -= (pressure * P['ownvf'] if on_vent else pressure) * P['ownw']
    return score

def make_eval2_v3(P, topk=8):
    def pol(state, side, rng):
        acts = legal_actions(state, side)
        opp = 1 - side
        scored = []
        for a in acts:
            st, _cap, _gone = apply_action(state, side, a)
            scored.append((evaluate_base(st, side, P), a, st))
        scored.sort(key=lambda x: -x[0])
        best = None
        best_val = None
        for sc0, a, st in scored[:topk]:
            if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
                return a
            opp_best = None
            for oa in legal_actions(st, opp):
                st2, _c, _g = apply_action(st, opp, oa)
                v = evaluate_base(st2, opp, P)
                if opp_best is None or v > opp_best:
                    opp_best = v
            val = (-opp_best if opp_best is not None else sc0) + rng.random() * 0.01
            if best_val is None or val > best_val:
                best_val = val
                best = a
        return best if best is not None else acts[0]
    return pol

eval2_base = make_eval2_v3(BASE, 8)      # スペース版CPU (昨夜のBASE)
eval2_mob = make_eval2_v3(MOB08, 8)      # 昨夜の推奨案 (BASE+mob0.8)

def eval1_base(state, side, rng):
    best = None
    best_score = None
    for a in legal_actions(state, side):
        st, _cap, _gone = apply_action(state, side, a)
        sc = evaluate_base(st, side, BASE) + rng.random() * 0.01
        if best_score is None or sc > best_score:
            best_score = sc
            best = a
    return best

# ============ 本人の設計: 急所 (橋) とリーチ ============

_DANGER_CACHE = {}

def danger_mask(walls, vents_mask):
    """1本の壁で >=2 呼吸点の領域から切り離されるマスの集合 (49bit マスク)。
    開放辺の橋 (bridge) を全て求め、各橋について向こう側の呼吸点数が <=1 に
    なる側のマスを「リーチ圏」とする。"""
    key = (walls, vents_mask)
    r = _DANGER_CACHE.get(key)
    if r is not None:
        return r
    parent = [-1] * 49
    pedge = [0] * 49
    depth = [0] * 49
    visited = [False] * 49
    tree_edges = set()
    for s in range(49):
        if visited[s]:
            continue
        visited[s] = True
        stack = [(s, iter(NB[s]))]
        while stack:
            node, it = stack[-1]
            pushed = False
            for nb, bit in it:
                if walls & bit:
                    continue
                if not visited[nb]:
                    visited[nb] = True
                    parent[nb] = node
                    pedge[nb] = bit
                    depth[nb] = depth[node] + 1
                    tree_edges.add(bit)
                    stack.append((nb, iter(NB[nb])))
                    pushed = True
                    break
            if not pushed:
                stack.pop()
    covered = set()
    for a, b, bit in ALL_EDGES:
        if (walls & bit) or bit in tree_edges:
            continue
        x, y = a, b
        while depth[x] > depth[y]:
            x = parent[x]
        while depth[y] > depth[x]:
            y = parent[y]
        while x != y:
            x = parent[x]
            y = parent[y]
        lca = x
        x = a
        while x != lca:
            covered.add(pedge[x])
            x = parent[x]
        x = b
        while x != lca:
            covered.add(pedge[x])
            x = parent[x]
    bridges = tree_edges - covered
    sub_mask = [1 << i for i in range(49)]
    sub_vent = [1 if (vents_mask >> i) & 1 else 0 for i in range(49)]
    for node in sorted(range(49), key=lambda z: -depth[z]):
        p = parent[node]
        if p >= 0:
            sub_mask[p] |= sub_mask[node]
            sub_vent[p] += sub_vent[node]
    root_of = [0] * 49
    for i in range(49):
        rt = i
        while parent[rt] >= 0:
            rt = parent[rt]
        root_of[i] = rt
    danger = 0
    for node in range(49):
        if parent[node] >= 0 and pedge[node] in bridges:
            rt = root_of[node]
            sv = sub_vent[node]
            tv = sub_vent[rt]
            if sv <= 1:
                danger |= sub_mask[node]
            if tv - sv <= 1:
                danger |= sub_mask[rt] & ~sub_mask[node]
    _DANGER_CACHE[key] = danger
    return danger

def bfs_dist(walls, vents_mask, comp, vc):
    dist = [-1] * 49
    dq = deque()
    for v in VENT_CELLS:
        if (vents_mask >> v) & 1 and vc[comp[v]] >= 2:
            dist[v] = 0
            dq.append(v)
    while dq:
        cur = dq.popleft()
        for nb, bit in NB[cur]:
            if dist[nb] < 0 and not (walls & bit):
                dist[nb] = dist[cur] + 1
                dq.append(nb)
    return dist

# ============ 本人の設計: 評価関数 (第2部-4) ============
# (1) 獲得数: 1枚 1000 点 + 勝利条件への接近で二乗項 150/枚^2
# (2) 呼吸点: 残存数 +6/個, BFS距離 -3/歩, リーチ 自分 -120 / 相手 +120 (所有者メリット換算)
# (3) 合成駒: 2属性以上 +25, 移動2×押し出し / 押し出し×壁 のシナジー 各 +30, 3属性以上 +15
# (4) 自由度: 領域サイズ +0.4/マス, 中央制圧: 中心からの距離 -1.5/歩

def evaluate_design(state, side, use_reach=True):
    pieces, walls, vents_mask, t0, t1, turn = state
    if vents_mask == 0:
        just = 1 - turn
        return -99999.0 if just == side else 99999.0
    w = winner(pieces, t0, t1, 1 - turn)
    if w is not None:
        return 99999.0 if w == side else -99999.0
    taken = (t0, t1)
    score = (taken[side] - taken[1 - side]) * 1000.0 \
        + (taken[side] ** 2 - taken[1 - side] ** 2) * 150.0
    comp, sizes, vc = components(walls, vents_mask)
    dist = bfs_dist(walls, vents_mask, comp, vc)
    danger = danger_mask(walls, vents_mask) if use_reach else 0
    score += 6.0 * bin(vents_mask).count('1')
    for cell, p in pieces.items():
        attrs = p[2]
        d = dist[cell]
        m = -3.0 * (d if d >= 0 else 10)
        if use_reach and (danger >> cell) & 1:
            m -= 120.0
        na = bin(attrs).count('1')
        if na >= 2:
            m += 25.0
        has_move2 = attrs & ((1 << DEF) | (1 << ARM))
        has_push = attrs & ((1 << ATK) | (1 << CHG))
        has_wall = attrs & ((1 << CNT) | (1 << COR))
        if has_move2 and has_push:
            m += 30.0
        if has_push and has_wall:
            m += 30.0
        if na >= 3:
            m += 15.0
        m += 0.4 * sizes[comp[cell]]
        m -= 1.5 * MANH[cell][CENTER]
        score += m if p[0] == side else -m
    return score

# ============ 本人の設計: 2手先読みミニマックス ============

BEAM_PRE = 48   # 静的評価 (高速版) で絞る候補数
BEAM = 15       # 原典の「上位15〜20手」の下限

def design_policy(state, side, rng):
    acts = legal_actions(state, side, exclude_foul=True)  # 反則負け完全回避
    if not acts:
        acts = legal_actions(state, side)
    opp = 1 - side
    scored = []
    for a in acts:
        st, _cap, _gone = apply_action(state, side, a)
        if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
            return a  # 即勝ち
        scored.append((evaluate_design(st, side, use_reach=False), a, st))
    scored.sort(key=lambda x: -x[0])
    beam = []
    for _s, a, st in scored[:BEAM_PRE]:
        beam.append((evaluate_design(st, side), a, st))
    beam.sort(key=lambda x: -x[0])
    best = None
    best_val = None
    for _s, a, st in beam[:BEAM]:
        opp_best_val = None
        opp_best_st = None
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            v = evaluate_design(st2, opp, use_reach=False)
            if opp_best_val is None or v > opp_best_val:
                opp_best_val = v
                opp_best_st = st2
        val = evaluate_design(opp_best_st, side) if opp_best_st is not None else _s
        val += rng.random() * 0.01
        if best_val is None or val > best_val:
            best_val = val
            best = a
    return best if best is not None else acts[0]

# ============ 対戦・計測 ============

def play_game3(pol_first, pol_second, rng, cap=300):
    """戻り値: (winner or 'draw', 手番数, game_stats)"""
    st = new_state(rng)
    pols = {0: pol_first, 1: pol_second}
    gs = {'synth': 0, 'synth_by': [0, 0], 'cap_total': 0, 'cap_comp': 0,
          'credit': [0] * 6, 'victim': [0] * 6, 'foul': None, 'comp_alive': 0}
    for t in range(cap):
        side = st[5]
        a = pols[side](st, side, rng)
        mover = st[0][a[0]]
        if a[2] == -2:
            gs['synth'] += 1
            gs['synth_by'][side] += 1
        st, captured, _gone = apply_action(st, side, a)
        if captured:
            comp_mover = bin(mover[2]).count('1') >= 2
            for _cell, cp in captured:
                gs['cap_total'] += 1
                gs['victim'][cp[1]] += 1
                gs['credit'][mover[1]] += 1
                if comp_mover:
                    gs['cap_comp'] += 1
        if st[2] == 0:  # 反則負け: 動かした側の負け
            gs['foul'] = side
            gs['comp_alive'] = sum(1 for p in st[0].values()
                                   if bin(p[2]).count('1') >= 2)
            return (1 - side), t + 1, gs
        w = winner(st[0], st[3], st[4], side)
        if w is not None:
            gs['comp_alive'] = sum(1 for p in st[0].values()
                                   if bin(p[2]).count('1') >= 2)
            return w, t + 1, gs
    gs['comp_alive'] = sum(1 for p in st[0].values() if bin(p[2]).count('1') >= 2)
    return 'draw', cap, gs

def measure3(name_a, pol_a, name_b, pol_b, games=100, seed0=3000, cap=300, log=print):
    wins = [0, 0]
    draws = 0
    turns = 0
    fouls = 0
    agg = {'synth': 0, 'synth_games': 0, 'cap_total': 0, 'cap_comp': 0,
           'credit': [0] * 6, 'victim': [0] * 6, 'comp_alive': 0}
    rng_master = random.Random(seed0)
    for g in range(games):
        rng = random.Random(rng_master.randrange(1 << 30))
        if g % 2 == 0:
            res, t, gs = play_game3(pol_a, pol_b, rng, cap=cap)
            if res == 0:
                wins[0] += 1
            elif res == 1:
                wins[1] += 1
            else:
                draws += 1
        else:
            res, t, gs = play_game3(pol_b, pol_a, rng, cap=cap)
            if res == 1:
                wins[0] += 1
            elif res == 0:
                wins[1] += 1
            else:
                draws += 1
        turns += t
        if gs['foul'] is not None:
            fouls += 1
        agg['synth'] += gs['synth']
        if gs['synth'] > 0:
            agg['synth_games'] += 1
        agg['cap_total'] += gs['cap_total']
        agg['cap_comp'] += gs['cap_comp']
        for i in range(6):
            agg['credit'][i] += gs['credit'][i]
            agg['victim'][i] += gs['victim'][i]
        agg['comp_alive'] += gs['comp_alive']
    dec = wins[0] + wins[1]
    rate = wins[0] / dec * 100 if dec else 0.0
    msg = (f"{name_a} vs {name_b}: {name_a} {wins[0]}勝 / {name_b} {wins[1]}勝 / "
           f"未決着 {draws} (n={games}, 決着内{name_a}勝率 {rate:.1f}%, "
           f"平均 {turns / games:.1f} 手番, 反則負け {fouls} 件, "
           f"合成 {agg['synth']} 回 ({agg['synth_games']} 試合で発生), "
           f"捕獲 {agg['cap_total']} 件中 合成駒の捕獲 {agg['cap_comp']} 件, "
           f"試合終了時の合成駒 平均 {agg['comp_alive'] / games:.2f} 駒/試合)")
    if log:
        log(msg)
    return {'a': wins[0], 'b': wins[1], 'draw': draws, 'n': games,
            'avg_turns': turns / games, 'a_rate': rate, 'fouls': fouls,
            'agg': agg, 'msg': msg}

# 迷宮CPU 方策 v2 (現行ルール対応): random / safe / eval1 / eval2 (評価関数はパラメータ化)
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine2 import (NAMES, VENT_SET, NB, components, legal_actions,
                          apply_action, winner, new_state)

# 旧評価関数 (スペース版CPUと同一) の重み
BASE = dict(cap=100.0, base=14.0, coef=1.5, b2=18.0, b4=9.0, b7=4.0,
            novent=60.0, ventb=6.0, ownvf=0.3,
            ownw=1.0,    # 自駒への圧力の重み (1.0=旧)
            multi=0.0,   # 呼吸点2つ以上の領域にいる駒の圧力割引
            mob=0.0,     # 開いた扉の数 (逃げ道) による圧力割引
            race=0.0)    # 終盤 (どちらかが3つ取った後) の cap 増幅率

def evaluate(state, side, P=BASE):
    pieces, walls, vents_mask, t0, t1, turn = state
    just = 1 - turn
    w = winner(pieces, t0, t1, just)
    if w is not None:
        return 100000.0 if w == side else -100000.0
    taken = (t0, t1)
    capw = P['cap']
    if P['race'] and max(t0, t1) >= 3:
        capw *= (1.0 + P['race'])
    score = (taken[side] - taken[1 - side]) * capw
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
    for cell, code in pieces.items():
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
        if code // 6 != side:
            score += pressure
        else:
            score -= (pressure * P['ownvf'] if on_vent else pressure) * P['ownw']
    return score

def random_policy(state, side, rng, P=BASE):
    return rng.choice(legal_actions(state, side))

def _counts(state):
    c = [0, 0]
    for code in state[0].values():
        c[code // 6] += 1
    return c

def safe_policy(state, side, rng, P=BASE):
    acts = legal_actions(state, side)
    before = _counts(state)
    best = None
    best_key = None
    for a in acts:
        st, _cap, _gone = apply_action(state, side, a)
        after = _counts(st)
        key = (before[side] - after[side], -(before[1 - side] - after[1 - side]), rng.random())
        if best_key is None or key < best_key:
            best_key = key
            best = a
    return best

def eval1_policy(state, side, rng, P=BASE):
    best = None
    best_score = None
    for a in legal_actions(state, side):
        st, _cap, _gone = apply_action(state, side, a)
        sc = evaluate(st, side, P) + rng.random() * 0.01
        if best_score is None or sc > best_score:
            best_score = sc
            best = a
    return best

def make_eval2(P=BASE, topk=8):
    def eval2_policy(state, side, rng, _P=None):
        acts = legal_actions(state, side)
        opp = 1 - side
        scored = []
        for a in acts:
            st, _cap, _gone = apply_action(state, side, a)
            scored.append((evaluate(st, side, P), a, st))
        scored.sort(key=lambda x: -x[0])
        best = None
        best_val = None
        for sc0, a, st in scored[:topk]:
            if winner(st[0], st[3], st[4], side) == side:
                return a  # 即勝ち
            opp_best = None
            for oa in legal_actions(st, opp):
                st2, _c, _g = apply_action(st, opp, oa)
                v = evaluate(st2, opp, P)
                if opp_best is None or v > opp_best:
                    opp_best = v
            val = (-opp_best if opp_best is not None else sc0) + rng.random() * 0.01
            if best_val is None or val > best_val:
                best_val = val
                best = a
        return best if best is not None else acts[0]
    return eval2_policy

eval2_policy = make_eval2(BASE, 8)  # スペース版CPUと同一方式

def play_game(pol_first, pol_second, rng, cap=300, stats=None):
    """戻り値: (winner or 'draw', 手番数). stats があれば駒種別の活躍を記録する。"""
    st = new_state(rng)
    pols = {0: pol_first, 1: pol_second}
    for t in range(cap):
        side = st[5]
        a = pols[side](st, side, rng)
        mover_name = st[0][a[0]] % 6
        st, captured, _gone = apply_action(st, side, a)
        if stats is not None and captured:
            for _cell, code in captured:
                stats['victim'][code % 6] += 1
                stats['credit'][mover_name] += 1
                if a[2] >= 0:
                    stats['credit_disp'][mover_name] += 1
        if stats is not None:
            stats['moves'][mover_name] += 1
            if a[2] >= 0:
                stats['disp'][mover_name] += 1
            nwalls = bin(a[4]).count('1') + (1 if a[3] else 0)
            stats['walls'][mover_name] += nwalls
        w = winner(st[0], st[3], st[4], side)
        if w is not None:
            if stats is not None:
                for code in st[0].values():
                    stats['survive'][code % 6] += 1
            return w, t + 1
    if stats is not None:
        for code in st[0].values():
            stats['survive'][code % 6] += 1
    return 'draw', cap

def new_stats():
    return {k: [0] * 6 for k in ('victim', 'credit', 'credit_disp', 'moves', 'disp', 'walls', 'survive')}

def measure(name_a, pol_a, name_b, pol_b, games=100, seed0=1000, cap=300, stats=None, quiet=False):
    """先攻・後攻を半分ずつ入れ替えて計測する (games は総数)。"""
    wins = [0, 0]  # [a の勝ち, b の勝ち]
    draws = 0
    turns = 0
    played = 0
    rng_master = random.Random(seed0)
    for g in range(games):
        rng = random.Random(rng_master.randrange(1 << 30))
        if g % 2 == 0:
            res, t = play_game(pol_a, pol_b, rng, cap=cap, stats=stats)
            if res == 0:
                wins[0] += 1
            elif res == 1:
                wins[1] += 1
            else:
                draws += 1
        else:
            res, t = play_game(pol_b, pol_a, rng, cap=cap, stats=stats)
            if res == 1:
                wins[0] += 1
            elif res == 0:
                wins[1] += 1
            else:
                draws += 1
        turns += t
        played += 1
    dec = wins[0] + wins[1]
    rate = wins[0] / dec * 100 if dec else 0.0
    msg = (f"{name_a} vs {name_b}: {name_a} {wins[0]}勝 / {name_b} {wins[1]}勝 / 未決着 {draws} "
           f"(n={played}, 決着内{name_a}勝率 {rate:.1f}%, 平均 {turns / max(played,1):.1f} 手番)")
    if not quiet:
        print(msg, flush=True)
    return {'a': wins[0], 'b': wins[1], 'draw': draws, 'n': played,
            'avg_turns': turns / max(played, 1), 'a_rate': rate, 'msg': msg}

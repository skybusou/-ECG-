# 4x7 / 呼吸点3つ / 3対3 再計測 (ver.2.12 + 膠着対策、2026-12-08)
# 本人の指示による膠着対策 (maze_cpu9s.py の AntiStall): 除去も呼吸
# 点の消滅もないまま40プライ (自分の手番20回分) が経過したら、自分
# の駒からランダムに1つを選び、その駒で取る事に集中させる。
# 対戦カード・条件・シード基準 (20261215) は ver.2.12 計測と同一で、
# fb4 を fb4as (fb4 + 膠着対策) に置き換えたもの。
import sys, random, json, time
from collections import Counter
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4s import legal_actions, apply_action, winner, new_state3, separation_result
from maze_cpu4s import design_policy
from maze_cpus import design_policy_fb3
from maze_cpu9s import AntiStall
from maze_forbids import self_destruct_flags, has_safe_alternative

FACT = {'design': lambda: design_policy, 'fb3': lambda: design_policy_fb3,
        'fb4': lambda: AntiStall()}
CAP = 400
START_TAKEN = 3

def empty_stats():
    return {'moves': 0, 'sd_any': 0, 'sd_wall': 0, 'sd_wall2': 0,
            'sd_avoidable': 0, 'sd_wall_avoidable': 0, 'sd_mover': 0,
            'sd_bystander': 0, 'sd_multi': 0, 'sd_pieces': 0,
            'vent_only': 0, 'vent_loss': 0, 'own_lost_total': 0}

def start_state(rng):
    pieces, walls, vents, _t0, _t1, turn = new_state3(rng)
    return (pieces, walls, vents, START_TAKEN, START_TAKEN, turn)

def play_game(state0, pol0, pol1, rng, sample_exposure=False):
    """戻り値: (result, plies, stats_by_side, exposure, ending)
    result: 0/1 = 勝者, None = 未決着 (上限到達)
    ending: 'capture' / 'self_destruct' / 'foul' / 'no_actions' / 'cap'"""
    st = state0
    pols = (pol0, pol1)
    stats = [empty_stats(), empty_stats()]
    exposure = {'turns_sampled': 0, 'legal_total': 0, 'sd_any_n': 0,
                'sd_avoidable_n': 0, 'sd_wall_n': 0,
                'positions_with_sd': 0, 'positions_with_avoidable': 0}
    for ply in range(1, CAP + 1):
        side = st[5]
        acts = legal_actions(st, side)
        if not acts:
            return (1 - side), ply - 1, stats, exposure, 'no_actions'
        if sample_exposure and ply % 10 == 1:
            hsa0 = has_safe_alternative(st, side)
            n_sd = n_av = n_wall = 0
            for la in legal_actions(st, side, exclude_foul=True):
                lst, lcap, lgone = apply_action(st, side, la)
                lf = self_destruct_flags(st, side, la, lst, lcap, lgone,
                                         has_safe_alt=hsa0)
                if 'A_self_loss' in lf:
                    n_sd += 1
                    if 'A_avoidable' in lf:
                        n_av += 1
                    if 'A_wall_kill' in lf:
                        n_wall += 1
            exposure['turns_sampled'] += 1
            exposure['legal_total'] += len(legal_actions(st, side, exclude_foul=True))
            exposure['sd_any_n'] += n_sd
            exposure['sd_avoidable_n'] += n_av
            exposure['sd_wall_n'] += n_wall
            if n_sd:
                exposure['positions_with_sd'] += 1
            if n_av:
                exposure['positions_with_avoidable'] += 1
        a = pols[side](st, side, rng)
        nst, cap, gone = apply_action(st, side, a)
        hsa = has_safe_alternative(st, side)
        flags = self_destruct_flags(st, side, a, nst, cap, gone, has_safe_alt=hsa)
        s = stats[side]
        s['moves'] += 1
        own_lost = sum(1 for _c, p in cap if p[0] == side)
        s['own_lost_total'] += own_lost
        if 'A_self_loss' in flags:
            s['sd_any'] += 1
            s['sd_pieces'] += own_lost
            if 'A_wall_kill' in flags:
                s['sd_wall'] += 1
            if 'A_wall2_kill' in flags:
                s['sd_wall2'] += 1
            if 'A_avoidable' in flags:
                s['sd_avoidable'] += 1
            if 'A_wall_kill_avoidable' in flags:
                s['sd_wall_avoidable'] += 1
            if 'A_mover_dies' in flags:
                s['sd_mover'] += 1
            if 'A_bystander_dies' in flags:
                s['sd_bystander'] += 1
            if 'A_multi_loss' in flags:
                s['sd_multi'] += 1
        if 'V_vent_loss' in flags:
            s['vent_loss'] += 1
            if 'V_vent_only' in flags:
                s['vent_only'] += 1
        st = nst
        if st[2] == 0:
            return (1 - side), ply, stats, exposure, 'foul'  # 反則負け: 全呼吸点消滅
        w = winner(st[0], st[3], st[4], side)
        if w is not None:
            if w == side:
                return w, ply, stats, exposure, 'capture'
            ending = 'self_destruct' if 'A_self_loss' in flags else 'other_loss'
            return w, ply, stats, exposure, ending
        sep = separation_result(st, side)
        if sep is not None:
            return sep[0], ply, stats, exposure, 'separation_' + sep[1]
    return None, CAP, stats, exposure, 'cap'

def run_pair(seed, name_a, name_b):
    rng0 = random.Random(seed)
    st0 = start_state(rng0)
    out = []
    for first, second in ((name_a, name_b), (name_b, name_a)):
        rng = random.Random(seed * 7919 + (0 if first == name_a else 1))
        res, plies, stats, _exp, ending = play_game(st0, FACT[first](), FACT[second](), rng)
        out.append({'first': first, 'second': second, 'winner': res,
                    'plies': plies, 'stats': stats, 'ending': ending})
    return out

def run_mirror(seed, name):
    rng0 = random.Random(seed)
    st0 = start_state(rng0)
    rng = random.Random(seed * 104729 + 7)
    res, plies, stats, exp, ending = play_game(st0, FACT[name](), FACT[name](), rng,
                                               sample_exposure=True)
    return {'first': name, 'second': name, 'winner': res, 'plies': plies,
            'stats': stats, 'exposure': exp, 'ending': ending}

def agg_exposure(games):
    tot = {'turns_sampled': 0, 'legal_total': 0, 'sd_any_n': 0,
           'sd_avoidable_n': 0, 'sd_wall_n': 0,
           'positions_with_sd': 0, 'positions_with_avoidable': 0}
    for g in games:
        for k in tot:
            tot[k] += g['exposure'][k]
    ts = tot['turns_sampled'] or 1
    lt = tot['legal_total'] or 1
    tot['frac_positions_with_sd'] = tot['positions_with_sd'] / ts
    tot['frac_positions_with_avoidable'] = tot['positions_with_avoidable'] / ts
    tot['sd_share_of_legal'] = tot['sd_any_n'] / lt
    tot['sd_avoidable_share_of_legal'] = tot['sd_avoidable_n'] / lt
    tot['sd_wall_share_of_legal'] = tot['sd_wall_n'] / lt
    return tot

def agg_policy(games, name):
    tot = empty_stats()
    played = 0
    for g in games:
        for side in (0, 1):
            pol_name = g['first'] if side == 0 else g['second']
            if pol_name != name:
                continue
            played += 1
            for k in tot:
                tot[k] += g['stats'][side][k]
    tot['games_played'] = played
    mv = tot['moves'] or 1
    tot['sd_per_100moves'] = 100.0 * tot['sd_any'] / mv
    tot['sd_avoidable_per_100moves'] = 100.0 * tot['sd_avoidable'] / mv
    tot['sd_wall_per_100moves'] = 100.0 * tot['sd_wall'] / mv
    return tot

def agg_match(games, name_a, name_b):
    w = {name_a: 0, name_b: 0, 'undecided': 0}
    plies = []
    endings = Counter()
    for g in games:
        plies.append(g['plies'])
        endings[g['ending']] += 1
        if g['winner'] is None:
            w['undecided'] += 1
        else:
            win_name = g['first'] if g['winner'] == 0 else g['second']
            w[win_name] += 1
    decided = w[name_a] + w[name_b]
    return {'games': len(games), 'wins': w,
            'win_rate_a_decided': (w[name_a] / decided) if decided else None,
            'plies_mean': sum(plies) / len(plies) if plies else 0.0,
            'plies_min': min(plies) if plies else 0,
            'plies_max': max(plies) if plies else 0,
            'endings': dict(endings)}

def agg_endings_by_loser_policy(games):
    """敗者の政策別に、決着の内訳 (自滅で負けた局数など) を数える。"""
    out = {}
    for g in games:
        if g['winner'] is None:
            continue
        loser_name = g['second'] if g['winner'] == 0 else g['first']
        out.setdefault(loser_name, Counter())[g['ending']] += 1
    return {k: dict(v) for k, v in out.items()}

def main():
    n_pair = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    n_mirror = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    seed_base = int(sys.argv[3]) if len(sys.argv) > 3 else 20261215
    t0 = time.time()
    h2h = []
    for i in range(n_pair):
        h2h.extend(run_pair(seed_base + i * 131, 'fb4', 'fb3'))
        if (i + 1) % 20 == 0:
            print(f'h2h pairs {i + 1}/{n_pair} elapsed {time.time() - t0:.0f}s',
                  flush=True)
    mirrors = {}
    for name in ('fb3', 'fb4', 'design'):
        gs = []
        for i in range(n_mirror):
            gs.append(run_mirror(seed_base + 500000 + i * 137, name))
        mirrors[name] = gs
        print(f'mirror {name} done elapsed {time.time() - t0:.0f}s', flush=True)
    all_games = h2h + mirrors['fb3'] + mirrors['fb4'] + mirrors['design']
    report = {
        'conditions': {
            'board': '4x7 (28 cells)',
            'model': 'ver.2.12 + antistall (2026-12-08 本人の指示: 膠着はCPUの問題。除去も呼吸点の消滅もないまま40プライ経過したら、自駒からランダムに1つを選んで取る事に集中させる。fb4as = 小盤面 fb4 + AntiStall。条件とシード基準 (20261215) は ver.2.12 計測と同一',
            'vents': '(0,3),(2,1),(2,5) 0-indexed (row,col) = divided-board lower region vents',
            'pieces': '3v3, types = random 3 of 6 base types, mirrored',
            'start_taken': 't0 = t1 = 3 (3p vs 3p); win at taken >= 4 per engine winner()',
            'self_destruct_premise': 'a piece death credits the opponent regardless of cause (engine settle), so losing an own piece with no capture = opponent reaches 4p = loss',
            'cap_plies': CAP,
            'n_pair_positions': n_pair, 'n_mirror_each': n_mirror,
            'seed_base': seed_base,
        },
        'h2h_fb4as_vs_fb3': agg_match(h2h, 'fb4', 'fb3'),
        'mirror_results': {n: agg_match(gs, n, n) for n, gs in mirrors.items()},
        'endings_by_loser_policy': agg_endings_by_loser_policy(all_games),
        'exposure_mirror': {n: agg_exposure(gs) for n, gs in mirrors.items()},
        'policy_stats_all': {n: agg_policy(all_games, n)
                             for n in ('design', 'fb3', 'fb4')},
        'policy_stats_h2h': {n: agg_policy(h2h, n) for n in ('fb3', 'fb4')},
        'policy_stats_mirror': {n: agg_policy(mirrors[n], n)
                                for n in ('fb3', 'fb4', 'design')},
        'elapsed_sec': time.time() - t0,
    }
    with open('/home/hatch/workspace/maze-sim/small4x7_v212as_20261208.json', 'w') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()

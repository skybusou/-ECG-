# fb7 (3プライ試作) パイロット計測 (2026-12-10)
# 条件は run_points_7x7_v34seal.py と同一: 4v4 のみ、シード基準
# 20261215、開始局面は同じ標本の作り方 (seed = seed_base +
# 4*1000003 + i*131)、CAP 800プライ。規模は直接対決のみ:
# 開始局面10件 x 先後 = 20局 (fb7 vs fb6)。
import sys, random, json, time, traceback
from collections import Counter
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import (legal_actions, apply_action, winner,
                          separation_result, blockade_result, apply_release)
from maze_cpu18 import AntiStallVentHuntSealV31
from maze_cpu19 import AntiStallVentHuntSealDeepV31
from maze_forbid5 import self_destruct_flags, has_safe_alternative
from round_lib import gen_position_counts

CAP = 800
SEED_BASE = 20261215
OUT = '/home/hatch/workspace/maze-sim/points_7x7_fb7pilot_20261210.json'


class Timed:
    def __init__(self, inner):
        self.inner = inner
        self.calls = 0
        self.total = 0.0

    @property
    def seal(self):
        return getattr(self.inner, 'seal', False)

    def __call__(self, state, side, rng):
        t0 = time.time()
        a = self.inner(state, side, rng)
        self.total += time.time() - t0
        self.calls += 1
        return a


TIMERS = []


def make_fb7():
    t = Timed(AntiStallVentHuntSealDeepV31())
    TIMERS.append(t)
    return t


FACT = {'fb6': lambda: AntiStallVentHuntSealV31(), 'fb7': make_fb7}


def empty_stats():
    return {'moves': 0, 'sd_any': 0, 'sd_wall': 0, 'sd_wall2': 0,
            'sd_avoidable': 0, 'sd_wall_avoidable': 0, 'sd_mover': 0,
            'sd_bystander': 0, 'sd_multi': 0, 'sd_pieces': 0,
            'vent_only': 0, 'vent_loss': 0, 'own_lost_total': 0}


def start_state(rng):
    st = None
    while st is None:
        st = gen_position_counts(rng, 4, 4)
    pieces, walls, vents, _t0, _t1, turn = st
    return (pieces, walls, vents, 2, 2, turn)


def play_game(state0, pol0, pol1, rng):
    st = state0
    pols = (pol0, pol1)
    stats = [empty_stats(), empty_stats()]
    n_pieces0 = len(st[0])
    cap_total = [0, 0]
    removed_total = 0
    releases = 0
    try:
        for ply in range(1, CAP + 1):
            side = st[5]
            acts = legal_actions(st, side)
            if not acts:
                return (1 - side), ply - 1, stats, 'no_actions', None, releases
            a = pols[side](st, side, rng)
            if a not in acts:
                raise AssertionError(f'illegal action chosen by policy: {a}')
            hsa = has_safe_alternative(st, side)
            nst, cap, gone = apply_action(st, side, a)
            gained = [0, 0]
            foul_settle = nst[2] == 0
            removed_total += len(cap)
            for _c, p in cap:
                gained[1 - p[0]] += 1
                if not foul_settle:
                    cap_total[1 - p[0]] += 1
            if len(nst[0]) + removed_total != n_pieces0:
                raise AssertionError('piece count not conserved')
            if nst[3] - state0[3] != cap_total[0] or nst[4] - state0[4] != cap_total[1]:
                raise AssertionError('taken counts inconsistent with captures')
            if nst[2] & ~st[2]:
                raise AssertionError('vents mask grew')
            flags = self_destruct_flags(st, side, a, nst, cap, gone,
                                        has_safe_alt=hsa)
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
                return (1 - side), ply, stats, 'foul', None, releases
            w = winner(st[0], st[3], st[4], side)
            if w is not None:
                if w == side:
                    return w, ply, stats, 'capture', None, releases
                ending = 'self_destruct' if 'A_self_loss' in flags else 'other_loss'
                return w, ply, stats, ending, None, releases
            sep = separation_result(st, side)
            if sep is not None:
                return sep[0], ply, stats, 'separation_' + sep[1], None, releases
            if blockade_result(st) is None:
                st, rel = apply_release(st)
                if rel:
                    releases += 1
        return None, CAP, stats, 'cap', None, releases
    except Exception:
        return None, -1, stats, 'error', traceback.format_exc(), releases


def run_pair(seed):
    rng0 = random.Random(seed)
    st0 = start_state(rng0)
    out = []
    for first, second in (('fb7', 'fb6'), ('fb6', 'fb7')):
        rng = random.Random(seed * 7919 + (0 if first == 'fb7' else 1))
        p_first, p_second = FACT[first](), FACT[second]()
        res, plies, stats, ending, err, rel_n = play_game(st0, p_first, p_second, rng)
        out.append({'first': first, 'second': second, 'winner': res,
                    'plies': plies, 'stats': stats, 'ending': ending,
                    'error': err, 'releases': rel_n})
    return out


def main():
    games = []
    t0 = time.time()
    for i in range(10):
        seed = SEED_BASE + 4 * 1000003 + i * 131
        games.extend(run_pair(seed))
        print(f'pair {i} done, elapsed {time.time() - t0:.0f}s', flush=True)
    w = {'fb7': 0, 'fb6': 0, 'undecided': 0}
    endings = Counter()
    errors = 0
    plies = []
    releases_total = 0
    sd7 = {'sd_any': 0, 'sd_avoidable': 0, 'moves': 0}
    for g in games:
        endings[g['ending']] += 1
        releases_total += g['releases']
        if g['error']:
            errors += 1
            continue
        plies.append(g['plies'])
        if g['winner'] is None:
            w['undecided'] += 1
        else:
            w[g['first'] if g['winner'] == 0 else g['second']] += 1
        for side in (0, 1):
            if (g['first'] if side == 0 else g['second']) == 'fb7':
                sd7['sd_any'] += g['stats'][side]['sd_any']
                sd7['sd_avoidable'] += g['stats'][side]['sd_avoidable']
                sd7['moves'] += g['stats'][side]['moves']
    decided = w['fb7'] + w['fb6']
    fb7_calls = sum(t.calls for t in TIMERS)
    fb7_time = sum(t.total for t in TIMERS)
    report = {
        'conditions': {
            'note': 'パイロット計測 (参考値)。局数が少ないため数字は参考値。',
            'board': '7x7, 4v4 only',
            'engine': '現行 maze_engine5 (ver.3.5 条件(4)・ver.3.6 通路条件を含む)',
            'fb7': 'maze_cpu19 AntiStallVentHuntSealDeepV31: fb6 の評価・モード判定のまま探索を3プライ化。絞り込み BEAM1=6, OPP_KEEP=3, REPLY_KEEP=6',
            'fb6': 'maze_cpu18 AntiStallVentHuntSealV31 (2プライ)',
            'seed_base': SEED_BASE,
            'start_positions': 'gen_position_counts, seed = seed_base + 4*1000003 + i*131, i=0..9, taken 2/2',
            'cap_plies': CAP,
        },
        'h2h_fb7_vs_fb6': {
            'games': len(games), 'wins': w,
            'win_rate_fb7_decided': (w['fb7'] / decided) if decided else None,
            'plies_mean': sum(plies) / len(plies) if plies else 0.0,
            'endings': dict(endings), 'errors': errors,
            'releases_total': releases_total,
        },
        'fb7_stats': {
            'sd_any': sd7['sd_any'], 'sd_avoidable': sd7['sd_avoidable'],
            'moves': sd7['moves'],
            'think_calls': fb7_calls,
            'think_total_sec': round(fb7_time, 2),
            'think_mean_sec_per_move': round(fb7_time / fb7_calls, 3) if fb7_calls else None,
        },
        'games': games,
        'elapsed_sec': round(time.time() - t0, 1),
    }
    with open(OUT, 'w') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: report[k] for k in ('h2h_fb7_vs_fb6', 'fb7_stats', 'elapsed_sec')},
                     ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()

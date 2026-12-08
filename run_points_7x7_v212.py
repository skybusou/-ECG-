# 7x7 / ポイント先行開始の再計測 (ver.2.12、2026-12-08)
# 本人自身の正本 ver.2.12 に合わせた maze_engine4.py での再計測。
# 接敵は ver.2.7 と同じ (相駒をずらせる状態のこと。通常の駒は移動と
# ずらしが両立せず、横走・縦走の接敵は相駒のマス自体に被さる事だけ。
# 被さった後のずらしは四方対等、《強打》併せ持ちは四方2マスまで、
# 《八方》併せ持ちは斜め4方向にも)。ver.2.12 の差分として、初期配置は
# 自軍同士4歩以上 (敵との最短経路2歩では全ての最短経路の扉を壁に
# する。従来から実装済みだった分)、同時到達の裁定 (双方が同一の処理
# で4点以上なら得点の多い方の勝ち、同点なら手番を実行した陣営の
# 負け) を実装した。反則の仮判定 (孤立した呼吸点の消滅を反復した
# 最終状態) は、呼吸点のマスがグラフに残るため従来の一括判定と一致
# することをテストで確認した。全呼吸点消滅の時に除かれる駒は取得数
# に数えない。条件 (形式・局数・シード基準 20261215) は ver.2.1
# 計測と同一だが、初期配置の規則が変わったため開始局面の標本は
# ver.2.1 計測とは異なる。
import sys, random, json, time, traceback
from collections import Counter
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import legal_actions, apply_action, winner, new_state, separation_result
from maze_cpu7 import design_policy_fb3
from maze_cpu8 import design_policy_fb4
from maze_forbid import self_destruct_flags, has_safe_alternative
from round_lib import gen_position_counts

POLS = {'fb3': design_policy_fb3, 'fb4': design_policy_fb4}
CAP = 800

FORMATS = {
    '4v4': {'pieces': 4, 'start_taken': 2},
    '5v5': {'pieces': 5, 'start_taken': 1},
    '6v6': {'pieces': 6, 'start_taken': 0},
}

def empty_stats():
    return {'moves': 0, 'sd_any': 0, 'sd_wall': 0, 'sd_wall2': 0,
            'sd_avoidable': 0, 'sd_wall_avoidable': 0, 'sd_mover': 0,
            'sd_bystander': 0, 'sd_multi': 0, 'sd_pieces': 0,
            'vent_only': 0, 'vent_loss': 0, 'own_lost_total': 0}

def start_state(rng, fmt):
    spec = FORMATS[fmt]
    n = spec['pieces']
    t = spec['start_taken']
    if n == 6:
        st = new_state(rng)
    else:
        st = None
        while st is None:
            st = gen_position_counts(rng, n, n)
    pieces, walls, vents, _t0, _t1, turn = st
    return (pieces, walls, vents, t, t, turn)

def play_game(state0, pol0, pol1, rng):
    """戻り値: (result, plies, stats_by_side, ending, error)
    result: 0/1 = 勝者, None = 未決着 (上限到達 or エラー)
    ending: 'capture' / 'self_destruct' / 'other_loss' / 'foul' /
            'no_actions' / 'cap' / 'error'"""
    st = state0
    pols = (pol0, pol1)
    stats = [empty_stats(), empty_stats()]
    n_pieces0 = len(st[0])
    cap_total = [0, 0]  # cap_total[s] = s がこの対局中に取った数 (反則時の除去は除く)
    removed_total = 0  # この対局中に除去された駒の総数
    try:
        for ply in range(1, CAP + 1):
            side = st[5]
            acts = legal_actions(st, side)
            if not acts:
                return (1 - side), ply - 1, stats, 'no_actions', None
            a = pols[side](st, side, rng)
            if a not in acts:
                raise AssertionError(f'illegal action chosen by policy: {a}')
            hsa = has_safe_alternative(st, side)
            nst, cap, gone = apply_action(st, side, a)
            # 整合性チェック: 駒数の保存と取得数の増分
            gained = [0, 0]
            # 全呼吸点消滅 (反則) の手で除かれた駒は取得数に数えない
            # (ver.2.7 第8節)。エンジンの取得数との整合はこの分を除く。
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
                return (1 - side), ply, stats, 'foul', None
            w = winner(st[0], st[3], st[4], side)
            if w is not None:
                if w == side:
                    return w, ply, stats, 'capture', None
                ending = 'self_destruct' if 'A_self_loss' in flags else 'other_loss'
                return w, ply, stats, ending, None
            sep = separation_result(st, side)
            if sep is not None:
                return sep[0], ply, stats, 'separation_' + sep[1], None
        return None, CAP, stats, 'cap', None
    except Exception:
        return None, -1, stats, 'error', traceback.format_exc()

def run_pair(seed, fmt, name_a, name_b):
    rng0 = random.Random(seed)
    st0 = start_state(rng0, fmt)
    out = []
    for first, second in ((name_a, name_b), (name_b, name_a)):
        rng = random.Random(seed * 7919 + (0 if first == name_a else 1))
        res, plies, stats, ending, err = play_game(st0, POLS[first], POLS[second], rng)
        out.append({'first': first, 'second': second, 'winner': res,
                    'plies': plies, 'stats': stats, 'ending': ending,
                    'error': err})
    return out

def run_mirror(seed, fmt, name):
    rng0 = random.Random(seed)
    st0 = start_state(rng0, fmt)
    rng = random.Random(seed * 104729 + 7)
    res, plies, stats, ending, err = play_game(st0, POLS[name], POLS[name], rng)
    return {'first': name, 'second': name, 'winner': res, 'plies': plies,
            'stats': stats, 'ending': ending, 'error': err}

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
    errors = 0
    for g in games:
        endings[g['ending']] += 1
        if g['error']:
            errors += 1
            continue
        plies.append(g['plies'])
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
            'endings': dict(endings), 'errors': errors}

def agg_endings_by_loser_policy(games):
    out = {}
    for g in games:
        if g['winner'] is None or g['error']:
            continue
        loser_name = g['second'] if g['winner'] == 0 else g['first']
        out.setdefault(loser_name, Counter())[g['ending']] += 1
    return {k: dict(v) for k, v in out.items()}

def _load_raw(raw_path):
    try:
        with open(raw_path) as f:
            return json.load(f)
    except Exception:
        return {'formats': {}}

def _save_raw(raw_path, raw):
    tmp = raw_path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(raw, f, ensure_ascii=False)
    import os
    os.replace(tmp, raw_path)

def main():
    n_pair = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    n_mirror = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    seed_base = int(sys.argv[3]) if len(sys.argv) > 3 else 20261215
    formats = sys.argv[4].split(',') if len(sys.argv) > 4 else list(FORMATS)
    out_path = (sys.argv[5] if len(sys.argv) > 5 else
                '/home/hatch/workspace/maze-sim/points_7x7_v212_20261208.json')
    raw_path = out_path + '.raw.json'
    raw = _load_raw(raw_path)
    t0 = time.time()
    report = {'conditions': {
        'board': '7x7 (49 cells), standard vents',
        'model': 'ver.2.12 model (2026-12-08 本人自身の正本: 接敵は相駒をずらせる状態のこと。通常の駒は移動とずらしが両立せず、横走・縦走の接敵は相駒のマス自体に被さる事だけ。被さった後のずらしは四方対等、《強打》併せ持ちは四方2マスまで、《八方》併せ持ちは斜め4方向にも。初期配置は自軍同士4歩以上で、敵との最短経路2歩では全ての最短経路の扉を壁にする。双方が同一の処理で4点以上に到達した場合は得点の多い方の勝ち、同点なら手番を実行した陣営の負け。全呼吸点消滅の時に除かれる駒は取得数に数えない。分断と封殺は従来どおり。条件とシード基準 (20261215) は ver.2.1 計測と同一だが、初期配置の規則変更により開始局面の標本は異なる',
        'counting': 'piece death credits the opponent regardless of cause (engine settle); win at taken >= 4 or opponent annihilation (engine winner())',
        'formats': {f: {'pieces_each': FORMATS[f]['pieces'],
                        'start_taken_each': FORMATS[f]['start_taken'],
                        'captures_needed': 4 - FORMATS[f]['start_taken']}
                    for f in formats},
        'start_positions': '6v6: new_state; 5v5/4v4: gen_position_counts (advanced position, pieces removed, all pieces in >=2-vent regions), taken counts overwritten to the format values',
        'cap_plies': CAP,
        'n_pair_positions_per_format': n_pair,
        'n_mirror_each_per_format': n_mirror,
        'seed_base': seed_base,
    }, 'formats': {}}
    for fmt in formats:
        fraw = raw['formats'].setdefault(fmt, {'h2h': [], 'mirrors': {}})
        h2h = fraw['h2h']
        start_pair = len(h2h) // 2
        if start_pair:
            print(f'{fmt} resume: h2h pairs {start_pair}/{n_pair} already done',
                  flush=True)
        for i in range(start_pair, n_pair):
            h2h.extend(run_pair(seed_base + FORMATS[fmt]['pieces'] * 1000003 + i * 131,
                                 fmt, 'fb4', 'fb3'))
            _save_raw(raw_path, raw)
            if (i + 1) % 20 == 0:
                print(f'{fmt} h2h pairs {i + 1}/{n_pair} elapsed {time.time() - t0:.0f}s',
                      flush=True)
        mirrors = {}
        for name in ('fb3', 'fb4'):
            gs = fraw['mirrors'].setdefault(name, [])
            start_m = len(gs)
            if start_m:
                print(f'{fmt} resume: mirror {name} {start_m}/{n_mirror} already done',
                      flush=True)
            for i in range(start_m, n_mirror):
                gs.append(run_mirror(seed_base + FORMATS[fmt]['pieces'] * 1000003
                                     + 500000 + i * 137, fmt, name))
                _save_raw(raw_path, raw)
            mirrors[name] = gs
            print(f'{fmt} mirror {name} done elapsed {time.time() - t0:.0f}s',
                  flush=True)
        all_games = h2h + mirrors['fb3'] + mirrors['fb4']
        errors = [g['error'] for g in all_games if g['error']]
        report['formats'][fmt] = {
            'h2h_fb4_vs_fb3': agg_match(h2h, 'fb4', 'fb3'),
            'mirror_results': {n: agg_match(gs, n, n) for n, gs in mirrors.items()},
            'endings_by_loser_policy': agg_endings_by_loser_policy(all_games),
            'policy_stats_all': {n: agg_policy(all_games, n) for n in ('fb3', 'fb4')},
            'policy_stats_h2h': {n: agg_policy(h2h, n) for n in ('fb3', 'fb4')},
            'policy_stats_mirror': {n: agg_policy(mirrors[n], n) for n in ('fb3', 'fb4')},
            'n_errors': len(errors),
            'first_error': errors[0] if errors else None,
        }
        # 形式ごとにチェックポイント保存 (長時間計測の途中結果を残す)
        report['elapsed_sec'] = time.time() - t0
        with open(out_path, 'w') as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print(f'{fmt} checkpoint saved elapsed {time.time() - t0:.0f}s', flush=True)
    report['elapsed_sec'] = time.time() - t0
    with open(out_path, 'w') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()

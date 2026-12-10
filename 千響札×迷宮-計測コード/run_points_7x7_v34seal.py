# 7x7 / ポイント先行開始の再計測 (ルール正本 ver.3.1、2026-12-09)
# ver.2.12 + 膠着対策の計測 (run_points_7x7_v212as.py) と同じ条件・
# シード系・開始局面の標本で、ルールモデルだけを ver.3.1 に替えた
# 再計測。差分は:
#  ・エンジンが maze_engine5 (白駒の接敵は隣接+通常ずらしと接近、
#    八方の後ろ側は両方+ R1経路判定、爆壁の接敵はP基準)。
#  ・新ルール「硬直解消」(第2部): 手番終了時、反則・通常勝敗・分断
#    の判定で決着しなかった場合に限り、⑥封殺の判定 (この計測ループ
#    では従来どおり終局扱いにはしない) も済ませた上で、⑦として
#    判定・適用する。発動回数は対局ごとに数える。
#  ・fb3 は maze_cpu16 (engine5 移植版) で、探索中の盤面の更新にも
#    ⑦硬直解消を含む (第3部の記述どおり)。
#  ・fb5 は maze_cpu17: fb4 (maze_cpu14) + 膠着対策 (maze_cpu15 と
#    同じ発動条件・集中方針) + 本人の裁定 (2026-12-09) に基づく
#    硬直解消後の呼吸点ハント (線通路の壁が開いた機会に、呼吸点の
#    合計を3つ以下へ持ち込む方向へ評価を傾ける)。
# 対戦カードは fb5 vs fb3 の直接対決と両者のミラー。形式は本人の
# 指示で 4v4 のみ。シード基準 20261215、開始局面の標本は前回の
# ver.3.1 計測 (run_points_7x7_v31.py) と同一。
import sys, random, json, time, traceback
from collections import Counter
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import (legal_actions, apply_action, winner, new_state,
                          separation_result, blockade_result, apply_release)
from maze_cpu16 import design_policy_fb3_v31
from maze_cpu18 import AntiStallVentHuntSealV31
from maze_forbid5 import self_destruct_flags, has_safe_alternative
from round_lib import gen_position_counts

FACT = {'fb3': lambda: design_policy_fb3_v31, 'fb6': lambda: AntiStallVentHuntSealV31()}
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
    releases = 0  # この対局中に硬直解消が発動した回数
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
            # ⑦硬直解消 (第2部): ①〜⑥で決着しなかった場合に限り
            # 判定する。封殺はこの計測ループでは終局扱いにしない
            # (従来どおり) が、⑦より先の⑥であるため、封殺が成立
            # している手番では発動しない。
            if blockade_result(st) is None:
                st, rel = apply_release(st)
                if rel:
                    releases += 1
        return None, CAP, stats, 'cap', None, releases
    except Exception:
        return None, -1, stats, 'error', traceback.format_exc(), releases

def run_pair(seed, fmt, name_a, name_b):
    rng0 = random.Random(seed)
    st0 = start_state(rng0, fmt)
    out = []
    for first, second in ((name_a, name_b), (name_b, name_a)):
        rng = random.Random(seed * 7919 + (0 if first == name_a else 1))
        p_first, p_second = FACT[first](), FACT[second]()
        res, plies, stats, ending, err, rel_n = play_game(st0, p_first, p_second, rng)
        seal_on = any(getattr(p, 'seal', False) for p in (p_first, p_second))
        out.append({'first': first, 'second': second, 'winner': res,
                    'plies': plies, 'stats': stats, 'ending': ending,
                    'error': err, 'releases': rel_n,
                    'seal_triggered': seal_on})
    return out

def run_mirror(seed, fmt, name):
    rng0 = random.Random(seed)
    st0 = start_state(rng0, fmt)
    rng = random.Random(seed * 104729 + 7)
    p_first, p_second = FACT[name](), FACT[name]()
    res, plies, stats, ending, err, rel_n = play_game(st0, p_first, p_second, rng)
    seal_on = any(getattr(p, 'seal', False) for p in (p_first, p_second))
    return {'first': name, 'second': name, 'winner': res, 'plies': plies,
            'stats': stats, 'ending': ending, 'error': err, 'releases': rel_n,
            'seal_triggered': seal_on}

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
                '/home/hatch/workspace/maze-sim/points_7x7_v34seal_20261209.json')
    raw_path = out_path + '.raw.json'
    raw = _load_raw(raw_path)
    t0 = time.time()
    report = {'conditions': {
        'board': '7x7 (49 cells), standard vents',
        'model': 'ルール正本 ver.3.1 (2026-12-09): 白駒の接敵は隣接+通常ずらしと直線2マス先からの接近のみ (被さり・四方は対等を廃止)。八方の後ろ側は R1とその左右とBの斜め後ろの両方 (R1の左右はR1経路で壁判定)。爆壁の接敵はP基準。新ルール「硬直解消」を手番終了時⑦に適用 (封殺成立時は発動しない)。fb6 = maze_cpu18 (fb5 = maze_cpu17 の全要素 + 本人の指示 2026-12-09 に基づく塞ぎ方針: 1往復両陣営のどの駒も位置が変わらなければ塞ぎモードに入り、線通路の壁減点を止めて、部屋を分ける壁・相手だけの部屋・塞ぎポストへの接近を評価する)、fb3 = maze_cpu16。探索中の盤面更新にも⑦を含む。形式は 4v4 のみ (本人の指示)。条件とシード基準 (20261215)、開始局面の標本は前回の ver.3.1 計測と同一',
        'counting': 'piece death credits the opponent regardless of cause (engine settle); win at taken >= 4 or opponent annihilation (engine winner())',
        'formats': {f: {'pieces_each': FORMATS[f]['pieces'],
                        'start_taken_each': FORMATS[f]['start_taken'],
                        'captures_needed': 4 - FORMATS[f]['start_taken']}
                    for f in formats},
        'start_positions': '6v6: new_state; 5v5/4v4: gen_position_counts (advanced position, pieces removed, all pieces in >=2-vent regions), taken counts overwritten to the format values',
        'cap_plies': CAP,
        'engine_base_note': '土台は現行 maze_engine5 (ver.3.4 の裁定: 白駒の間のマスへの単独移動を生成する) で、fb5 の前回数字 (直接対決 fb5 39勝・fb3 29勝・未決着32、決着内勝率57.4%、points_7x7_v31hunt_20261209.json) は ver.3.4 反映前のエンジンで計測されたもの。土台が違うため単純比較はできない。fb3 も現行エンジンの合法手で動く。',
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
                                 fmt, 'fb6', 'fb3'))
            _save_raw(raw_path, raw)
            if (i + 1) % 20 == 0:
                print(f'{fmt} h2h pairs {i + 1}/{n_pair} elapsed {time.time() - t0:.0f}s',
                      flush=True)
        mirrors = {}
        for name in ('fb3', 'fb6'):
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
        all_games = h2h + mirrors['fb3'] + mirrors['fb6']
        errors = [g['error'] for g in all_games if g['error']]
        report['formats'][fmt] = {
            'h2h_fb6_vs_fb3': agg_match(h2h, 'fb6', 'fb3'),
            'mirror_results': {n: agg_match(gs, n, n) for n, gs in mirrors.items()},
            'endings_by_loser_policy': agg_endings_by_loser_policy(all_games),
            'policy_stats_all': {n: agg_policy(all_games, n) for n in ('fb3', 'fb6')},
            'policy_stats_h2h': {n: agg_policy(h2h, n) for n in ('fb3', 'fb6')},
            'policy_stats_mirror': {n: agg_policy(mirrors[n], n) for n in ('fb3', 'fb6')},
            'n_errors': len(errors),
            'first_error': errors[0] if errors else None,
            'seal_triggered_games': sum(1 for g in all_games if g.get('seal_triggered')),
            'seal_triggered_h2h': sum(1 for g in h2h if g.get('seal_triggered')),
            'releases_total': sum(g.get('releases', 0) for g in all_games),
            'releases_games': sum(1 for g in all_games if g.get('releases', 0) > 0),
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

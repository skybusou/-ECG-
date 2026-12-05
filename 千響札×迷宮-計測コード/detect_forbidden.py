# 禁じ手検出 (2026-12-05)
# 手順:
#  1. 対戦 (eval 中心 + design 戦少数) から局面をサンプリングする。
#  2. 各局面で design_policy の内部手順 (静的絞り込み→相手最善応手→最終評価) を
#     再現し、ビーム内全候補の2手読み価値を得る。
#  3. 各候補を maze_forbid.pattern_flags で分類し、パターン手と最善手の価値差、
#     design_policy が実際にパターン手を選ぶ頻度を集計する。
import sys, time, random, json
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import legal_actions, apply_action, winner, new_state
from maze_cpu4 import (design_policy, eval2_mob, eval1_base, evaluate_design,
                       BEAM_PRE, BEAM)
from maze_forbid import pattern_flags

OUT = open('/home/hatch/workspace/maze-sim/detect_20261205.log', 'w', buffering=1)

def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    OUT.write(line + '\n')

# ---------- 局面サンプリング ----------
def sample_positions():
    seen = {}
    def snap(st):
        key = (frozenset(st[0].items()), st[1], st[2], st[5])
        if key not in seen:
            seen[key] = st
    def run(pol_a, pol_b, games, seed0, every=3):
        rng_master = random.Random(seed0)
        for g in range(games):
            rng = random.Random(rng_master.randrange(1 << 30))
            st = new_state(rng)
            pols = {0: pol_a, 1: pol_b} if g % 2 == 0 else {0: pol_b, 1: pol_a}
            for t in range(300):
                if t >= 6 and t % every == 0:
                    snap(st)
                side = st[5]
                a = pols[side](st, side, rng)
                st, _c, _g = apply_action(st, side, a)
                if st[2] == 0:
                    break
                if winner(st[0], st[3], st[4], side) is not None:
                    break
    log('サンプリング: eval1 ミラー 10試合')
    run(eval1_base, eval1_base, 10, 9100)
    log(f'  局面数 {len(seen)}')
    log('サンプリング: eval1 vs eval2_mob 6試合')
    run(eval1_base, eval2_mob, 6, 9200)
    log(f'  局面数 {len(seen)}')
    log('サンプリング: design vs eval2_mob 3試合')
    run(design_policy, eval2_mob, 3, 9300)
    log(f'  局面数 {len(seen)}')
    return list(seen.values())

# ---------- design_policy の価値計算の再現 ----------
def beam_values(state, side):
    """design_policy と同じ手順でビーム候補の2手読み価値を返す。
    戻り値: {action: value} (即勝ち手がある場合はその手だけを大きな値で返す)"""
    acts = legal_actions(state, side, exclude_foul=True)
    if not acts:
        acts = legal_actions(state, side)
    opp = 1 - side
    scored = []
    for a in acts:
        st, cap, _gone = apply_action(state, side, a)
        if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
            return {a: 99999.0}, {a: (st, cap)}
        scored.append((evaluate_design(st, side, use_reach=False), a, st, cap))
    scored.sort(key=lambda x: -x[0])
    beam = []
    for _s, a, st, cap in scored[:BEAM_PRE]:
        beam.append((evaluate_design(st, side), a, st, cap))
    beam.sort(key=lambda x: -x[0])
    vals = {}
    for _s, a, st, cap in beam[:BEAM]:
        opp_best_val = None
        opp_best_st = None
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            v = evaluate_design(st2, opp, use_reach=False)
            if opp_best_val is None or v > opp_best_val:
                opp_best_val = v
                opp_best_st = st2
        vals[a] = evaluate_design(opp_best_st, side) if opp_best_st is not None else _s
    meta = {a: (st, cap) for _s, a, st, cap in beam}
    return vals, meta

def main():
    t_start = time.time()
    positions = sample_positions()
    log(f'サンプリング完了: {len(positions)} 局面 ({time.time()-t_start:.0f}s)')
    if len(positions) > 130:
        positions = random.Random(555).sample(positions, 130)
        log(f'解析対象を 130 局面に抽出')
    rng = random.Random(777)
    stats = {}
    chosen_stats = {'total': 0, 'pattern': 0}
    n_pos = 0
    for i, st in enumerate(positions):
        side = st[5]
        vals, meta = beam_values(st, side)
        if not vals:
            continue
        best_val = max(vals.values())
        # policy の実際の選択
        chosen = design_policy(st, side, rng)
        chosen_stats['total'] += 1
        cst, ccap, _ = apply_action(st, side, chosen)
        cflags = pattern_flags(st, side, chosen, cst, ccap)
        if cflags:
            chosen_stats['pattern'] += 1
        for a, v in vals.items():
            ast, acap = meta[a]
            flags = pattern_flags(st, side, a, ast, acap)
            for f in flags:
                s = stats.setdefault(f, {'beam_n': 0, 'losses': [], 'chosen': 0})
                s['beam_n'] += 1
                s['losses'].append(best_val - v)
            if a == chosen and flags:
                for f in flags:
                    stats[f]['chosen'] += 1
        n_pos += 1
        if n_pos % 20 == 0:
            log(f'  解析 {n_pos} 局面 ({time.time()-t_start:.0f}s)')
    log(f'解析完了: {n_pos} 局面 ({time.time()-t_start:.0f}s)')
    log(f"design_policy の選択: 全 {chosen_stats['total']} 手中 パターン該当 {chosen_stats['pattern']} 手")
    summary = {}
    for f, s in sorted(stats.items()):
        losses = sorted(s['losses'])
        n = len(losses)
        mean = sum(losses) / n if n else 0.0
        med = losses[n // 2] if n else 0.0
        log(f"{f}: ビーム内出現 {n} 回, policy選択 {s['chosen']} 回, "
            f"最善手との価値差 平均 {mean:.1f} / 中央値 {med:.1f} / 最小 {losses[0]:.1f} / 最大 {losses[-1]:.1f}")
        summary[f] = {'beam_n': n, 'chosen': s['chosen'], 'loss_mean': mean,
                      'loss_median': med, 'loss_min': losses[0], 'loss_max': losses[-1]}
    with open('/home/hatch/workspace/maze-sim/detect_20261205.json', 'w') as fp:
        json.dump({'positions': n_pos, 'chosen': chosen_stats, 'patterns': summary}, fp,
                  ensure_ascii=False, indent=1)
    log('== 検出完了 ==')
    OUT.close()

if __name__ == '__main__':
    main()

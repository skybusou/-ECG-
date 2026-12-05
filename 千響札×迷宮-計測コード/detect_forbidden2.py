# 禁じ手検出 第2パス (2026-12-05): C の絞り込みと A の内訳確認
# 第1パスと同じ種列で同じ 103 局面を再現し、追加パターンの価値差を測る。
import sys, time, random, json
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import apply_action, winner
from maze_cpu4 import design_policy
from maze_forbid import open_degree
from detect_forbidden import sample_positions, beam_values

OUT = open('/home/hatch/workspace/maze-sim/detect2_20261205.log', 'w', buffering=1)

def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    OUT.write(line + '\n')

def refined_flags(state, side, action, post, captured):
    pieces, walls, vents, _a, _b, _t = state
    ppieces, pwalls, pvents, pt0, pt1, _pt = post
    flags = set()
    detail = {}
    if post[2] != 0 and winner(ppieces, pt0, pt1, side) == side:
        return flags, detail
    own_cap = sum(1 for _c, p in captured if p[0] == side)
    opp_cap = sum(1 for _c, p in captured if p[0] != side)
    src, dest, disp, _pre, _wb = action
    if own_cap >= 1 and opp_cap == 0:
        flags.add('A_any')
        detail['A_synth'] = (disp == -2)
        detail['A_vents_lost'] = bin(vents).count('1') - bin(pvents).count('1')
        if disp != -2:
            flags.add('A2_nonsynth')
    if opp_cap == 0:
        # 動いた駒の経路 (合成では動かない)
        if disp != -2 and dest != src:
            pre_d = open_degree(walls, src)
            post_d = open_degree(pwalls, dest)
            if post_d <= 1 and pre_d >= 3:
                flags.add('C_mover_deg1')
            if pre_d - post_d >= 2 and post_d <= 2:
                flags.add('C_mover_drop2')
        # 壁で締められる他の自駒
        for cell, p in ppieces.items():
            if p[0] != side:
                continue
            if disp != -2 and cell == dest and src != dest:
                continue  # 動いた駒は上で処理
            if open_degree(pwalls, cell) <= 1 and open_degree(walls, cell) >= 3:
                flags.add('C_wall_deg1')
                break
    return flags, detail

def main():
    t0 = time.time()
    positions = sample_positions()
    log(f'局面再現: {len(positions)} ({time.time()-t0:.0f}s)')
    rng = random.Random(777)
    stats = {}
    a_details = []
    for i, st in enumerate(positions):
        side = st[5]
        vals, meta = beam_values(st, side)
        if not vals:
            continue
        best_val = max(vals.values())
        chosen = design_policy(st, side, rng)
        for a, v in vals.items():
            ast, acap = meta[a]
            flags, detail = refined_flags(st, side, a, ast, acap)
            if 'A_any' in flags:
                a_details.append({'chosen': a == chosen, 'loss': best_val - v, **detail})
            for f in flags:
                if f == 'A_any':
                    continue
                s = stats.setdefault(f, {'beam_n': 0, 'losses': [], 'chosen': 0})
                s['beam_n'] += 1
                s['losses'].append(best_val - v)
                if a == chosen:
                    s['chosen'] += 1
    log(f'解析完了 ({time.time()-t0:.0f}s)')
    log(f'A (自駒のみ喪失) の内訳: {len(a_details)} 件')
    for d in a_details:
        log(f"  A詳細: synth={d['A_synth']}, vents_lost={d['A_vents_lost']}, "
            f"loss={d['loss']:.1f}, chosen={d['chosen']}")
    summary = {}
    for f, s in sorted(stats.items()):
        losses = sorted(s['losses'])
        n = len(losses)
        mean = sum(losses) / n if n else 0.0
        med = losses[n // 2] if n else 0.0
        log(f"{f}: ビーム内出現 {n} 回, policy選択 {s['chosen']} 回, "
            f"価値差 平均 {mean:.1f} / 中央値 {med:.1f} / 最小 {losses[0]:.1f} / 最大 {losses[-1]:.1f}")
        summary[f] = {'beam_n': n, 'chosen': s['chosen'], 'loss_mean': mean,
                      'loss_median': med, 'loss_min': losses[0], 'loss_max': losses[-1]}
    with open('/home/hatch/workspace/maze-sim/detect2_20261205.json', 'w') as fp:
        json.dump({'patterns': summary, 'A_details': a_details}, fp, ensure_ascii=False, indent=1)
    log('== 第2パス完了 ==')
    OUT.close()

if __name__ == '__main__':
    main()

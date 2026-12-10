#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』画面なしの自動対戦（計画書の作る順番 2）

単純な方針同士で何百戦も回し、次を確認する:
  - 全戦が決着すること（未決着・無限ループが無いこと）。
    48ターン目の敗北宣言があるため、対戦は構造的に必ず終わる。
  - 石の総数が全手番で「7＋3×進行上昇回数（最大16）」と
    一致すること（色別の内訳と、ルビーの保存も含めて毎手検査）。
  - ルビーが周期どおりに置かれること（対戦が終わったターンより
    前の周期は全て実行されていること）。
  - 48ターン目の敗北宣言が正しく働くこと（守り対温存の組で
    敗北宣言の経路を実際に通す）。
"""

import json
import sys
from collections import Counter

from config import WORKER, CHARON
from engine import Engine
from policies import POLICIES


def play_game(engine, policies):
    """1局を最後まで進め、(最終状態, 整合性エラーのリスト) を返す。
    policies は {player: 方針関数}。カロン側の方針が「カロンの
    思考」にあたる差し替え可能な関数である。"""
    s = engine.new_state()
    errors = list(engine.check_integrity(s))
    guard = 0
    while True:
        guard += 1
        if guard > 500:
            errors.append('driver guard tripped (possible infinite loop)')
            break
        s = engine.settle(s)
        errors.extend(engine.check_integrity(s))
        if s['phase'] == 'over':
            break
        moves = engine.legal_moves(s)
        if s['phase'] == 'placement' and not moves:
            s = engine.skip_placement(s)
            errors.extend(engine.check_integrity(s))
            continue
        if not moves:
            errors.append('no legal moves in phase %s' % s['phase'])
            break
        move = policies[s['current']](engine, s, s['current'], moves)
        if move not in moves:
            errors.append('policy returned non-legal move: %r' % (move,))
            break
        s = engine.apply(s, move)
        errors.extend(engine.check_integrity(s))
    return s, errors


def ruby_invariant_ok(engine, state):
    """ルビーの使用回数が、対戦の終わったターンより前の周期の
    数と一致すること。敗北宣言で終わった場合は6回全て。"""
    end_turn = state['turn']
    expected = sum(1 for t in engine.config['ruby_turns'] if t < end_turn)
    if state['win_reason'] == 'concession':
        expected = len(engine.config['ruby_turns'])
    return state['stats']['ruby_uses'] == expected


def run_batch(name, worker_policy, charon_policy, games, seed_base):
    agg = Counter()
    turn_sum = 0
    examples = []
    for i in range(games):
        engine = Engine(seed=seed_base + i)
        policies = {WORKER: worker_policy, CHARON: charon_policy}
        s, errors = play_game(engine, policies)
        agg['games'] += 1
        if errors:
            agg['integrity_errors'] += len(errors)
            if len(examples) < 3:
                examples.append({'game': i, 'errors': errors[:3]})
        if s['phase'] == 'over':
            agg['finished'] += 1
        else:
            agg['unfinished'] += 1
        if s['winner'] == WORKER:
            agg['worker_wins'] += 1
        elif s['winner'] == CHARON:
            agg['charon_wins'] += 1
        agg['reason_' + str(s['win_reason'])] += 1
        if s['win_reason'] == 'concession':
            agg['concession_games'] += 1
            if s['stats']['ruby_uses'] == len(engine.config['ruby_turns']):
                agg['concession_with_ruby6'] += 1
        if not ruby_invariant_ok(engine, s):
            agg['ruby_invariant_violations'] += 1
            if len(examples) < 3:
                examples.append({'game': i, 'ruby_uses':
                                 s['stats']['ruby_uses'],
                                 'end_turn': s['turn'],
                                 'reason': s['win_reason']})
        if s['turn'] > engine.config['concession_turn']:
            agg['over_concession_turn'] += 1
        turn_sum += s['turn']
        agg['ruby_uses_total'] += s['stats']['ruby_uses']
        agg['shumatsu_uses'] += s['stats']['shumatsu_uses']
        agg['kuro_uses'] += s['stats']['kuro_uses']
        agg['units_removed'] += s['stats']['units_removed']
        agg['forced_passes'] += s['stats']['forced_passes']
    agg['avg_end_turn'] = round(turn_sum / games, 2) if games else 0
    result = {'batch': name, 'worker_policy': worker_policy.__name__,
              'charon_policy': charon_policy.__name__, **agg}
    if examples:
        result['examples'] = examples
    return result


def main():
    batches = [
        ('A simple vs simple', POLICIES['simple'], POLICIES['simple'],
         600, 20261207),
        ('B random vs random', POLICIES['random'], POLICIES['random'],
         400, 20271207),
        ('C1 simple vs random', POLICIES['simple'], POLICIES['random'],
         200, 20281207),
        ('C2 random vs simple', POLICIES['random'], POLICIES['simple'],
         200, 20291207),
        ('D guard vs hoard (concession path)', POLICIES['guard'],
         POLICIES['hoard'], 200, 20301207),
    ]
    results = []
    for name, wp, cp, games, seed_base in batches:
        r = run_batch(name, wp, cp, games, seed_base)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False))
    total_games = sum(r['games'] for r in results)
    total_finished = sum(r['finished'] for r in results)
    total_errors = sum(r.get('integrity_errors', 0) for r in results)
    total_ruby_viol = sum(r.get('ruby_invariant_violations', 0)
                          for r in results)
    summary = {
        'total_games': total_games,
        'total_finished': total_finished,
        'total_integrity_errors': total_errors,
        'total_ruby_invariant_violations': total_ruby_viol,
        'batches': results,
    }
    with open('results_engine.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print('TOTAL games=%d finished=%d integrity_errors=%d '
          'ruby_invariant_violations=%d'
          % (total_games, total_finished, total_errors, total_ruby_viol))
    if (total_finished != total_games or total_errors or total_ruby_viol):
        sys.exit(1)


if __name__ == '__main__':
    main()

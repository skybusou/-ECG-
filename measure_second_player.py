#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""刻響盤・後手スタート計測（難易度叩き台の未測分）

叩き台 ~/workspace/user/刻響盤-難易度-叩き台-2026-12-09.md §2(2) の
「後手スタートの測定はまだ」を埋めるための計測。engine.py には
手を入れない（別スクリプト内で Engine を継承して先攻だけ切替）。

後手スタートの扱い（測定上の前提。ルール本文の変更ではない）:
- 先攻をカロンにするだけでは、ルビー周期（26・30・…・46）と
  敗北宣言（48）が「カロンの出番＝偶数ターン」に結びついている
  ため、どちらも発動しなくなる。なので、ルビーと敗北宣言は
  「カロンの何回目の出番か」で読み替える。
  先手時: カロンの出番は偶数ターン。ルビー初回26 = カロンの13回目、
  敗北宣言48 = カロンの24回目。
  後手時: カロンの出番は奇数ターン。ルビー初回25 = カロンの13回目、
  敗北宣言47 = カロンの24回目。よって ruby_turns を
  [25,29,33,37,41,45]、concession_turn を 47 に上書きする。
- 進行の上がるターン（5・11・19）は通し番号のまま。先手・後手で
  どちらが先に新しい進行の配給を受けるかは入れ替わるが、それは
  後手スタートという条件そのものに含まれる。
- 両腕とも単純方針同士・各300局・同一シード集合（基数 20261210）
  で回し、先手・後手の差だけを比べる。叩き台の 222勝/78勝とは
  シード基数と設定表の版が違うため、直接の突き合わせではなく、
  ここでの先手腕を対照とする。
"""
import json
import sys
from collections import Counter

sys.path.insert(0, '/home/hatch/workspace/kokukyoban-engine')

from config import WORKER, CHARON
from engine import Engine
from policies import POLICIES
from auto_battle import play_game, ruby_invariant_ok


class FirstPlayerEngine(Engine):
    def __init__(self, first_player, **kw):
        super().__init__(**kw)
        self._first = first_player

    def new_state(self):
        s = super().new_state()
        s['current'] = self._first
        return s


def run_arm(name, first_player, config_override, games, seed_base):
    agg = Counter()
    turn_sum = 0
    examples = []
    for i in range(games):
        engine = FirstPlayerEngine(
            first_player, config=config_override, seed=seed_base + i)
        policies = {WORKER: POLICIES['simple'],
                    CHARON: POLICIES['simple']}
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
        if not ruby_invariant_ok(engine, s):
            agg['ruby_invariant_violations'] += 1
            if len(examples) < 3:
                examples.append({'game': i,
                                 'ruby_uses': s['stats']['ruby_uses'],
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
    result = {'arm': name, 'first_player': first_player,
              'config_override': config_override, 'seed_base': seed_base,
              'worker_policy': 'simple_policy',
              'charon_policy': 'simple_policy', **agg}
    if examples:
        result['examples'] = examples
    return result


def main():
    games = 300
    seed_base = 20261210
    arms = [
        ('S worker-first (baseline)', WORKER, None),
        ('G charon-first (worker second)', CHARON,
         {'ruby_turns': [25, 29, 33, 37, 41, 45],
          'concession_turn': 47}),
    ]
    results = []
    for name, first, override in arms:
        r = run_arm(name, first, override, games, seed_base)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False))
    out = {'games_per_arm': games, 'seed_base': seed_base,
           'note': 'paired seeds; same simple-vs-simple policies both arms',
           'arms': results}
    with open('/tmp/second_player_results.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    bad = sum(r.get('integrity_errors', 0)
              + r.get('ruby_invariant_violations', 0)
              + r.get('unfinished', 0) for r in results)
    print('DONE bad=%d' % bad)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Replay chat game 2 (seed 138904694) from chat_game_state.json history,
stop at two checkpoints, and ask fb6 / fb7 what they would play as the user.
Does NOT touch the real state file: STATE_PATH is redirected here.
"""
import sys, os, json, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
import chat_game as cg

BASE = '/home/hatch/workspace/tmp-replay'
cg.STATE_PATH = os.path.join(BASE, 'maze_replay_state.json')
if os.path.exists(cg.STATE_PATH):
    os.remove(cg.STATE_PATH)

with open('/home/hatch/workspace/maze-sim/chat_game_state.json') as f:
    real = json.load(f)
hist = real['history']
seed = real['seed']
print('seed', seed, 'history entries', len(hist))

out = cg.cmd_new(seed)
data = cg.load_data()
assert data['history'][0] == hist[0], ('CPU first move mismatch', data['history'][0], hist[0])
print('OK cpu first move matches')

from maze_engine5 import legal_actions, apply_action, winner
from maze_cpu18 import AntiStallVentHuntSealV31
from maze_cpu19 import AntiStallVentHuntSealDeepV31

def find_user_action(st, want_text):
    for cell, p in sorted(st[0].items()):
        if p[0] != cg.USER:
            continue
        acts = cg._options_for(st, cell)
        for i, a in enumerate(acts, 1):
            nst, cap, gone = apply_action(st, cg.USER, a)
            desc = cg.describe_action(st, cg.USER, a, cap, gone)
            if desc == want_text:
                return cell, i, a
    return None

def coord_str(cell):
    return f'({cell // 7 + 1},{cell % 7 + 1})'

idx_final = len(hist) - 1
idx_prev_user = len(hist) - 3
print('final idx', idx_final, 'prev user idx', idx_prev_user)
print('final:', hist[idx_final])
print('prev user:', hist[idx_prev_user])

checkpoints = {}
j = 1
while j < len(hist):
    if j in (idx_prev_user, idx_final):
        st = cg.state_from_json(cg.load_data()['state'])
        checkpoints[j] = st
        print(f'CHECKPOINT before hist[{j}]:', hist[j])
    entry = hist[j]
    assert entry.startswith('ユ（あなた）: '), (j, entry)
    want = entry[len('ユ（あなた）: '):]
    data = cg.load_data()
    st = cg.state_from_json(data['state'])
    found = find_user_action(st, want)
    assert found, f'no matching action for hist[{j}]: {want}'
    cell, num, a = found
    res = cg.cmd_play(coord_str(cell), str(num))
    data = cg.load_data()
    assert data['history'][j] == entry, (j, data['history'][j], entry)
    if j + 1 < len(hist):
        assert data['history'][j + 1] == hist[j + 1], (
            'CPU reply mismatch at', j + 1, data['history'][j + 1], hist[j + 1])
        print(f'OK replayed hist[{j}] + cpu reply')
    else:
        print(f'OK replayed final hist[{j}]')
    j += 2

print('replay complete, over =', cg.load_data()['over'],
      'result =', cg.load_data()['result'])

def test_checkpoint(label, st, actual_idx):
    print(f'\n=== {label} ===')
    print('score t0/t1:', st[3], st[4], 'turn:', st[5])
    acts = legal_actions(st, cg.USER)
    print('legal actions for user:', len(acts))
    want = hist[actual_idx][len('ユ（あなた）: '):]
    found = find_user_action(st, want)
    actual_a = found[2] if found else None
    print('user actual move:', want, '-> in legal:', bool(found))
    for name, pol in (('fb6', AntiStallVentHuntSealV31()),
                      ('fb7', AntiStallVentHuntSealDeepV31())):
        rng = random.Random(0)
        import time
        t0 = time.time()
        a = pol(st, cg.USER, rng)
        dt = time.time() - t0
        assert a in acts, (name, 'illegal choice')
        nst, cap, gone = apply_action(st, cg.USER, a)
        desc = cg.describe_action(st, cg.USER, a, cap, gone)
        nst2, result, rel = cg.end_of_turn(nst, cg.USER)
        ends = result['text'] if result else None
        same = (a == actual_a)
        print(f'{name}: same_as_user={same} ends_game={ends} [think {dt:.2f}s]\n  {desc}')
    if actual_a is not None:
        nst, cap, gone = apply_action(st, cg.USER, actual_a)
        nst2, result, rel = cg.end_of_turn(nst, cg.USER)
        print('user actual move ends game:', result['text'] if result else None)

for idx in (idx_prev_user, idx_final):
    test_checkpoint(f'checkpoint before hist[{idx}]', checkpoints[idx], idx)

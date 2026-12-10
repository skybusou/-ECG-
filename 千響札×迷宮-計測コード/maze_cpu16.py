# 迷宮CPU v16 (2026-12-09): design_policy_fb3 を ver.3.1 計測エンジン
# (maze_engine5) へ移植したもの。手順・評価・禁じ手は maze_cpu7 の
# design_policy_fb3 と同一で、差分はエンジンが maze_engine5 である
# ことと、探索中の盤面の更新に手番終了時の⑦硬直解消を含めること
# (maze_cpu14 と同じ扱い) だけ。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import legal_actions, apply_action, winner
from maze_cpu4 import evaluate_design, BEAM_PRE, BEAM
from maze_cpu5 import FORBID
from maze_forbid5 import pattern_flags, is_missed_capture_wait, is_mover_deg1
from maze_cpu14 import turn_end


def design_policy_fb3_v31(state, side, rng, forbid=FORBID):
    acts = legal_actions(state, side, exclude_foul=True)  # 反則負け完全回避
    if not acts:
        acts = legal_actions(state, side)
    opp = 1 - side
    scored_all = []
    for a in acts:
        st, cap, _gone = apply_action(state, side, a)
        if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
            return a  # 即勝ち (禁じ手判定より優先)
        flags = pattern_flags(state, side, a, st, cap)
        bad = (bool(flags & forbid)
               or is_missed_capture_wait(state, side, a)
               or is_mover_deg1(state, side, a, st, cap))
        scored_all.append((a, turn_end(st, side), bad))
    kept = [(a, st) for a, st, bad in scored_all if not bad]
    pool = kept if kept else [(a, st) for a, st, _bad in scored_all]
    scored = [(evaluate_design(st, side, use_reach=False), a, st) for a, st in pool]
    scored.sort(key=lambda x: -x[0])
    beam = []
    for _s, a, st in scored[:BEAM_PRE]:
        beam.append((evaluate_design(st, side), a, st))
    beam.sort(key=lambda x: -x[0])
    best = None
    best_val = None
    for _s, a, st in beam[:BEAM]:
        opp_best_val = None
        opp_best_st = None
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            st2 = turn_end(st2, opp)
            v = evaluate_design(st2, opp, use_reach=False)
            if opp_best_val is None or v > opp_best_val:
                opp_best_val = v
                opp_best_st = st2
        val = evaluate_design(opp_best_st, side) if opp_best_st is not None else _s
        val += rng.random() * 0.01
        if best_val is None or val > best_val:
            best_val = val
            best = a
    return best if best is not None else pool[0][0]

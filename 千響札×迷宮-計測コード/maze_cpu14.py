# 迷宮CPU v14 (2026-12-09): design_policy_fb4 を ver.3.1 計測エンジン
# (maze_engine5) へ移植したもの。手順・評価・禁じ手は maze_cpu9 の
# design_policy_fb4f (= fb4 + only_src) と同一で、差分は次の2点だけ:
#  ・エンジンが maze_engine5 (白駒の接敵は隣接+通常ずらしと接近、
#    八方の後ろ側は両方、爆壁の接敵はP基準、硬直解消あり)。
#  ・探索中の盤面の更新に、手番終了時の⑦硬直解消を含める
#    (正本 ver.3.1 第3部の記述どおり)。自分の手・相手の応手の
#    どちらについても、適用後の盤面が反則・通常勝敗で決着して
#    いない場合に限り、硬直解消を適用した盤面で評価と先読みを
#    続ける。分断・封殺は従来の fb4 の探索でも判定していないため、
#    ここでも見ない (実対局の判定は対局ループ側が行う)。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import legal_actions, apply_action, winner, apply_release
from maze_cpu4 import evaluate_design, BEAM_PRE, BEAM
from maze_cpu5 import FORBID
from maze_forbid5 import (pattern_flags, is_missed_capture_wait, is_mover_deg1,
                          is_avoidable_self_loss)


def turn_end(state, mover):
    """手番終了時の⑦硬直解消を適用した盤面を返す (決着した盤面には
    適用しない)。"""
    if state[2] == 0:
        return state
    if winner(state[0], state[3], state[4], mover) is not None:
        return state
    st, _rel = apply_release(state)
    return st


def design_policy_fb4_v31(state, side, rng, forbid=FORBID, only_src=None):
    acts = legal_actions(state, side, exclude_foul=True)  # 反則負け完全回避
    if not acts:
        acts = legal_actions(state, side)
    if only_src is not None:
        focused = [a for a in acts if a[0] == only_src]
        if focused:
            acts = focused
    opp = 1 - side
    applied = []
    for a in acts:
        st, cap, _gone = apply_action(state, side, a)
        if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
            return a  # 即勝ち (禁じ手判定より優先)
        # 禁じ手の判定は手の直接の結果 (st) で行い、評価と先読みは
        # 硬直解消まで済んだ盤面 (turn_end) で行う。
        applied.append((a, st, turn_end(st, side), cap))
    # 自駒を失わない代替手の有無 (A_avoidable の見分け条件)
    has_safe_alt = any(
        not any(p[0] == side for _c, p in cap) for _a, _st, _sr, cap in applied)
    scored_all = []
    for a, st, st_rel, cap in applied:
        flags = pattern_flags(state, side, a, st, cap)
        bad = (bool(flags & forbid)
               or is_missed_capture_wait(state, side, a)
               or is_mover_deg1(state, side, a, st, cap)
               or is_avoidable_self_loss(cap, side, has_safe_alt))
        scored_all.append((a, st_rel, bad))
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

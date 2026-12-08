# 迷宮CPU v9s (2026-12-08): v8 design_policy_fb4 + 膠着対策 (本人の指示)
# 膠着 (両軍が取り合わないまま決着しない盤面) はCPUの問題として扱う。
# 盤面が動かない時 (駒の除去も呼吸点の消滅もない手が続いた時) は、
# 自分の駒の中からランダムに1つを選び、その駒で相手の駒を取る事に
# 集中させる。
# 発動条件: 駒の除去も呼吸点の消滅もないまま 40プライ (自分の手番
# 20回分) が経過した時。以後は、除去か呼吸点の消滅が起きるまで、
# 集中する駒 (フォーカス) の手だけから fb4 と同じ手順で選ぶ。
# フォーカスは対局ごとにランダムに1つ選び、移動に追随する。フォーカス
# の駒が取られたり相手にずらされたりして見失った場合は選び直す。
# design_policy_fb4f は fb4 本体に only_src (出す駒の限定) を足した
# もので、限定が空なら通常の fb4 と同じ。エンジン・評価は無変更。

import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4s import legal_actions, apply_action, winner
from maze_cpu4s import evaluate_design, BEAM_PRE, BEAM
from maze_forbids import (pattern_flags, is_missed_capture_wait, is_mover_deg1,
                          is_avoidable_self_loss)


FORBID = frozenset({
    'B_mover_reach',
    'B_wall_reach',
    'C_wall_deg1',
})


def _beam_choose(state, side, rng, pool):
    opp = 1 - side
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


def design_policy_fb4f(state, side, rng, forbid=FORBID, only_src=None):
    """maze_cpu8.design_policy_fb4 の小型版複製 (A_avoidable フィルタ追加)。"""
    acts = legal_actions(state, side, exclude_foul=True)
    if not acts:
        acts = legal_actions(state, side)
    if only_src is not None:
        focused = [a for a in acts if a[0] == only_src]
        if focused:
            acts = focused
    applied = []
    for a in acts:
        st, cap, _gone = apply_action(state, side, a)
        if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
            return a
        applied.append((a, st, cap))
    has_safe_alt = any(
        not any(p[0] == side for _c, p in cap) for _a, _st, cap in applied)
    scored_all = []
    for a, st, cap in applied:
        flags = pattern_flags(state, side, a, st, cap)
        bad = (bool(flags & forbid)
               or is_missed_capture_wait(state, side, a)
               or is_mover_deg1(state, side, a, st, cap)
               or is_avoidable_self_loss(cap, side, has_safe_alt))
        scored_all.append((a, st, bad))
    kept = [(a, st) for a, st, bad in scored_all if not bad]
    pool = kept if kept else [(a, st) for a, st, _bad in scored_all]
    return _beam_choose(state, side, rng, pool)


QUIET_TURNS_LIMIT = 20  # 自分の手番20回分 = 40プライ


class AntiStall:
    """膠着対策ラッパ。対局ごとに1インスタンスを使う。"""

    def __init__(self, limit=QUIET_TURNS_LIMIT):
        self.limit = limit
        self.last_key = None
        self.quiet = 0
        self.focus = None

    def __call__(self, state, side, rng):
        pieces, _walls, vents, t0, t1, _turn = state
        key = (t0 + t1, vents)
        if self.last_key is not None:
            if key != self.last_key:
                self.quiet = 0
                self.focus = None
            else:
                self.quiet += 1
        self.last_key = key
        if self.quiet >= self.limit:
            p = pieces.get(self.focus) if self.focus is not None else None
            if p is None or p[0] != side:
                own = [c for c, pp in pieces.items() if pp[0] == side]
                if own:
                    self.focus = rng.choice(own)
            if self.focus is not None:
                a = design_policy_fb4f(state, side, rng, only_src=self.focus)
                if a is not None:
                    if a[2] != -2:  # 合成では与え手は動かない
                        self.focus = a[1]
                    return a
        return design_policy_fb4f(state, side, rng)

# 迷宮CPU v5 (2026-12-05): v4 design_policy + 禁じ手フィルタ
# 【基本CPU】2026-12-05 本人の指示により、今後の迷宮CPUの基本は本ファイルの
# design_policy_fb とする。maze_cpu4.py は無変更で残してあり、cpu5 を使わなければ
# 完全に従来どおりへ戻せる (ロールバック可能)。
# 禁じ手 = maze_forbid.pattern_flags のうち、検出計測で「ビーム内でも一貫して
# 最善手より大きく悪い」と確認されたパターンの集合 FORBID。
# フィルタの置き場所: design_policy の最初の静的評価ループで、該当手を候補から外す。
# ただし全候補が禁じ手になる局面ではフィルタを適用しない (手が無くなるのを防ぐ)。
# それ以外の手順 (BEAM_PRE/BEAM、相手最善応手、最終評価) は v4 と同一。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine4 import legal_actions, apply_action, winner
from maze_cpu4 import evaluate_design, BEAM_PRE, BEAM
from maze_forbid import pattern_flags

# 検出で確定した禁じ手 (detect_20261205 / detect2_20261205 の計測に基づく)
FORBID = frozenset({
    'B_mover_reach',   # 動いた駒がリーチ圏へ新たに入る手
    'B_wall_reach',    # 壁で自駒がリーチ圏へ新たに入る手
    'C_wall_deg1',     # 壁で他の自駒の経路が 1以下に落ちる手
})

def design_policy_fb(state, side, rng, forbid=FORBID):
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
        scored_all.append((a, st, bool(flags & forbid)))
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

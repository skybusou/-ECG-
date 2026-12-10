# 迷宮CPU v19 (2026-12-10): design_policy_fb7 — 3プライ読みの試作。
# 本人の指示「では、試して」を受けた実験用。既存CPUは変更しない。
#
# 土台は fb6 (maze_cpu18: AntiStallVentHuntSealV31) で、評価関数
# (evaluate_seal = fb6 のハント項・塞ぎ項を含む評価) と、モード判定
# (ハントモード / 塞ぎモード / 膠着時の focus) と、禁じ手フィルタ・
# 即勝ち判定などの安全機構は fb6 のものをそのまま使う。変えたのは
# 探索の深さだけ: fb6 の2プライ (自分→相手) を3プライ
# (自分→相手→自分) にする。
#
# 候補手の絞り込み (本人の会話で合意した「各段階で評価の高い候補手
# だけに絞って深く読む」方式):
#   第1段階 (自分の手): fb6 と同じ手順で静的評価し、上位 BEAM1=6 手
#     だけを深読みの対象にする (fb6 のビームは15手)。
#   第2段階 (相手の手): 各候補について相手の全応手を fb6 と同じく
#     評価し、相手視点の評価が高い順に上位 OPP_KEEP=3 手だけを残す
#     (相手が最善を尽くす前提の近似。3手の外の応手は読まない)。
#   第3段階 (自分の応手): 各局面で自分の全候補を静的評価
#     (use_reach=False) し、上位 REPLY_KEEP=6 手だけを到達評価
#     (use_reach=True) して、その最大値をそのラインの値とする。
#     ここで勝敗が決まる手は ±96000 として扱う。
#   相手は第2段階の3手の中からラインの値が最小になる応手を選ぶ
#   ものとし、自分はラインの値が最大の第1手を選ぶ。
#
# 規模の目安: 1手あたりの apply_action 回数は、候補手約70手の局面で
# fb6 の約1.6倍程度 (第1段階 約70 + 相手全応手 6×約70 + 第3段階
# 6×3×約70)。全探索の3プライ (約70の3乗) は行わない。
# 判断は全て公開情報 (盤面) のみ。探索中の盤面更新には手番終了時の
# ⑦硬直解消 (turn_end) を含める (従来の流儀どおり)。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import legal_actions, apply_action, winner, LINE_BITS
from maze_cpu4 import BEAM_PRE
from maze_cpu5 import FORBID
from maze_forbid5 import (pattern_flags, is_missed_capture_wait, is_mover_deg1,
                          is_avoidable_self_loss)
from maze_cpu14 import turn_end
from maze_cpu17 import LINE_WALL_PENALTY
from maze_cpu18 import (evaluate_seal, _seal_wall_bonus,
                        AntiStallVentHuntSealV31)

BEAM1 = 6        # 第1段階: 深読みする自分の候補手の数
OPP_KEEP = 3     # 第2段階: 残す相手の応手の数
REPLY_KEEP = 6   # 第3段階: 到達評価する自分の応手の数
WIN_VAL = 96000.0


def _reply_value(st2, side, hunt, seal):
    """第3段階: st2 (相手の手番終了後の局面) から自分の最善の応手の
    値を返す。応手が無い場合は静的評価を返す。"""
    acts = legal_actions(st2, side, exclude_foul=True)
    if not acts:
        acts = legal_actions(st2, side)
    if not acts:
        return evaluate_seal(st2, side, hunt=hunt, seal=seal)
    pre = []
    for a3 in acts:
        st3, _cap3, _g3 = apply_action(st2, side, a3)
        st3 = turn_end(st3, side)
        w = winner(st3[0], st3[3], st3[4], side) if st3[2] != 0 else None
        if w == side:
            return WIN_VAL
        if w is not None:
            pre.append((-WIN_VAL, st3))
        else:
            pre.append((evaluate_seal(st3, side, use_reach=False,
                                      hunt=hunt, seal=seal), st3))
    pre.sort(key=lambda x: -x[0])
    best = None
    for v0, st3 in pre[:REPLY_KEEP]:
        if v0 <= -WIN_VAL or v0 >= WIN_VAL:
            v = v0
        else:
            v = evaluate_seal(st3, side, hunt=hunt, seal=seal)
        if best is None or v > best:
            best = v
    return best


def design_policy_fb7_v31(state, side, rng, forbid=FORBID, only_src=None,
                          hunt=False, seal=False):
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
            return a  # 即勝ち (禁じ手判定より優先、fb6 と同一)
        lw = (bin((st[1] & ~state[1]) & LINE_BITS).count('1')
              if hunt and not seal else 0)
        swb = _seal_wall_bonus(state, st) if seal else 0.0
        applied.append((a, st, turn_end(st, side), cap, lw, swb))
    has_safe_alt = any(
        not any(p[0] == side for _c, p in cap)
        for _a, _st, _sr, cap, _lw, _swb in applied)
    scored_all = []
    for a, st, st_rel, cap, lw, swb in applied:
        flags = pattern_flags(state, side, a, st, cap)
        bad = (bool(flags & forbid)
               or is_missed_capture_wait(state, side, a)
               or is_mover_deg1(state, side, a, st, cap)
               or is_avoidable_self_loss(cap, side, has_safe_alt))
        scored_all.append((a, st_rel, bad, lw, swb))
    kept = [(a, st, lw, swb) for a, st, bad, lw, swb in scored_all if not bad]
    pool = kept if kept else [(a, st, lw, swb)
                              for a, st, _bad, lw, swb in scored_all]
    scored = [(evaluate_seal(st, side, use_reach=False, hunt=hunt, seal=seal)
               - LINE_WALL_PENALTY * lw + swb, a, st, lw, swb)
              for a, st, lw, swb in pool]
    scored.sort(key=lambda x: -x[0])
    beam = []
    for _s, a, st, lw, swb in scored[:BEAM_PRE]:
        beam.append((evaluate_seal(st, side, hunt=hunt, seal=seal)
                     - LINE_WALL_PENALTY * lw + swb, a, st, lw, swb))
    beam.sort(key=lambda x: -x[0])
    best = None
    best_val = None
    for _s, a, st, lw, swb in beam[:BEAM1]:
        # 第2段階: 相手の全応手を評価し、上位 OPP_KEEP 手を残す
        opp_resps = []
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            st2 = turn_end(st2, opp)
            v_opp = evaluate_seal(st2, opp, use_reach=False,
                                  hunt=hunt, seal=seal)
            opp_resps.append((v_opp, st2))
        if not opp_resps:
            val = _s
        else:
            opp_resps.sort(key=lambda x: -x[0])
            # 相手は自分のライン値を最小にする応手を選ぶものとする
            val = None
            for _v_opp, st2 in opp_resps[:OPP_KEEP]:
                lv = _reply_value(st2, side, hunt, seal)
                if val is None or lv < val:
                    val = lv
        val -= LINE_WALL_PENALTY * lw
        val += swb
        val += rng.random() * 0.01
        if best_val is None or val > best_val:
            best_val = val
            best = a
    return best if best is not None else pool[0][0]


class AntiStallVentHuntSealDeepV31(AntiStallVentHuntSealV31):
    """fb6 のモード判定 (ハント / 塞ぎ / 膠着 focus) をそのまま使い、
    手の選択だけ design_policy_fb7_v31 (3プライ) に替えた試作CPU。
    対局ごとに1インスタンスを使う。"""

    def __call__(self, state, side, rng):
        self._update_hunt(state)
        self._update_seal(state)
        from maze_cpu17 import alive_vents, QUIET_TURNS_LIMIT
        hunt = self.hunt and alive_vents(state) >= 4
        seal = self.seal
        pieces, _walls, vents, t0, t1, _turn = state
        key = (t0 + t1, vents)
        if self.last_key is not None:
            if key != self.last_key:
                self.quiet = 0
                self.focus_base = None
            else:
                self.quiet += 1
        self.last_key = key
        if self.quiet >= self.limit:
            focus_cell = None
            if self.focus_base is not None:
                for c, pp in pieces.items():
                    if pp[0] == side and pp[1] == self.focus_base:
                        focus_cell = c
                        break
            if focus_cell is None:
                own = [c for c, pp in pieces.items() if pp[0] == side]
                if own:
                    focus_cell = rng.choice(own)
                    self.focus_base = pieces[focus_cell][1]
            if focus_cell is not None:
                a = design_policy_fb7_v31(state, side, rng,
                                          only_src=focus_cell,
                                          hunt=hunt, seal=seal)
                if a is not None:
                    return a
        return design_policy_fb7_v31(state, side, rng, hunt=hunt, seal=seal)

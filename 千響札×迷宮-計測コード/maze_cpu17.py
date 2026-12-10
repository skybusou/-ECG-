# 迷宮CPU v17 (2026-12-09): design_policy_fb4 の ver.3.1 版 (maze_cpu14) +
# 膠着対策 (maze_cpu15) に、本人の裁定 (2026-12-09) に基づく戦術改良を
# 加えたもの。
#
# 本人の裁定: 硬直解消の発動の多さ (未決着の増加) はルールの問題では
# なく AI の問題で、理由は CPU が硬直解消を戦術に取り込んでいない事。
# 改良の方向は本人の指示どおり: 硬直解消が発動した後は、呼吸点を止める
# 戦略を積極的に使う。根拠は「硬直解消を導入しなければ、絶対に決着
# しない」「呼吸点の合計が3つ以下になれば、硬直解消は発生しない」。
# つまり、発動で線通路の壁が開いた機会に、呼吸点の消滅につながる手を
# 優先し、呼吸点の合計を3つ以下に持ち込んで硬直の構造そのものを
# 終わらせる方向へ評価を傾ける。ルール (ver.3.1 本文) は変更しない。
# 判断は全て公開情報 (盤面) のみから行う。
#
# 戦術モード (ハントモード) の入り方: 自分の手番の開始時点で、
#  ・前回の自分の手番以降に線通路の壁が消えている (硬直解消が発動
#    した痕跡。爆壁の壁破壊で1枚消える場合も、環が開いた機会として
#    同じ扱いにする)、または
#  ・現局面が硬直解消の発動しうる構造にある (apply_release が発動
#    する局面)
# のいずれかならモードに入り、対局中は保持する。ただし呼吸点の合計
# が3つ以下になったら (硬直解消が発生し得ない) 通常の評価に戻る。
#
# ハントモード中の評価の変更 (evaluate_hunt):
#  (1) 生存呼吸点の合計1個あたり -40 点。呼吸点を減らす手を、取得
#      点 (1000点/枚) の勘定の上に上乗せで優遇し、合計3以下への
#      持ち込みを狙う。呼吸点の消滅は evaluate_design の取得・圧力
#      の項でも数えられるため、自分の駒が多く巻き込まれる消滅は
#      従来どおり割に合わない。
#  (2) 急所圏 (1本の橋を壁にすると呼吸点が1個以下の側へ切り離さ
#      れる領域、danger_mask) にある生存呼吸点1個あたり、その領域
#      内の駒が相手優位なら +40 点、自分優位なら -40 点。あと1枚で
#      止められる呼吸点を、損得込みで狙う/守る。
#  (3) 自分の手で線通路の扉に新しく壁を置く事に -30 点/枚。発動で
#      開いた環を閉じ直して硬直の構造を再生産する動きを抑える
#      (取得が絡む正味の手は 1000 点級の項が勝つので妨げない)。
# 探索の手順・禁じ手・即勝ち判定は maze_cpu14 と同一で、評価関数と
# (3) の候補ごとの減点だけが差分。探索中の盤面更新には従来どおり
# 手番終了時の⑦硬直解消を含める (maze_cpu14 の turn_end)。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import (legal_actions, apply_action, winner, LINE_BITS,
                          VENT_CELLS)
from maze_engine5 import apply_release
from maze_cpu4 import evaluate_design, danger_mask, BEAM_PRE, BEAM
from maze_cpu5 import FORBID
from maze_forbid5 import (pattern_flags, is_missed_capture_wait, is_mover_deg1,
                          is_avoidable_self_loss)
from maze_cpu14 import turn_end

HUNT_VENT_COUNT = 40.0
HUNT_DANGER_VENT = 40.0
LINE_WALL_PENALTY = 30.0
QUIET_TURNS_LIMIT = 20  # maze_cpu15 と同一 (自分の手番20回分)


def alive_vents(state):
    return bin(state[2]).count('1')


def hunt_terms(state, side):
    """ハントモード時の追加評価項 (state を side から見た値)。"""
    pieces, walls, vents_mask, _t0, _t1, _turn = state
    n = bin(vents_mask).count('1')
    if n < 4:
        return 0.0
    score = -HUNT_VENT_COUNT * n
    danger = danger_mask(walls, vents_mask)
    if danger:
        net = 0
        for cell, p in pieces.items():
            if (danger >> cell) & 1:
                net += 1 if p[0] != side else -1
        ndv = 0
        for v in VENT_CELLS:
            if (vents_mask >> v) & 1 and (danger >> v) & 1:
                ndv += 1
        if ndv and net != 0:
            score += HUNT_DANGER_VENT * ndv * (1 if net > 0 else -1)
    return score


def evaluate_hunt(state, side, use_reach=True, hunt=False):
    v = evaluate_design(state, side, use_reach=use_reach)
    if hunt and -90000.0 < v < 90000.0:
        v += hunt_terms(state, side)
    return v


def design_policy_fb5_v31(state, side, rng, forbid=FORBID, only_src=None,
                          hunt=False):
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
        lw = (bin((st[1] & ~state[1]) & LINE_BITS).count('1')
              if hunt else 0)
        applied.append((a, st, turn_end(st, side), cap, lw))
    has_safe_alt = any(
        not any(p[0] == side for _c, p in cap)
        for _a, _st, _sr, cap, _lw in applied)
    scored_all = []
    for a, st, st_rel, cap, lw in applied:
        flags = pattern_flags(state, side, a, st, cap)
        bad = (bool(flags & forbid)
               or is_missed_capture_wait(state, side, a)
               or is_mover_deg1(state, side, a, st, cap)
               or is_avoidable_self_loss(cap, side, has_safe_alt))
        scored_all.append((a, st_rel, bad, lw))
    kept = [(a, st, lw) for a, st, bad, lw in scored_all if not bad]
    pool = kept if kept else [(a, st, lw) for a, st, _bad, lw in scored_all]
    scored = [(evaluate_hunt(st, side, use_reach=False, hunt=hunt)
               - LINE_WALL_PENALTY * lw, a, st, lw) for a, st, lw in pool]
    scored.sort(key=lambda x: -x[0])
    beam = []
    for _s, a, st, lw in scored[:BEAM_PRE]:
        beam.append((evaluate_hunt(st, side, hunt=hunt)
                     - LINE_WALL_PENALTY * lw, a, st, lw))
    beam.sort(key=lambda x: -x[0])
    best = None
    best_val = None
    for _s, a, st, lw in beam[:BEAM]:
        opp_best_val = None
        opp_best_st = None
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            st2 = turn_end(st2, opp)
            v = evaluate_hunt(st2, opp, use_reach=False, hunt=hunt)
            if opp_best_val is None or v > opp_best_val:
                opp_best_val = v
                opp_best_st = st2
        val = (evaluate_hunt(opp_best_st, side, hunt=hunt)
               if opp_best_st is not None else _s)
        val -= LINE_WALL_PENALTY * lw
        val += rng.random() * 0.01
        if best_val is None or val > best_val:
            best_val = val
            best = a
    return best if best is not None else pool[0][0]


class AntiStallVentHuntV31:
    """膠着対策 (maze_cpu15 と同じ発動条件・集中方針) + 硬直解消後の
    呼吸点ハント (本人の裁定)。対局ごとに1インスタンスを使う。"""

    def __init__(self, limit=QUIET_TURNS_LIMIT):
        self.limit = limit
        self.last_key = None
        self.quiet = 0
        self.focus_base = None
        self.hunt = False
        self.prev_line = None

    def _update_hunt(self, state):
        walls = state[1]
        line_now = walls & LINE_BITS
        if self.prev_line is not None and (self.prev_line & ~line_now):
            self.hunt = True  # 線通路の壁が消えた = 硬直解消が発動した
        self.prev_line = line_now
        if not self.hunt:
            _st, would = apply_release(state)
            if would:
                self.hunt = True  # 硬直の構造が現に成立している

    def __call__(self, state, side, rng):
        self._update_hunt(state)
        hunt = self.hunt and alive_vents(state) >= 4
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
                a = design_policy_fb5_v31(state, side, rng,
                                          only_src=focus_cell, hunt=hunt)
                if a is not None:
                    return a
        return design_policy_fb5_v31(state, side, rng, hunt=hunt)

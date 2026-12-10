# 迷宮CPU v18 (2026-12-09): design_policy_fb5 (maze_cpu17: fb4 の
# ver.3.1 版 + 膠着対策 + 硬直解消後の呼吸点ハント) に、本人の指示
# (2026-12-09) に基づく「塞ぎ」方針を加えたもの。
#
# 本人の指示: 「互いの駒が動かずにターンが返ってきたから、攻める
# ように指示を出すべき。2ターン番目 (1往復) のどの駒も動かない
# なら、壁を塞ぎに向かってくれ」
#
# 方針の入り方 (塞ぎモード): 自分の手番の開始時点で、前回の自分の
# 手番開始時点と全駒の位置 (マス・陣営・base) を比べ、1往復の間に
# どちらの陣営のどの駒も位置が変わっていなければ、塞ぎモードに
# 入る (対局中は保持する。ハントモードと同じ扱い)。壁の設置だけ・
# その場待機・その場の合成は「動いた」うちに入らない。取得・ずらし・
# 移動はいずれも位置を変えるため、その往復は対象にならない。
# 判断は全て公開情報 (盤面) のみ。ルール本文は変更しない。
#
# 塞ぎモード中の評価の変更:
#  (1) 線通路への壁設置の減点 (-30/枚、ハント側の項) は適用しない。
#      この方針とは逆向きのため、塞ぎの評価に置き換える。
#  (2) 手の直接の結果への加点: 新しく置いた壁のうち、置いた後の
#      盤面で両端のマスが別の連結成分に分かれる壁 (実際に部屋を
#      分けた壁) 1枚あたり +60 点。
#  (3) 局面評価への追加項 (seal_terms):
#      ・相手の駒だけがいる部屋: 相手駒1つあたり +25 点 (孤立)。
#      ・自分の駒だけがいる部屋: 自駒1つあたり +15 点 (安全な部屋、
#        分断の駒数勝ち・封殺の片側空間の土台)。
#      ・塞ぎポスト (橋になっている扉の両端のマス = そこに立てば
#        その扉へ壁を置ける位置) への接近: 自駒から最も近いポスト
#        までの距離1歩あたり -4 点、ポスト上にいる自駒1つあたり
#        +20 点。
# 探索の手順・禁じ手・即勝ち判定・ハントの項は maze_cpu17 と同一。
# 土台のエンジンは現行 maze_engine5 (ver.3.4 の裁定: 白駒の間の
# マスへの単独移動を生成する) を使う。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import (legal_actions, apply_action, winner, LINE_BITS,
                          VENT_CELLS, ALL_EDGES, NB, components, _bridges)
from maze_engine5 import apply_release
from maze_cpu4 import evaluate_design, danger_mask, BEAM_PRE, BEAM
from maze_cpu5 import FORBID
from maze_forbid5 import (pattern_flags, is_missed_capture_wait, is_mover_deg1,
                          is_avoidable_self_loss)
from maze_cpu14 import turn_end
from maze_cpu17 import (evaluate_hunt, hunt_terms, alive_vents,
                        LINE_WALL_PENALTY, QUIET_TURNS_LIMIT)

SEAL_WALL_SPLIT = 60.0
SEAL_ISO_OPP = 25.0
SEAL_SAFE_ROOM = 15.0
SEAL_ON_POST = 20.0
SEAL_DIST = 4.0

_BIT_TO_EDGE = {bit: (a, b) for a, b, bit in ALL_EDGES}


def _min_dist_to_posts(walls, pieces, side, posts):
    """自駒のいずれかから最も近いポストまでの距離 (開いた扉の BFS)。
    到達不能なら大きな値を返す。"""
    dist = {}
    dq = []
    for cell, p in pieces.items():
        if p[0] == side:
            dist[cell] = 0
            dq.append(cell)
    if not dq:
        return None
    head = 0
    while head < len(dq):
        cur = dq[head]
        head += 1
        if cur in posts:
            return dist[cur]
        for nb, bit in NB[cur]:
            if nb not in dist and not (walls & bit):
                dist[nb] = dist[cur] + 1
                dq.append(nb)
    return 20


def seal_terms(state, side):
    """塞ぎモード時の追加評価項 (state を side から見た値)。"""
    pieces, walls, vents_mask, _t0, _t1, _turn = state
    comp, _sizes, _vc = components(walls, vents_mask)
    score = 0.0
    by_comp = {}
    for cell, p in pieces.items():
        cc = by_comp.get(comp[cell])
        if cc is None:
            by_comp[comp[cell]] = cc = [0, 0]
        cc[p[0]] += 1
    for n0, n1 in by_comp.values():
        own = (n0, n1)[side]
        opp = (n0, n1)[1 - side]
        if opp > 0 and own == 0:
            score += SEAL_ISO_OPP * opp
        elif own > 0 and opp == 0:
            score += SEAL_SAFE_ROOM * own
    bridges = _bridges(walls)
    if bridges:
        posts = set()
        for a, b, _bit in bridges:
            posts.add(a)
            posts.add(b)
        on_post = sum(1 for cell, p in pieces.items()
                      if p[0] == side and cell in posts)
        score += SEAL_ON_POST * on_post
        d = _min_dist_to_posts(walls, pieces, side, posts)
        if d is not None:
            score -= SEAL_DIST * d
    return score


def evaluate_seal(state, side, use_reach=True, hunt=False, seal=False):
    v = evaluate_hunt(state, side, use_reach=use_reach, hunt=hunt)
    if seal and -90000.0 < v < 90000.0:
        v += seal_terms(state, side)
    return v


def _seal_wall_bonus(state, st):
    """手の結果 st について、新しく置かれた壁のうち実際に部屋を
    分けた壁の数への加点。"""
    new_bits = st[1] & ~state[1]
    if not new_bits:
        return 0.0
    comp, _sizes, _vc = components(st[1], st[2])
    n = 0
    m = new_bits
    while m:
        low = m & -m
        m ^= low
        ab = _BIT_TO_EDGE.get(low)
        if ab is not None and comp[ab[0]] != comp[ab[1]]:
            n += 1
    return SEAL_WALL_SPLIT * n


def design_policy_fb6_v31(state, side, rng, forbid=FORBID, only_src=None,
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
            return a  # 即勝ち (禁じ手判定より優先)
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
    for _s, a, st, lw, swb in beam[:BEAM]:
        opp_best_val = None
        opp_best_st = None
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            st2 = turn_end(st2, opp)
            v = evaluate_seal(st2, opp, use_reach=False, hunt=hunt, seal=seal)
            if opp_best_val is None or v > opp_best_val:
                opp_best_val = v
                opp_best_st = st2
        val = (evaluate_seal(opp_best_st, side, hunt=hunt, seal=seal)
               if opp_best_st is not None else _s)
        val -= LINE_WALL_PENALTY * lw
        val += swb
        val += rng.random() * 0.01
        if best_val is None or val > best_val:
            best_val = val
            best = a
    return best if best is not None else pool[0][0]


class AntiStallVentHuntSealV31:
    """膠着対策 + 硬直解消後の呼吸点ハント (maze_cpu17 と同一) +
    動かない往復での塞ぎ方針 (本人の指示 2026-12-09)。
    対局ごとに1インスタンスを使う。"""

    def __init__(self, limit=QUIET_TURNS_LIMIT):
        self.limit = limit
        self.last_key = None
        self.quiet = 0
        self.focus_base = None
        self.hunt = False
        self.prev_line = None
        self.seal = False
        self.prev_pos = None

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

    def _update_seal(self, state):
        pos = frozenset((c, p[0], p[1]) for c, p in state[0].items())
        if self.prev_pos is not None and pos == self.prev_pos:
            self.seal = True  # 1往復、両陣営のどの駒も動かなかった
        self.prev_pos = pos

    def __call__(self, state, side, rng):
        self._update_hunt(state)
        self._update_seal(state)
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
                a = design_policy_fb6_v31(state, side, rng,
                                          only_src=focus_cell,
                                          hunt=hunt, seal=seal)
                if a is not None:
                    return a
        return design_policy_fb6_v31(state, side, rng, hunt=hunt, seal=seal)

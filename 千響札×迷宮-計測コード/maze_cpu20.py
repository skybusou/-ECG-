# 迷宮CPU v20 (2026-12-10): design_policy_fb8 — 本人の設計指示
# (2026-12-10) に基づく「守りだけでなく攻めにも強いCPU」の試作。
# 既存CPUは変更しない。
#
# 本人の指示:
#  ・形式は 5v5 (先に相手の駒を3つ落とした側の勝ち) で使う。
#  ・硬直解消の後は、擬似的に (CPUの内部の読み・候補生成の中で)、
#    壁は「呼吸点を止める動き」のみを許す。
#  ・探索は 3プライ式 (fb7 = maze_cpu19 の方式)。
#  ・硬直解消は、少なくとも4つの呼吸点が残る時にだけ起こる、という
#    前提を組み込む (呼吸点の合計を3つ以下に持ち込めば硬直解消は
#    起こらない。合計4つ以上の間は、合計を減らす手の価値を高く見る)。
#  ・積極的に、互いの領地の呼吸点を止める (本人の誤字訂正による)。
#    止めにいく対象は相手の領地の呼吸点だけではなく、相手の領地と
#    自分の領地の両方 = 「互いの領地」の呼吸点である。領域が相手
#    優位か自分優位かで、呼吸点を止める手の扱いは変えない。自分の
#    領地の呼吸点を止める手を避ける・減点する扱いは入れない。
#  ・狙いは、守りだけでなく攻めにも強いCPU。
#
# 実装の具体化 (配点はこのファイルで決めた値):
#  土台は fb7 (3プライ + 候補手の絞り込み BEAM1=6 / OPP_KEEP=3 /
#  REPLY_KEEP=6) で、評価と安全機構 (禁じ手フィルタ・自滅回避・
#  即勝ち判定) は fb6 (evaluate_seal、ハント項・塞ぎ項を含む) を
#  そのまま使う。「硬直解消後」の判定は fb5 以来のハントモードの
#  入り方 (線通路の壁が消えた痕跡、または現局面が硬直解消の発動
#  しうる構造) で、ハントモードは生存呼吸点が4つ以上の間だけ
#  有効 (3つ以下では通常評価に戻る。従来どおり)。
#
#  ハントモード中の追加要素:
#  (A) 壁の制限 (擬似ルール): 候補生成の各段階 (自分の第1手・
#      相手の応手・自分の第3手の応手) で、壁を置く手を「その手で
#      新たに止まる呼吸点が1つ以上ある手」だけに制限する。呼吸点
#      が止まるかどうかは、その手を適用した局面で新たに生存で
#      なくなる呼吸点 (呼吸点マスクの減少) で判定する。制限の
#      結果として候補が全て消える場合は、制限を外した候補を使う
#      (合法手が無くなる事態を避けるための保全)。
#  (B) 呼吸点を止める手への加点 (手の直接の結果への加点):
#      ・止めた呼吸点1個あたり +120 点 (VENT_STOP_BONUS)。
#      ・その呼吸点が「互いの領地」にあった場合は、さらに1個
#        あたり +60 点 (TERRITORY_BONUS)。領地とは、その呼吸点の
#        領域 (連結した空間) に一方の陣営の駒だけがいる空間の
#        ことで、相手の領地でも自分の領地でも同じ扱いにする
#        (優位の向きで配点を変えない)。
#  (C) 領地の呼吸点への圧力 (局面評価の追加項 territory_terms):
#      生存呼吸点のうち、互いの領地 (一方の陣営の駒だけがいる
#      領域) にある呼吸点1個あたり -55 点 (TERR_ALIVE_PENALTY)。
#      fb5 のハント項 (-40 点/個、全呼吸点) と合わせ、領地の
#      呼吸点が残っている局面をより低く評価し、そこを止める手を
#      探索全体で優遇する。向きに依らない項なので、自分の領地の
#      呼吸点を止める手も同じく優遇される。
#  判断は全て公開情報 (盤面) のみ。探索中の盤面更新には手番終了
#  時の⑦硬直解消 (turn_end) を含める (従来の流儀どおり)。
import sys, random
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import (legal_actions, apply_action, winner, LINE_BITS,
                          VENT_CELLS, components)
from maze_cpu4 import BEAM_PRE
from maze_cpu5 import FORBID
from maze_forbid5 import (pattern_flags, is_missed_capture_wait, is_mover_deg1,
                          is_avoidable_self_loss)
from maze_cpu14 import turn_end
from maze_cpu17 import LINE_WALL_PENALTY, alive_vents
from maze_cpu18 import (evaluate_seal, _seal_wall_bonus,
                        AntiStallVentHuntSealV31)
from maze_cpu19 import BEAM1, OPP_KEEP, REPLY_KEEP, WIN_VAL

VENT_STOP_BONUS = 120.0
TERRITORY_BONUS = 60.0
TERR_ALIVE_PENALTY = 55.0


def _killed_vents(state, st):
    """state -> st で新たに生存でなくなった呼吸点のマスク。"""
    return state[2] & ~st[2]


def _territory_map(state):
    """各呼吸点について、その領域が「互いの領地」かどうかを返す
    dict。領地 = 領域内に一方の陣営の駒だけがいる (駒が1つ以上
    あり、両陣営が混ざっていない) 空間。相手の領地と自分の領地を
    区別しない。"""
    pieces, walls, vents_mask = state[0], state[1], state[2]
    comp, _sizes, _vc = components(walls, vents_mask)
    by_comp = {}
    for cell, p in pieces.items():
        s = by_comp.setdefault(comp[cell], set())
        s.add(p[0])
    out = {}
    for v in VENT_CELLS:
        if (vents_mask >> v) & 1:
            sides = by_comp.get(comp[v], set())
            out[v] = (len(sides) == 1)
    return out


def territory_terms(state, side):
    """領地の呼吸点への圧力項 (向きに依らない)。"""
    if alive_vents(state) < 4:
        return 0.0
    tm = _territory_map(state)
    n = sum(1 for v, is_t in tm.items() if is_t)
    return -TERR_ALIVE_PENALTY * n


def evaluate_fb8(state, side, use_reach=True, hunt=False, seal=False):
    v = evaluate_seal(state, side, use_reach=use_reach, hunt=hunt, seal=seal)
    if hunt and -90000.0 < v < 90000.0:
        v += territory_terms(state, side)
    return v


def _vent_bonus(state, st, terr_map):
    """手の直接の結果 st への、呼吸点を止める加点 (B)。"""
    killed = _killed_vents(state, st)
    if not killed:
        return 0.0
    bonus = 0.0
    m = killed
    while m:
        low = m & -m
        m ^= low
        v = low.bit_length() - 1
        bonus += VENT_STOP_BONUS
        if terr_map.get(v):
            bonus += TERRITORY_BONUS
    return bonus


def _wall_restricted(entries, key_wall, key_killed):
    """(A) 壁の制限: 壁を置くが呼吸点を止めない手を落とす。
    全て消える場合は元の候補を返す。entries はタプルのリストで、
    key_wall(e) = 壁を置く手か、key_killed(e) = 止めた呼吸点の数。"""
    kept = [e for e in entries if not key_wall(e) or key_killed(e) >= 1]
    return kept if kept else entries


def _reply_value(st2, side, hunt, seal):
    """第3段階 (fb7 と同じ構造。評価は fb8、壁の制限 (A) を適用)。"""
    acts = legal_actions(st2, side, exclude_foul=True)
    if not acts:
        acts = legal_actions(st2, side)
    if not acts:
        return evaluate_fb8(st2, side, hunt=hunt, seal=seal)
    terr_map = _territory_map(st2) if hunt else {}
    pre = []
    for a3 in acts:
        st3, _cap3, _g3 = apply_action(st2, side, a3)
        killed = bin(_killed_vents(st2, st3)).count('1') if hunt else 0
        places_wall = bool(st3[1] & ~st2[1])
        vb = _vent_bonus(st2, st3, terr_map) if hunt else 0.0
        st3 = turn_end(st3, side)
        w = winner(st3[0], st3[3], st3[4], side) if st3[2] != 0 else None
        if w == side:
            return WIN_VAL
        if w is not None:
            pre.append((-WIN_VAL, st3, places_wall, killed, vb))
        else:
            pre.append((evaluate_fb8(st3, side, use_reach=False,
                                     hunt=hunt, seal=seal) + vb,
                        st3, places_wall, killed, vb))
    if hunt:
        pre = _wall_restricted(pre, lambda e: e[2], lambda e: e[3])
    pre.sort(key=lambda x: -x[0])
    best = None
    for v0, st3, _pw, _k, vb in pre[:REPLY_KEEP]:
        if v0 <= -WIN_VAL or v0 >= WIN_VAL:
            v = v0
        else:
            v = evaluate_fb8(st3, side, hunt=hunt, seal=seal) + vb
        if best is None or v > best:
            best = v
    return best


def design_policy_fb8_v31(state, side, rng, forbid=FORBID, only_src=None,
                          hunt=False, seal=False):
    acts = legal_actions(state, side, exclude_foul=True)  # 反則負け完全回避
    if not acts:
        acts = legal_actions(state, side)
    if only_src is not None:
        focused = [a for a in acts if a[0] == only_src]
        if focused:
            acts = focused
    opp = 1 - side
    terr_map = _territory_map(state) if hunt else {}
    applied = []
    for a in acts:
        st, cap, _gone = apply_action(state, side, a)
        if st[2] != 0 and winner(st[0], st[3], st[4], side) == side:
            return a  # 即勝ち (禁じ手判定より優先、fb6 と同一)
        lw = (bin((st[1] & ~state[1]) & LINE_BITS).count('1')
              if hunt and not seal else 0)
        swb = _seal_wall_bonus(state, st) if seal else 0.0
        killed = bin(_killed_vents(state, st)).count('1') if hunt else 0
        places_wall = bool(st[1] & ~state[1])
        vb = _vent_bonus(state, st, terr_map) if hunt else 0.0
        applied.append((a, st, turn_end(st, side), cap, lw, swb,
                        places_wall, killed, vb))
    has_safe_alt = any(
        not any(p[0] == side for _c, p in cap)
        for _a, _st, _sr, cap, _lw, _swb, _pw, _k, _vb in applied)
    scored_all = []
    for a, st, st_rel, cap, lw, swb, pw, killed, vb in applied:
        flags = pattern_flags(state, side, a, st, cap)
        bad = (bool(flags & forbid)
               or is_missed_capture_wait(state, side, a)
               or is_mover_deg1(state, side, a, st, cap)
               or is_avoidable_self_loss(cap, side, has_safe_alt))
        scored_all.append((a, st_rel, bad, lw, swb, pw, killed, vb))
    kept = [(a, st, lw, swb, pw, killed, vb)
            for a, st, bad, lw, swb, pw, killed, vb in scored_all if not bad]
    pool = kept if kept else [(a, st, lw, swb, pw, killed, vb)
                              for a, st, _bad, lw, swb, pw, killed, vb
                              in scored_all]
    if hunt:
        # (A) 壁の制限は、禁じ手フィルタを通った候補に対して掛ける
        pool = _wall_restricted(pool, lambda e: e[4], lambda e: e[5])
    scored = [(evaluate_fb8(st, side, use_reach=False, hunt=hunt, seal=seal)
               - LINE_WALL_PENALTY * lw + swb + vb, a, st, lw, swb)
              for a, st, lw, swb, _pw, _k, vb in pool]
    scored.sort(key=lambda x: -x[0])
    beam = []
    for _s, a, st, lw, swb in scored[:BEAM_PRE]:
        beam.append((evaluate_fb8(st, side, hunt=hunt, seal=seal)
                     - LINE_WALL_PENALTY * lw + swb, a, st, lw, swb))
    beam.sort(key=lambda x: -x[0])
    best = None
    best_val = None
    for _s, a, st, lw, swb in beam[:BEAM1]:
        # 第2段階: 相手の全応手を評価し、上位 OPP_KEEP 手を残す。
        # ハント中は相手の候補にも壁の制限 (A) を擬似的に適用する。
        opp_terr = _territory_map(st) if hunt else {}
        opp_resps = []
        for oa in legal_actions(st, opp):
            st2, _c2, _g2 = apply_action(st, opp, oa)
            killed2 = bin(_killed_vents(st, st2)).count('1') if hunt else 0
            places_wall2 = bool(st2[1] & ~st[1])
            vb2 = _vent_bonus(st, st2, opp_terr) if hunt else 0.0
            st2 = turn_end(st2, opp)
            v_opp = evaluate_fb8(st2, opp, use_reach=False,
                                 hunt=hunt, seal=seal) + vb2
            opp_resps.append((v_opp, st2, places_wall2, killed2))
        if not opp_resps:
            val = _s
        else:
            if hunt:
                opp_resps = _wall_restricted(opp_resps, lambda e: e[2],
                                             lambda e: e[3])
            opp_resps.sort(key=lambda x: -x[0])
            val = None
            for _v_opp, st2, _pw2, _k2 in opp_resps[:OPP_KEEP]:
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


class VentHuntTerritoryDeepV31(AntiStallVentHuntSealV31):
    """fb6 のモード判定 (ハント / 塞ぎ / 膠着 focus) をそのまま使い、
    手の選択を design_policy_fb8_v31 (3プライ + 壁の制限 + 互いの
    領地の呼吸点への圧力) に替えたCPU。対局ごとに1インスタンスを
    使う。hunt_ever は計測用 (ハントモードに入った対局の記録)。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hunt_ever = False

    def __call__(self, state, side, rng):
        self._update_hunt(state)
        self._update_seal(state)
        if self.hunt:
            self.hunt_ever = True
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
                a = design_policy_fb8_v31(state, side, rng,
                                          only_src=focus_cell,
                                          hunt=hunt, seal=seal)
                if a is not None:
                    return a
        return design_policy_fb8_v31(state, side, rng, hunt=hunt, seal=seal)

# 禁じ手パターンの分類 (2026-12-05)
# 本人の教授との整合:
#  ・経路の数え方は「駒を計算に入れず、壁と盤の端だけ」(教授メモ 2026-11-30)
#    → open_degree は壁だけを見る。
#  ・第1則: 移動できる経路が 2つか 1つしかない駒は早めに逃げる
#    → 自ら経路 2以下に落ちる手 (C)、1本の壁で切れる領域へ新たに入る手 (B) は
#      その逆をいく手として候補にする。元々そうだった駒の逃げ手は対象にしない
#      (「新たに」落ちる場合だけを数える)。
#  ・A: 自駒だけが取られる手 (相手の駒は取れず、勝ちでもない) は駒損そのもの。
# 即勝ち手はどのパターンにも該当させない。
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine5 import NB, winner, legal_actions, apply_action, components
from maze_cpu4 import danger_mask

def open_degree(walls, cell):
    """駒を計算に入れない、そのマスの開放辺の数 (壁と盤の端だけが塞ぐ)。"""
    n = 0
    for _nb, bit in NB[cell]:
        if not (walls & bit):
            n += 1
    return n

def is_missed_capture_wait(state, side, action):
    """W_wait_missed_cap (第3回で検出): 完全な待機手 (移動なし・ずらしなし・
    先壁なし・壁設置なし) でありながら、その局面に「相手の駒を即座に取れる
    合法手 (反則負け回避の集合内)」が存在する場合に True。
    取れる手があるのに何もしない手は、減駒局面の測定で一貫して駒1枚分程度
    悪い (2標本で中央値 約1029 / 1033) ことが裏付けられた。"""
    src, dest, disp, pre, wb = action
    if not (src == dest and disp == -1 and pre == 0 and wb == 0):
        return False
    for a in legal_actions(state, side, exclude_foul=True):
        if a == action:
            continue
        _st, cap, _g = apply_action(state, side, a)
        if any(p[0] != side for _c, p in cap):
            return True
    return False

def is_mover_deg1(state, side, action, post, captured):
    """C_mover_deg1 (第4回で組み込み): 動いた自駒の経路 (開放辺の数) が
    3以上から1以下に新たに落ちる手。相手の駒を取っていない場合に限る。
    合成 (disp=-2) と即勝ち手は対象にしない。
    根拠: 第1回 n=1 (判断材料なし)、第3回 n=2/n=7 (中央値 2373.5/1032.7)、
    第4回 n=4/n=6 (中央値 1043.2/約2000) と、標本ごとに中央値が一貫して
    駒1枚分 (1000) 前後以上。壁版の C_wall_deg1 (第1回で採用) の移動版で、
    本人の第1則 (経路1の駒は危険) とも整合する。"""
    if post[2] != 0 and winner(post[0], post[3], post[4], side) == side:
        return False  # 即勝ちは対象にしない
    opp_cap = sum(1 for _c, p in captured if p[0] != side)
    if opp_cap > 0:
        return False
    src, dest, disp, _pre, _wb = action
    if disp == -2 or dest == src:
        return False
    pre_d = open_degree(state[1], src)
    post_d = open_degree(post[1], dest)
    return post_d <= 1 and pre_d >= 3

def pattern_flags(state, side, action, post, captured):
    """action を state で打った結果 (post, captured) に対する禁じ手パターンの集合。
    戻り値: set of str (空なら該当なし)"""
    pieces, walls, vents, _t0, _t1, _turn = state
    ppieces, pwalls, pvents, pt0, pt1, _pt = post
    flags = set()
    if post[2] != 0 and winner(ppieces, pt0, pt1, side) == side:
        return flags  # 即勝ちは禁じ手にしない
    own_cap = sum(1 for _c, p in captured if p[0] == side)
    opp_cap = sum(1 for _c, p in captured if p[0] != side)
    src, dest, disp, _pre, _wb = action

    # A: 補償のない自駒喪失
    if own_cap >= 1 and opp_cap == 0:
        flags.add('A_self_loss')

    # 自駒の対応表: post cell -> pre cell
    pre_cell_of = {}
    for cell, p in ppieces.items():
        if p[0] != side:
            continue
        if disp != -2 and cell == dest and src != dest:
            pre_cell_of[cell] = src  # 動いた駒
        else:
            pre_cell_of[cell] = cell  # 合成の与え手・受け手、その他の自駒は同じマス

    # B: リーチ圏 (1本の壁で呼吸点<=1の領域に切り離されるマス) へ新たに入る
    pre_danger = danger_mask(walls, vents)
    post_danger = danger_mask(pwalls, pvents)
    for cell, pc in pre_cell_of.items():
        if (post_danger >> cell) & 1 and not (pre_danger >> pc) & 1:
            if opp_cap == 0:
                flags.add('B_mover_reach' if pc == src and cell != pc else 'B_wall_reach')
            break

    # C: 自駒の経路が 3以上 -> 2以下 に新たに落ちる
    # C_wall_deg1: 壁で他の自駒の経路が 1以下に落ちる (第2パスで分離した絞り込み)
    for cell, pc in pre_cell_of.items():
        post_d = open_degree(pwalls, cell)
        if post_d <= 2 and open_degree(walls, pc) >= 3:
            if opp_cap == 0:
                is_mover = (pc == src and cell != pc)
                flags.add('C_mover_strangle' if is_mover else 'C_wall_strangle')
                if post_d <= 1 and not is_mover:
                    flags.add('C_wall_deg1')
    return flags


# ---------------- 第9回 (2026-12-06): 自滅パターンの分類 ----------------
# 本人の指示: CPU の自滅 (自分の手で自駒を失う / 呼吸点を失う) を無くす訓練。
# 初期配置の壁や区切り配置 (上3行/下4行) を原因とする自滅も「良くない手」
# として対象に含める。特に「壁の乱造による自滅」を重点とする。
# A_self_loss は第1回〜第8回を通して二相性 (詰んだ駒の喪失は無害 / 健康な
# 駒の喪失は駒1枚分以上の損失) のため不採用だった。今回は喪失の内訳
# (壁が原因か、動いた駒自身か、回避可能だったか、健康な駒だったか) で
# 分解し、見分け条件を探す。
# 即勝ち手はどのパターンにも該当させない (pattern_flags と同じ)。

def self_destruct_flags(state, side, action, post, captured, gone,
                        has_safe_alt=None):
    """自滅パターンの分類。戻り値: set of str。
    has_safe_alt: その局面に「自駒を1つも失わない合法手 (反則負け回避の
    集合内)」が存在すれば True。None なら回避可能性のパターンは付けない。
    壁原因の判定は反実仮想 (同じ移動・ずらしを壁なしで打つ) との比較。"""
    flags = set()
    ppieces, _pw, _pv, pt0, pt1, _pt = post
    if post[2] != 0 and winner(ppieces, pt0, pt1, side) == side:
        return flags  # 即勝ちは対象にしない
    own_cap = sum(1 for _c, p in captured if p[0] == side)
    opp_cap = sum(1 for _c, p in captured if p[0] != side)
    src, dest, disp, pre, wb = action
    n_walls = bin(pre).count('1') + bin(wb).count('1')

    # 呼吸点の消滅 (補償なし): 駒が死ななくても自滅の一歩として数える
    if gone and opp_cap == 0:
        flags.add('V_vent_loss')
        if own_cap == 0:
            flags.add('V_vent_only')

    if not (own_cap >= 1 and opp_cap == 0):
        return flags
    flags.add('A_self_loss')

    # 動いた駒の着地点 (合成と待機は src、それ以外は dest)
    mover_cell = src if (disp == -2 or dest == src) else dest
    mover_died = any(c == mover_cell and p[0] == side for c, p in captured)
    flags.add('A_mover_dies' if mover_died else 'A_bystander_dies')
    if own_cap >= 2:
        flags.add('A_multi_loss')

    # 壁が原因の喪失: 壁を置かない反実仮想では自駒の喪失が減る場合
    if pre or wb:
        _st2, cap2, _g2 = apply_action(state, side, (src, dest, disp, 0, 0))
        own_cap_nowall = sum(1 for _c, p in cap2 if p[0] == side)
        if own_cap_nowall < own_cap:
            flags.add('A_wall_kill')
            if n_walls >= 2:
                flags.add('A_wall2_kill')
            if has_safe_alt:
                flags.add('A_wall_kill_avoidable')

    # 健康な駒の喪失: 失った自駒が全て、手を打つ前に呼吸点3つ以上の
    # 領域にいた (詰んでいた駒の喪失は「無害な相」として分ける)
    comp, _sizes, vc = components(state[1], state[2])
    healthy = True
    for c, p in captured:
        if p[0] != side:
            continue
        pre_cell = src if c == mover_cell else c
        if vc[comp[pre_cell]] < 3:
            healthy = False
            break
    if healthy:
        flags.add('A_healthy')

    if has_safe_alt:
        flags.add('A_avoidable')
        if mover_died:
            flags.add('A_mover_avoidable')
    return flags


def has_safe_alternative(state, side, acts=None):
    """自駒を1つも失わない合法手 (反則負け回避の集合内) が存在するか。
    第9回の回避可能性の判定用。"""
    if acts is None:
        acts = legal_actions(state, side, exclude_foul=True)
    for a in acts:
        _st, cap, _g = apply_action(state, side, a)
        if not any(p[0] == side for _c, p in cap):
            return True
    return False


def is_avoidable_self_loss(captured, side, has_safe_alt):
    """A_avoidable (第9回で採用): 自駒だけを失い (相手の駒は取れず)、
    しかも自駒を失わない代替手が存在する手。喪失が不可避な場合 (代替手が
    無い) は対象にしない。第9回の2標本 (通常配置) で出現した全16件が
    最善手との価値差 1000以上 (うち6件は約97000 = 敗北級) であり、
    無害だった A_self_loss の事例は全て「代替手なし」の側にあった。
    区切り配置の全数調査でも、自滅手375件のうち 94.7% が価値差1000以上
    だった (残りは代替手なし側とみられる)。"""
    if not has_safe_alt:
        return False
    own_cap = sum(1 for _c, p in captured if p[0] == side)
    opp_cap = sum(1 for _c, p in captured if p[0] != side)
    return own_cap >= 1 and opp_cap == 0

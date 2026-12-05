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
from maze_engine4 import NB, winner
from maze_cpu4 import danger_mask

def open_degree(walls, cell):
    """駒を計算に入れない、そのマスの開放辺の数 (壁と盤の端だけが塞ぐ)。"""
    n = 0
    for _nb, bit in NB[cell]:
        if not (walls & bit):
            n += 1
    return n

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

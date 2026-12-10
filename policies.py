#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』の方針（手を返す関数）

計画書 第2節(3): カロンの思考は「今の状態から手を1つ返す関数」に
して差し替え可能にする。最初は単純なものでよい。

方針の署名は全て policy(engine, state, player, moves) -> move で
統一する。moves はエンジンが返した合法手のリストで、方針は
その中から1つを選んで返す。労働者側もカロン側も同じ署名で、
対戦の駆動側（auto_battle）がプレイヤーごとに別の関数を渡せる。
ルビーの追加配置も、意思決定点 'ruby' で同じ署名で呼ばれる。
"""

from config import RED, WHITE, BLACK, CHARON


def random_policy(engine, state, player, moves):
    """無作為に1つ選ぶ。"""
    return engine.rng.choice(moves)


def _opp(state, player):
    return state['players'][1 - player]


def _me(state, player):
    return state['players'][player]


def simple_policy(engine, state, player, moves):
    """単純な方針: 赤の予約を軸にし、除去できれば除去する。"""
    phase = state['phase']
    if phase == 'placement':
        return _simple_placement(state, player, moves)
    if phase == 'ruby':
        return _simple_ruby(state, player, moves)
    if phase == 'action':
        return _simple_action(state, player, moves)
    raise ValueError(phase)


def _simple_placement(state, player, moves):
    opp = _opp(state, player)
    by_type = {}
    for m in moves:
        by_type.setdefault(m['type'], []).append(m)
    # 《終末の到来》（三色の place_unit）: 相手の使用可能な石が
    # 2つ以上あるなら使う
    for m in by_type.get('place_unit', []):
        if m['W'] == 1 and m['B'] == 1 and m['R'] == 1:
            if opp['hex_white'] + opp['hex_black'] >= 2:
                return m
    # 赤の予約: 赤の数が最大のものを優先し、同数なら混合を優先
    units = by_type.get('place_unit', [])
    if units:
        return max(units, key=lambda m: (m['R'], m['B'] + m['W']))
    # 《黒の終わり》: 相手の黒石が2つ以上あるなら使う
    kuros = by_type.get('place_kuro', [])
    if kuros and opp['hex_black'] + opp['basket'] >= 2:
        return max(kuros, key=lambda m: m['W'] + m['B'])
    # カゴへ仕込む（全量）
    baskets = by_type.get('load_basket', [])
    if baskets:
        return max(baskets, key=lambda m: m['n'])
    # 白を下の六角へ（全量）
    whites = by_type.get('place_white', [])
    if whites:
        return max(whites, key=lambda m: m['n'])
    if kuros:
        return max(kuros, key=lambda m: m['W'] + m['B'])
    return moves[0]


def _simple_ruby(state, player, moves):
    """ルビーの追加配置。形の選び方は単純な方針:
    相手の使用可能な石が多ければ《終末の到来》、黒があれば
    貫通撃の形、白があれば重槍装備の形、それ以外は単体。
    能力を既に発動した出番では合法手が単体だけになる。"""
    opp = _opp(state, player)
    by_type = {m['type']: m for m in moves}
    if 'ruby_shumatsu' in by_type and (
            opp['hex_white'] + opp['hex_black'] >= 2):
        return by_type['ruby_shumatsu']
    mixes = [m for m in moves if m['type'] == 'ruby_mix']
    black_mix = [m for m in mixes if m['B'] > 0]
    if black_mix:
        return black_mix[0]
    white_mix = [m for m in mixes if m['W'] > 0]
    if white_mix:
        return max(white_mix, key=lambda m: m['W'])
    if 'ruby_shumatsu' in by_type:
        return by_type['ruby_shumatsu']
    return by_type['ruby_alone']


def _simple_action(state, player, moves):
    types = {m['type'] for m in moves}
    # 除去できるなら除去する（白石での除去を優先）
    if 'clear_white' in types:
        return {'type': 'clear_white'}
    if 'clear_black' in types:
        return {'type': 'clear_black'}
    # 相手の白石が2つ以上あるなら防御破壊
    if 'break_black' in types and _opp(state, player)['hex_white'] >= 2:
        return {'type': 'break_black'}
    return {'type': 'none'}


def hoard_policy(engine, state, player, moves):
    """温存方針: 赤を予約せず、石を貯める。敗北宣言の経路の
    確認用。ルビーの周期では単体で置く（置かざるを得ない）。"""
    phase = state['phase']
    if phase == 'placement':
        for want in ('load_basket', 'place_white', 'place_kuro'):
            cand = [m for m in moves if m['type'] == want]
            if cand:
                return max(cand, key=lambda m: m.get('n', 0))
        # 置けるのが赤の予約しかない場合は最小の1つ
        units = [m for m in moves if m['type'] == 'place_unit']
        if units:
            return min(units, key=lambda m: (m['R'], m['B'] + m['W']))
        return moves[0]
    if phase == 'ruby':
        return {'type': 'ruby_alone'}
    if phase == 'action':
        # 相手の単位（設置の義務で置かざるを得なかった赤など）は
        # 解決される前に取り除き、得点に届かせない
        types = {m['type'] for m in moves}
        if 'clear_white' in types:
            return {'type': 'clear_white'}
        if 'clear_black' in types:
            return {'type': 'clear_black'}
        return {'type': 'none'}
    raise ValueError(phase)


def guard_policy(engine, state, player, moves):
    """守りの方針: 白石を下の六角に備え、相手の単位（ルビーを
    含む）が来たら直ちに取り除く。敗北宣言の経路の確認用。"""
    phase = state['phase']
    if phase == 'placement':
        whites = [m for m in moves if m['type'] == 'place_white']
        if whites:
            return max(whites, key=lambda m: m['n'])
        baskets = [m for m in moves if m['type'] == 'load_basket']
        if baskets:
            return max(baskets, key=lambda m: m['n'])
        kuros = [m for m in moves if m['type'] == 'place_kuro']
        if kuros:
            return max(kuros, key=lambda m: m['W'] + m['B'])
        units = [m for m in moves if m['type'] == 'place_unit']
        if units:
            return min(units, key=lambda m: (m['R'], m['B'] + m['W']))
        return moves[0]
    if phase == 'action':
        types = {m['type'] for m in moves}
        if 'clear_white' in types:
            return {'type': 'clear_white'}
        if 'clear_black' in types:
            return {'type': 'clear_black'}
        return {'type': 'none'}
    raise ValueError(phase)


POLICIES = {
    'random': random_policy,
    'simple': simple_policy,
    'hoard': hoard_policy,
    'guard': guard_policy,
}

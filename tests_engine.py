#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』エンジンの要点テスト

自動対戦では当たりにくい個別ルールを、状態を組んで直接確認する。
"""

import copy

from config import RED, WHITE, BLACK, WORKER, CHARON
from engine import Engine, IllegalMove


def base_state(engine, turn=1, current=WORKER):
    """進行4まで進んだ形（待機は空、総数16が全て出ている）に
    整えた状態を作る補助。"""
    s = engine.new_state()
    s['bag'].extend(s['waiting'])
    s['waiting'] = []
    s['sets_added'] = 3
    s['stage'] = 4
    s['turn'] = turn
    s['current'] = current
    s['phase'] = 'placement'
    snap = copy.deepcopy(s)
    snap['placement_snapshot'] = None
    s['placement_snapshot'] = snap
    assert engine.check_integrity(s) == []
    return s


def set_box(state, player, red=0, white=0, black=0):
    """木箱と袋の内訳を直接そろえる（総数の保存を保つ）。"""
    p = state['players'][player]
    # 現在の木箱を袋へ戻す
    for color in (RED, WHITE, BLACK):
        state['bag'].extend([color] * p['box'][color])
        p['box'][color] = 0
    for color, n in ((RED, red), (WHITE, white), (BLACK, black)):
        for _ in range(n):
            state['bag'].remove(color)
            p['box'][color] += 1


def test_three_color_normalization():
    """三色を多めに出す配置は各色1つずつに正規化され、超える分は
    木箱に残り、《終末の到来》として即時解決する（第3節）。"""
    e = Engine(seed=3)
    s = base_state(e)
    set_box(s, WORKER, red=2, white=2, black=2)
    opp = s['players'][CHARON]
    opp['hex_white'] = 2
    opp['hex_black'] = 1
    # 相手の六角の石の分は袋から引いて総数を合わせる
    for color, n in ((WHITE, 2), (BLACK, 1)):
        for _ in range(n):
            s['bag'].remove(color)
    assert e.check_integrity(s) == []
    s2 = e.apply(s, {'type': 'place_unit', 'R': 2, 'W': 2, 'B': 2})
    box = s2['players'][WORKER]['box']
    assert (box[RED], box[WHITE], box[BLACK]) == (1, 1, 1), box
    assert s2['players'][CHARON]['hex_white'] == 0
    assert s2['players'][CHARON]['hex_black'] == 0
    assert s2['players'][WORKER]['unit'] is None  # 単位として残らない
    assert s2['stats']['shumatsu_uses'] == 1
    assert e.check_integrity(s2) == []
    print('ok three-color normalization')


def test_enhancement_override():
    """ロードマップ強化は設定表の上書きとして働く: レベル2では
    貫通撃などが進行1から、終末の到来が進行2から使える。"""
    enh = {WORKER: {'kantsu': 2, 'jusou': 2, 'kuro': 2, 'shumatsu': 2}}
    e = Engine(seed=4, enhancements=enh)
    assert e.unlock_stage(WORKER, 'kantsu') == 1
    assert e.unlock_stage(WORKER, 'shumatsu') == 2
    assert e.unlock_stage(CHARON, 'kantsu') == 3  # 指定なしは既定
    s = e.new_state()
    s = e.settle(s)
    assert s['stage'] == 1
    set_box(s, WORKER, red=1, white=0, black=1)
    moves = e.legal_moves(s)
    assert any(m['type'] == 'place_unit' and m['B'] > 0 for m in moves)
    print('ok enhancement override')


def _ruby_turn_state():
    e = Engine(seed=5)
    s = base_state(e, turn=26, current=CHARON)
    return e, s


def test_ruby_merge_and_double_ability():
    """ルビーの追加配置: 通常配置の単位への統合と、能力の
    二重発動の禁止（第7節）。"""
    # (a) 通常配置が素の赤単位なら、追加配置の混合が統合される
    e, s = _ruby_turn_state()
    set_box(s, CHARON, red=2, white=0, black=2)
    assert e.check_integrity(s) == []
    s = e.apply(s, {'type': 'place_unit', 'R': 2, 'W': 0, 'B': 0})
    assert s['phase'] == 'ruby'
    moves = e.legal_moves(s)
    assert any(m['type'] == 'ruby_mix' and m['B'] > 0 for m in moves)
    s = e.apply(s, {'type': 'ruby_mix', 'W': 0, 'B': 1})
    unit = s['players'][CHARON]['unit']
    assert unit == {'R': 3, 'W': 0, 'B': 1, 'ruby': True}, unit
    assert s['rubies_at_feet'] == 2
    assert e.check_integrity(s) == []
    # (b) 通常配置で能力（貫通撃）を発動した出番では、追加配置は
    # ルビー単体だけが合法になり、混合は弾かれる
    e, s = _ruby_turn_state()
    set_box(s, CHARON, red=1, white=1, black=2)
    s = e.apply(s, {'type': 'place_unit', 'R': 1, 'W': 0, 'B': 1})
    assert s['phase'] == 'ruby' and s['ability_used']
    moves = e.legal_moves(s)
    assert moves == [{'type': 'ruby_alone'}], moves
    try:
        e.apply(s, {'type': 'ruby_mix', 'W': 1, 'B': 0})
        raise AssertionError('double ability was not rejected')
    except IllegalMove:
        pass
    s = e.apply(s, {'type': 'ruby_alone'})
    unit = s['players'][CHARON]['unit']
    assert unit == {'R': 2, 'W': 0, 'B': 1, 'ruby': True}, unit
    assert e.check_integrity(s) == []
    print('ok ruby merge / double-ability ban')


def test_concession_turn48():
    """48ターン目: 開始フェイズで6回目のルビーが通ればカロンの
    勝ち、通らなければドローの後に敗北宣言（第1節）。"""
    # (a) ルビーが通ってカロンが勝つ
    e = Engine(seed=6)
    s = base_state(e, turn=48, current=CHARON)
    s['phase'] = 'start'
    s['players'][CHARON]['unit'] = {'R': 1, 'W': 0, 'B': 0, 'ruby': True}
    s['rubies_at_feet'] = 2
    s['players'][WORKER]['received'] = 2
    # 得点済みの赤2つは袋から引いて総数を合わせる
    for _ in range(2):
        s['bag'].remove(RED)
    assert e.check_integrity(s) == [], e.check_integrity(s)
    s = e.settle(s)
    assert s['winner'] == CHARON and s['win_reason'] == 'score', s
    # (b) 単位が無ければ敗北宣言で労働者の勝ち
    e = Engine(seed=6)
    s = base_state(e, turn=48, current=CHARON)
    s['phase'] = 'start'
    s = e.settle(s)
    assert s['winner'] == WORKER and s['win_reason'] == 'concession', s
    print('ok concession turn 48')


def test_black_use_condition():
    """黒石は相手の単位が予約盤にある時にしか使えない（第3節）。
    防御破壊も同じ条件に従う。"""
    e = Engine(seed=8)
    s = base_state(e, turn=3, current=WORKER)
    s['phase'] = 'action'
    me = s['players'][WORKER]
    me['hex_black'] = 2
    s['bag'].remove(BLACK)
    s['bag'].remove(BLACK)
    s['players'][CHARON]['hex_white'] = 1
    s['bag'].remove(WHITE)
    # 相手の単位が無い間は break_black は合法手に無い
    moves = e.legal_moves(s)
    assert {'type': 'break_black'} not in moves
    # 自分の単位があっても条件は満たされない
    me['unit'] = {'R': 1, 'W': 0, 'B': 0, 'ruby': False}
    s['bag'].remove(RED)
    moves = e.legal_moves(s)
    assert {'type': 'break_black'} not in moves
    # 相手の単位があれば使える
    s['players'][CHARON]['unit'] = {'R': 1, 'W': 0, 'B': 0, 'ruby': False}
    s['bag'].remove(RED)
    moves = e.legal_moves(s)
    assert {'type': 'break_black'} in moves
    assert {'type': 'clear_black'} in moves
    assert e.check_integrity(s) == []
    print('ok black use condition')


def test_black_alone_rejected():
    """K-004（裁定済み）: 黒石1つだけの予約盤配置は認めない。
    既定の設定では合法手に生成されず、直接適用しても弾かれる。
    設定 black_alone_unit=True の時だけ開くことも確認する。"""
    e = Engine(seed=11)
    s = base_state(e)
    set_box(s, WORKER, black=2)
    assert e.check_integrity(s) == []
    moves = e.legal_moves(s)
    assert not any(m['type'] == 'place_unit' and m['R'] == 0
                   for m in moves), moves
    try:
        e.apply(s, {'type': 'place_unit', 'R': 0, 'W': 0, 'B': 1})
        raise AssertionError('black-alone unit was not rejected')
    except IllegalMove:
        pass
    # 設定で開いた場合のみ生成・適用できる（切替の確認）
    e2 = Engine(seed=11, config={'black_alone_unit': True})
    s2 = base_state(e2)
    set_box(s2, WORKER, black=2)
    moves2 = e2.legal_moves(s2)
    assert any(m['type'] == 'place_unit' and m['R'] == 0 and m['B'] == 2
               for m in moves2), moves2
    s3 = e2.apply(s2, {'type': 'place_unit', 'R': 0, 'W': 0, 'B': 2})
    assert s3['players'][WORKER]['unit'] == {
        'R': 0, 'W': 0, 'B': 2, 'ruby': False}
    assert e2.check_integrity(s3) == []
    print('ok black-alone unit rejected (K-004)')


def test_white_alone_rejected():
    """K-004（裁定済み）: 白石1つだけの予約盤配置も同様に認めない。
    白石を下の六角へ置く手（place_white）は別の定義のある形で、
    そちらは通常どおり生成される。"""
    e = Engine(seed=12)
    s = base_state(e)
    set_box(s, WORKER, white=2)
    assert e.check_integrity(s) == []
    moves = e.legal_moves(s)
    assert not any(m['type'] == 'place_unit' and m['R'] == 0
                   for m in moves), moves
    assert any(m['type'] == 'place_white' for m in moves), moves
    try:
        e.apply(s, {'type': 'place_unit', 'R': 0, 'W': 1, 'B': 0})
        raise AssertionError('white-alone unit was not rejected')
    except IllegalMove:
        pass
    # 設定で開いた場合のみ生成・適用できる（切替の確認）
    e2 = Engine(seed=12, config={'white_alone_unit': True})
    s2 = base_state(e2)
    set_box(s2, WORKER, white=2)
    moves2 = e2.legal_moves(s2)
    assert any(m['type'] == 'place_unit' and m['R'] == 0 and m['W'] == 2
               for m in moves2), moves2
    s3 = e2.apply(s2, {'type': 'place_unit', 'R': 0, 'W': 2, 'B': 0})
    assert s3['players'][WORKER]['unit'] == {
        'R': 0, 'W': 2, 'B': 0, 'ruby': False}
    assert e2.check_integrity(s3) == []
    print('ok white-alone unit rejected (K-004)')


if __name__ == '__main__':
    test_three_color_normalization()
    test_enhancement_override()
    test_ruby_merge_and_double_ability()
    test_concession_turn48()
    test_black_use_condition()
    test_black_alone_rejected()
    test_white_alone_rejected()
    print('all engine point tests passed')

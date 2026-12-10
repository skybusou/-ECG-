#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』ロードマップ骨格のテスト

地図の構造、最初から最後までの踏破、強化のエンジンへの反映、
秘密のマスの枠の取り外しを確認する。
"""

import os
import tempfile

from config import WORKER, CHARON
from engine import Engine
from policies import POLICIES
from auto_battle import play_game
from tests_engine import base_state, set_box
import roadmap as rm


def walk_all_paths(roadmap, save, route_pick=None):
    """全ての道を歩いて秘密のマスまで進める歩行の補助。
    route_pick は (能力, 何本目の道か) -> 'a'/'b' の分岐の選び方。"""
    done = []
    steps = 0
    while save['position'] != rm.SECRET:
        steps += 1
        assert steps <= 200, 'walk did not terminate'
        pos = save['position']
        opts = rm.choices(roadmap, save)
        assert opts, 'no choices at %s' % pos
        if rm.SECRET in opts:
            save = rm.advance(roadmap, save, rm.SECRET)
            break
        if pos in (rm.START, rm.GATHER):
            # まだ歩いていない道の入口を選ぶ
            remaining = [ab for ab in rm.ABILITIES if ab not in done]
            entry = '%s_1' % remaining[0]
            assert entry in opts, (entry, opts)
            save = rm.advance(roadmap, save, entry)
            done.append(remaining[0])
        elif len(opts) == 2:
            # 分岐: 道ごとに a/b を選んで両経路を通す
            pick = (route_pick or (lambda ab, n: 'a'))(
                pos.rsplit('_', 1)[0], len(done))
            nxt = [o for o in opts if o.endswith(pick)]
            assert len(nxt) == 1, opts
            save = rm.advance(roadmap, save, nxt[0])
        else:
            save = rm.advance(roadmap, save, opts[0])
    return save


def test_map_structure():
    """地図の構造: 検証を通り、マスの数と種類が裁定案どおりで、
    分岐の両経路が段階2の強化マスで合流すること。"""
    roadmap = rm.build_map()
    errors = rm.validate_map(roadmap)
    assert errors == [], errors
    nodes = roadmap['nodes']
    kinds = {}
    for n in nodes.values():
        kinds[n['kind']] = kinds.get(n['kind'], 0) + 1
    assert kinds['enhance'] == 8, kinds
    assert kinds['secret'] == 1, kinds
    assert kinds['talk'] == 4, kinds
    assert kinds['charon_variant'] == 4, kinds
    assert kinds['battle'] == 12, kinds
    # 分岐（kantsu_3 の次）は2つで、両方とも段階2の強化マスへ合流
    branch_from = nodes['kantsu_3']['next']
    assert len(branch_from) == 2, branch_from
    for nid in branch_from:
        assert nodes[nid]['next'] == ['kantsu_5'], nodes[nid]
    assert nodes['kantsu_5']['kind'] == 'enhance'
    assert nodes['kantsu_5']['stage'] == 2
    # 全ての道の最後は合流点へ集まる
    for ab in rm.ABILITIES:
        assert nodes['%s_6' % ab]['next'] == [rm.GATHER]
    print('ok map structure')


def test_full_traversal():
    """最初から最後まで: 4本の道を歩くたびにその能力の強化が
    段階2まで解放され、全部そろう前は秘密のマスが開かず、
    そろった後に合流点から秘密へ進めること。"""
    roadmap = rm.build_map()
    save = rm.new_save()
    # 序盤は秘密が開いていない
    save = rm.advance(roadmap, save, 'kantsu_1')
    assert save['enhancements'] == {}
    save = rm.advance(roadmap, save)          # kantsu_2: 強化 段階1
    assert save['enhancements'] == {'kantsu': 1}
    save = rm.advance(roadmap, save)          # kantsu_3
    save = rm.advance(roadmap, save, 'kantsu_4a')
    save = rm.advance(roadmap, save)          # kantsu_5: 強化 段階2
    assert save['enhancements'] == {'kantsu': 2}
    save = rm.advance(roadmap, save)          # kantsu_6
    save = rm.advance(roadmap, save)          # gather
    assert save['position'] == rm.GATHER
    # まだ全部そろっていないので秘密は候補に出ない
    assert rm.SECRET not in rm.choices(roadmap, save)
    assert not rm.all_enhanced(roadmap, save)
    # 残りの道を歩く（分岐は b 経路も通す）
    save = walk_all_paths(roadmap, save,
                          route_pick=lambda ab, n: 'b' if n % 2 else 'a')
    assert save['position'] == rm.SECRET
    assert save['secret_reached'] is True
    for ab in rm.ABILITIES:
        assert save['enhancements'][ab] == 2, save['enhancements']
    assert rm.all_enhanced(roadmap, save)
    print('ok full traversal')


def test_engine_reflection():
    """強化がエンジン側の解放条件に正しく反映されること:
    ロードマップの保存データから作った enhancements で、
    労働者の解放進行だけが段階どおりに早まり、カロンは既定の
    ままであること（K-001 の裁定案）。実際の合法手でも確認する。"""
    roadmap = rm.build_map()
    save = rm.new_save()
    # 貫通撃の道を最後まで歩いて段階2まで解放する
    for nxt in ('kantsu_1', None, None, 'kantsu_4b', None, None, None):
        save = rm.advance(roadmap, save, nxt)
    assert save['position'] == rm.GATHER
    assert save['enhancements'] == {'kantsu': 2}
    enh = rm.engine_enhancements(roadmap, save)
    assert enh == {WORKER: {'kantsu': 2}}, enh
    e = Engine(seed=4, enhancements=enh)
    assert e.unlock_stage(WORKER, 'kantsu') == 1   # 進行1から
    assert e.unlock_stage(WORKER, 'jusou') == 3    # 未強化は既定
    assert e.unlock_stage(WORKER, 'shumatsu') == 4
    assert e.unlock_stage(CHARON, 'kantsu') == 3   # カロンは既定
    # 実際の合法手: 進行1でも貫通撃の混合が置ける
    s = e.new_state()
    s = e.settle(s)
    assert s['stage'] == 1 and s['current'] == WORKER
    set_box(s, WORKER, red=1, white=0, black=1)
    moves = e.legal_moves(s)
    assert any(m['type'] == 'place_unit' and m['B'] > 0 for m in moves)
    # 段階1の解放では解放進行が2になること
    save1 = rm.new_save()
    save1['enhancements'] = {'shumatsu': 1}
    e1 = Engine(seed=4,
                enhancements=rm.engine_enhancements(roadmap, save1))
    assert e1.unlock_stage(WORKER, 'shumatsu') == 3
    print('ok engine reflection')


def test_win_advances_one_square():
    """実際の対戦で労働者が勝つと、ロードマップがちょうど1マス
    進むこと。カロンが勝った場合は進まないこと。"""
    roadmap = rm.build_map()
    save = rm.new_save()
    # 守り対温存は敗北宣言で労働者の勝ちになる経路
    engine = Engine(seed=20301207)
    policies = {WORKER: POLICIES['guard'], CHARON: POLICIES['hoard']}
    final, errors = play_game(engine, policies)
    assert errors == [], errors[:3]
    assert final['winner'] == WORKER
    # 出発点は行き先が4つあるので、勝利の進行は行き先を指定して行う
    save2 = rm.advance(roadmap, save, rm.choices(roadmap, save)[0])
    assert save2['position'] in rm.choices(roadmap, save)
    assert save2['position'] != save['position']
    # 行き先が1つの場所では on_battle_result がそのまま進める
    save_mid = rm.new_save()
    save_mid['position'] = 'kantsu_1'
    save4 = rm.on_battle_result(roadmap, save_mid, WORKER)
    assert save4['position'] == 'kantsu_2'
    # 敗北では進まない
    save3 = rm.on_battle_result(roadmap, save, CHARON)
    assert save3['position'] == save['position']
    print('ok win advances one square')


def test_branch_choice():
    """分岐では行き先の指定が必要で、指定すれば進めること
    （K-005 の裁定案）。"""
    roadmap = rm.build_map()
    save = rm.new_save()
    save['position'] = 'kantsu_3'
    opts = rm.choices(roadmap, save)
    assert len(opts) == 2
    try:
        rm.advance(roadmap, save)
        raise AssertionError('branch without choice was not rejected')
    except ValueError:
        pass
    for nid in opts:
        s2 = rm.advance(roadmap, save, nid)
        assert s2['position'] == nid
        assert s2 is not save and save['position'] == 'kantsu_3'
    print('ok branch choice')


def test_secret_frame_removable():
    """K-002（裁定済み）: 秘密のマスの枠を外しても全体が壊れない
    こと。地図の検証を通り、全ての道を歩けて、強化は全て解放
    できること。"""
    roadmap = rm.build_map({'include_secret': False})
    assert rm.SECRET not in roadmap['nodes']
    errors = rm.validate_map(roadmap)
    assert errors == [], errors
    save = rm.new_save()
    # 全ての道を歩く（秘密が無いので合流点で歩行を終える）
    done = []
    steps = 0
    while not (rm.all_enhanced(roadmap, save)
               and save['position'] == rm.GATHER):
        steps += 1
        assert steps <= 200
        pos = save['position']
        opts = rm.choices(roadmap, save)
        assert rm.SECRET not in opts
        if pos in (rm.START, rm.GATHER):
            remaining = [ab for ab in rm.ABILITIES if ab not in done]
            save = rm.advance(roadmap, save, '%s_1' % remaining[0])
            done.append(remaining[0])
        elif len(opts) == 2:
            save = rm.advance(roadmap, save, opts[0])
        else:
            save = rm.advance(roadmap, save, opts[0])
    assert rm.all_enhanced(roadmap, save)
    assert save['secret_reached'] is False
    # 合流点からは別の道の入口だけが候補になる
    assert set(rm.choices(roadmap, save)) == {
        '%s_1' % ab for ab in rm.ABILITIES}
    print('ok secret frame removable')


def test_save_roundtrip():
    """保存データの JSON 往復とファイル保存が、現在位置と
    解放済みの段階を保つこと。"""
    save = rm.new_save()
    save['position'] = 'jusou_5'
    save['enhancements'] = {'jusou': 2, 'kuro': 1}
    text = rm.save_to_json(save)
    assert rm.save_from_json(text) == save
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'roadmap-save.json')
        rm.save_to_file(save, path)
        assert rm.load_from_file(path) == save
    print('ok save roundtrip')


if __name__ == '__main__':
    test_map_structure()
    test_full_traversal()
    test_engine_reflection()
    test_win_advances_one_square()
    test_branch_choice()
    test_secret_frame_removable()
    test_save_roundtrip()
    print('all roadmap tests passed')

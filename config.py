#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』設定表（数値と段階）

正本: ~/workspace/user/刻響盤-ver2.29-2026-12-09.txt
計画書: ~/workspace/user/刻響盤-開発計画書-2026-12-07.txt 第2節(2)

数値と段階は全てこの表に寄せる。ロードマップによる強化は、
この表の「abilities」（解放段階の列）への上書きとして表す
（強化レベルは Engine の enhancements 引数で渡す）。
"""

RED, WHITE, BLACK = 'R', 'W', 'B'
COLORS = (RED, WHITE, BLACK)

# プレイヤー番号: 0=労働者（常に先攻）, 1=カロン（後手）
WORKER, CHARON = 0, 1

DEFAULT_CONFIG = {
    # 初期袋（共有袋）: 赤3・白2・黒2（第2節。ver.2.29 で
    # 赤4・白3・黒3の計10個から計7個へ変更された）
    'initial_bag': {RED: 3, WHITE: 2, BLACK: 2},
    # 開始時、互いの木箱へ初期袋から引く石の数（第2節）。
    # 配り方はランダム（ver.2.28 で固定の赤1ずつから改められ、
    # ver.2.29 でも維持）。
    'initial_box_draw': 1,
    # 待機のセット数。進行が上がるたびに赤・白・黒 各1個（計3個）が
    # 待機から袋へ移る（第4節）。進行2・3・4で計3セット。
    'waiting_sets': 3,
    # 進行の段階表（第4節）。到達の目安はターン数（両者の出番を
    # 交互に数えた通し番号）: 進行2は5ターン目、進行3は11ターン目、
    # 進行4は19ターン目から。ドロー数は進行の数だけ。
    'stages': [
        {'stage': 1, 'from_turn': 1,  'draw': 1},
        {'stage': 2, 'from_turn': 5,  'draw': 2},
        {'stage': 3, 'from_turn': 11, 'draw': 3},
        {'stage': 4, 'from_turn': 19, 'draw': 4},
    ],
    # 1回の配置で置ける赤石の上限（第3節）
    'red_place_cap': 3,
    # 勝利に必要な得点（相手の左下の六角の赤石の合計。第1節）
    'win_score': 3,
    # 能力の解放段階（第6節と計画書 第1節）。
    # 各能力は「強化レベル -> 解放される進行」の列で持つ。
    # レベル0がデフォルト。ロードマップの強化マス8段階は
    # 貫通撃・重槍装備・黒の終わりが各2段階（進行3->2->1）、
    # 終末の到来が2段階（進行4->3->2、下限は進行2）に対応する。
    'abilities': {
        'kantsu':   [3, 2, 1],   # 《貫通撃》 赤黒混合
        'jusou':    [3, 2, 1],   # 《重槍装備》 赤白混合
        'kuro':     [3, 2, 1],   # 《黒の終わり》 白黒混合（即時解決）
        'shumatsu': [4, 3, 2],   # 《終末の到来》 三色各1（即時解決）
    },
    # ルビーの周期（第7節）: 全体ターンで 26・30・34・38・42・46。
    # いずれもカロンの出番（偶数ターン）である。
    'ruby_turns': [26, 30, 34, 38, 42, 46],
    # カロンが持つルビーの物理的な個数（第7節）
    'ruby_count': 3,
    # カロンの敗北宣言のターン（第1節）: 48ターン目（カロンの
    # 24回目の出番）のドローフェイズ終了時点で労働者の勝ち。
    'concession_turn': 48,
    # K-004（裁定管理, 2026-12-07 裁定済み）: 黒石1つだけを予約盤に
    # 置く配置は認めない。予約盤に置けるのは定義のある形（赤を含む
    # 単位、《黒の終わり》の白黒混合、《終末の到来》の三色）だけ。
    # 既定は False（認めない）で、この値でのみ切替可能にしてある。
    'black_alone_unit': False,
    # K-004（同上）: 白石1つだけの予約盤配置も同様に認めない。
    # 黒単独と同じく、既定は False（認めない）。
    'white_alone_unit': False,
}


def stage_at_turn(config, turn):
    """ターン数（通し番号）から現在の進行を返す。"""
    stage = config['stages'][0]['stage']
    for row in config['stages']:
        if turn >= row['from_turn']:
            stage = row['stage']
    return stage


def draw_count(config, stage):
    for row in config['stages']:
        if row['stage'] == stage:
            return row['draw']
    raise KeyError(stage)


def expected_in_play(config, sets_added):
    """進行で追加されたセット数に対する、盤・木箱・袋に出ている
    石の総数と色別の内訳（待機とルビーを除く）。
    進行1で7個（赤3・白2・黒2）、セット追加ごとに各色+1で、
    進行4では16個（赤6・白5・黒5）。"""
    base = config['initial_bag']
    return {
        RED: base[RED] + sets_added,
        WHITE: base[WHITE] + sets_added,
        BLACK: base[BLACK] + sets_added,
        'total': sum(base.values()) + 3 * sets_added,
    }

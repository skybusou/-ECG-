#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』ルールエンジン（画面を持たない純粋なロジック）

正本: ~/workspace/user/刻響盤-ver2.29-2026-12-09.txt
計画書: ~/workspace/user/刻響盤-開発計画書-2026-12-07.txt 第2節

構造:
  - 盤面は1つの状態データ（dict）にまとめる。袋・木箱・カゴ・
    各六角・予約盤の単位・待機・ルビー・ターン数・フェイズを含む。
  - 手はデータ（dict）として渡し、エンジンが次の状態を返す。
    apply() は入力の状態を変更せず、新しい状態を返す。
  - フェイズ（開始->ドロー->設置->行動）はエンジンが管理する。
    開始とドローは自動処理（advance/settle）で進み、設置・
    ルビー追加配置・行動の意思決定点で止まる。
  - 「設置フェイズからのやり直し」は、設置フェイズ開始時点の
    状態の控え（placement_snapshot）に戻すことで実現する。
  - 数値と段階は config.py の設定表に寄せ、直接書かない。

手の形式（データ）:
  設置フェイズ:
    {'type': 'place_unit', 'R': n, 'W': n, 'B': n}
        予約盤への配置。赤を含む単位を作る。混合は能力の解放が条件。
        三色が混ざった場合は《終末の到来》として各色1つずつに
        正規化され（超える分は木箱に残る）、即時解決する（第3節）。
    {'type': 'place_kuro', 'W': n, 'B': n}
        《黒の終わり》: 白黒混合、即時解決（第6節）。
    {'type': 'place_white', 'n': n}   下の六角へ白石を置く。
    {'type': 'load_basket', 'n': n}   右下の六角のカゴへ黒石を入れる。
  ルビーの追加配置（カロンの出番のうち周期に当たるものだけ。
  通常配置の後に意思決定点 'ruby' が来る）:
    {'type': 'ruby_alone'}            ルビー単体。通常配置の単位が
                                      あればそこへ統合される。
    {'type': 'ruby_mix', 'W': n, 'B': n}
        ルビーに白か黒の一方を組み合わせる（両方は終末形になる）。
        通常配置の単位へ統合されるか、単位が無ければ単独の単位に
        なる。能力を既に発動した出番では使えない（二重発動の禁止）。
    {'type': 'ruby_shumatsu'}
        ルビー＋白1＋黒1で《終末の到来》。即時解決で統合されない。
  行動フェイズ（アプローチは1回だけ）:
    {'type': 'clear_white'}  下の六角の白石で相手の単位を取り除く。
    {'type': 'clear_black'}  使用可能な黒石で相手の単位を取り除く。
    {'type': 'break_black'}  黒石1つで相手の下の六角の白石1つを破壊。
    {'type': 'none'}         何もしない。

前提（本文の記述に基づく実装判断）:
  - ルビーは周期の出番に必ず置かれる（第7節「ルビーは6回全てが
    実際に置かれる」）。意思決定点 'ruby' は必ず発生し、合法手は
    常に1つ以上ある（ruby_alone が常に選べる）。
  - 配給は袋から無作為に引く（第5節の「非公開ロジック」の実装側
    の置き方）。袋へ石が戻る・加わるたびに袋を混ぜる（旧検証基盤
    で確認された、戻した石がそのまま引かれる偏りを避けるため）。
"""

import copy
import random

from config import (RED, WHITE, BLACK, COLORS, WORKER, CHARON,
                    DEFAULT_CONFIG, stage_at_turn, draw_count,
                    expected_in_play)


class IllegalMove(Exception):
    pass


def _merge_config(base, override):
    cfg = copy.deepcopy(base)
    if override:
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(value)
            else:
                cfg[key] = value
    return cfg


class Engine:
    def __init__(self, config=None, seed=None, enhancements=None):
        """
        config: 設定表の上書き（DEFAULT_CONFIG への部分上書き）。
        enhancements: ロードマップ強化の指定 {player: {ability: level}}。
            能力の解放段階を設定表の列から選ぶ「上書き」として働く。
            対称かどうか（K-001）は未決のため、デフォルトは両者とも
            レベル0で、指定はプレイヤー別に渡せる形にしてある。
        """
        self.config = _merge_config(DEFAULT_CONFIG, config)
        self.rng = random.Random(seed)
        self.enhancements = enhancements or {}

    # ---------- 設定の参照 ----------
    def unlock_stage(self, player, ability):
        levels = self.config['abilities'][ability]
        level = self.enhancements.get(player, {}).get(ability, 0)
        level = max(0, min(level, len(levels) - 1))
        return levels[level]

    def ability_available(self, state, player, ability):
        return state['stage'] >= self.unlock_stage(player, ability)

    def is_ruby_turn(self, state):
        return (state['current'] == CHARON
                and state['turn'] in self.config['ruby_turns'])

    # ---------- 初期状態 ----------
    def new_state(self):
        cfg = self.config
        bag = []
        for color in COLORS:
            bag.extend([color] * cfg['initial_bag'][color])
        self.rng.shuffle(bag)
        players = []
        for _ in range(2):
            players.append({
                'box': {RED: 0, WHITE: 0, BLACK: 0},  # 木箱
                'hex_white': 0,   # 下の六角の白石（使用可能）
                'hex_black': 0,   # 右下の六角の黒石（使用可能）
                'basket': 0,      # カゴの中の黒石（未発動）
                'received': 0,    # 得点として左下の六角に置かれた赤石
                'unit': None,     # 予約盤の自分の単位（最大1つ）
            })
        # 開始時、互いの木箱へ初期袋から1つずつランダムに引いた
        # 石が配られる（第2節。袋は上でシャッフル済みのため、
        # 末尾から取ることがランダムな引きにあたる）
        for p in players:
            for _ in range(cfg['initial_box_draw']):
                stone = bag.pop()
                p['box'][stone] += 1
        waiting = []
        for _ in range(cfg['waiting_sets']):
            waiting.extend([RED, WHITE, BLACK])
        return {
            'turn': 1,                 # ターン数（通し番号）
            'current': WORKER,         # 労働者は常に先攻
            'phase': 'start',          # start/draw/placement/ruby/action/over
            'stage': 1,
            'sets_added': 0,
            'bag': bag,
            'waiting': waiting,
            'players': players,
            'rubies_at_feet': cfg['ruby_count'],  # コツの足元のルビー
            'rubies_scored': 0,        # 得点として置かれたままのルビー
            'winner': None,
            'win_reason': None,        # 'score' / 'concession'
            'placement_snapshot': None,
            'ability_used': False,     # この設置で能力を発動したか
            'stats': {
                'placements': 0, 'units_removed': 0,
                'kuro_uses': 0, 'kuro_removed': 0,
                'shumatsu_uses': 0, 'shumatsu_removed': 0,
                'ruby_uses': 0, 'ruby_merged': 0,
                'forced_passes': 0, 'draw_shortfalls': 0,
                'scored_reds': 0,
            },
        }

    # ---------- 内部ユーティリティ ----------
    def _to_bag(self, state, stones):
        """石を袋へ戻す（または加える）。戻した石は袋の中で混ざる
        ものとして、そのたびにシャッフルする。"""
        state['bag'].extend(stones)
        self.rng.shuffle(state['bag'])

    def _remove_unit(self, state, owner_idx, scored):
        """予約盤の単位を取り除く/解決する共通処理。
        scored=True（開始フェイズの解決）: 赤石は相手の左下の六角へ
        得点として置かれ、白・黒は袋へ。ルビーは得点として残る。
        scored=False（除去）: ルビーはコツの足元へ戻り、他の石は
        全て袋へ。"""
        p = state['players'][owner_idx]
        unit = p['unit']
        assert unit is not None
        p['unit'] = None
        if scored:
            opp = state['players'][1 - owner_idx]
            opp['received'] += unit[RED]
            state['stats']['scored_reds'] += unit[RED]
            if unit['ruby']:
                state['rubies_scored'] += 1
            self._to_bag(state, [WHITE] * unit[WHITE])
            self._to_bag(state, [BLACK] * unit[BLACK])
        else:
            reds_to_bag = unit[RED]
            if unit['ruby']:
                state['rubies_at_feet'] += 1
                reds_to_bag -= 1
            self._to_bag(state, [RED] * reds_to_bag)
            self._to_bag(state, [WHITE] * unit[WHITE])
            self._to_bag(state, [BLACK] * unit[BLACK])
            state['stats']['units_removed'] += 1

    def _resolve_shumatsu(self, state, idx, used_ruby):
        """《終末の到来》の即時解決（第6節）。相手の使用可能な
        白石（下の六角）と黒石（右下の六角）を全て取り除き、
        出した石は袋へ戻る。ルビーで起こした場合はルビーだけが
        コツの足元へ戻る（第7節）。予約単位は対象外で、カゴの
        中の黒石も対象外。"""
        opp = state['players'][1 - idx]
        removed = opp['hex_white'] + opp['hex_black']
        self._to_bag(state, [WHITE] * opp['hex_white'])
        self._to_bag(state, [BLACK] * opp['hex_black'])
        opp['hex_white'] = 0
        opp['hex_black'] = 0
        if used_ruby:
            self._to_bag(state, [WHITE, BLACK])
            # ルビーはコツの足元へ（置き場に戻る）
        else:
            self._to_bag(state, [RED, WHITE, BLACK])
        state['stats']['shumatsu_uses'] += 1
        state['stats']['shumatsu_removed'] += removed

    # ---------- 自動フェイズ ----------
    def advance(self, state):
        """自動フェイズ（開始・ドロー）を1つ進めた新しい状態を返す。
        意思決定点（placement/ruby/action/over）では何もしない。"""
        if state['phase'] == 'start':
            return self._start_phase(state)
        if state['phase'] == 'draw':
            return self._draw_phase(state)
        return state

    def settle(self, state):
        """意思決定点か対戦終了まで自動フェイズを進める。"""
        while state['phase'] in ('start', 'draw'):
            state = self.advance(state)
        return state

    def _start_phase(self, state):
        s = copy.deepcopy(state)
        idx = s['current']
        p = s['players'][idx]
        # 自分の予約単位の解決（第5節）。予約盤に残る単位は赤を
        # 含むものだけである（即時解決の能力は単位として残らない）。
        if p['unit'] is not None:
            self._remove_unit(s, idx, scored=True)
            opp = s['players'][1 - idx]
            if opp['received'] >= self.config['win_score']:
                s['winner'] = idx
                s['win_reason'] = 'score'
                s['phase'] = 'over'
                return s
        s['phase'] = 'draw'
        return s

    def _draw_phase(self, state):
        s = copy.deepcopy(state)
        cfg = self.config
        idx = s['current']
        p = s['players'][idx]
        # 進行の判定と、待機から袋への追加補給（第4節）
        stage = stage_at_turn(cfg, s['turn'])
        while s['stage'] < stage:
            for color in COLORS:
                s['waiting'].remove(color)
            self._to_bag(s, [RED, WHITE, BLACK])
            s['sets_added'] += 1
            s['stage'] += 1
        # カゴが倒れる（配給の時。第5節）。配給が0個でも倒れる。
        if p['basket'] > 0:
            p['hex_black'] += p['basket']
            p['basket'] = 0
        # 配給（袋からのみ。不足時は足りる分だけ、持ち越しなし）
        need = draw_count(cfg, s['stage'])
        if len(s['bag']) < need:
            s['stats']['draw_shortfalls'] += 1
        for _ in range(min(need, len(s['bag']))):
            p['box'][s['bag'].pop()] += 1
        # カロンの敗北宣言（第1節）: 48ターン目のドローフェイズが
        # 終わった時点でフラグが立ち、労働者の勝利が確定する。
        # 開始フェイズで勝敗が決した場合はここへ来ない。
        if s['turn'] == cfg['concession_turn'] and idx == CHARON:
            s['winner'] = WORKER
            s['win_reason'] = 'concession'
            s['phase'] = 'over'
            return s
        # 設置フェイズ開始時点の控え（やり直し用）。フェイズを
        # 'placement' にしてから控えを取る（控え自体が設置フェイズ
        # 開始時点の状態であるため）。
        s['ability_used'] = False
        s['phase'] = 'placement'
        snapshot = copy.deepcopy(s)
        snapshot['placement_snapshot'] = None
        s['placement_snapshot'] = snapshot
        return s

    # ---------- 合法手 ----------
    def legal_moves(self, state):
        phase = state['phase']
        if phase == 'placement':
            return self._legal_placements(state)
        if phase == 'ruby':
            return self._legal_ruby_moves(state)
        if phase == 'action':
            return self._legal_actions(state)
        return []

    def _legal_placements(self, state):
        idx = state['current']
        p = state['players'][idx]
        box = p['box']
        moves = []
        seen = set()

        def add(move):
            key = tuple(sorted(move.items()))
            if key not in seen:
                seen.add(key)
                moves.append(move)

        cap = min(box[RED], self.config['red_place_cap'])
        if box[RED] >= 1:
            for r in sorted({1, cap}):
                add({'type': 'place_unit', 'R': r, 'W': 0, 'B': 0})
                if (self.ability_available(state, idx, 'kantsu')
                        and box[BLACK] >= 1):
                    for b in sorted({1, box[BLACK]}):
                        add({'type': 'place_unit', 'R': r, 'W': 0, 'B': b})
                if (self.ability_available(state, idx, 'jusou')
                        and box[WHITE] >= 1):
                    for w in sorted({1, box[WHITE]}):
                        add({'type': 'place_unit', 'R': r, 'W': w, 'B': 0})
            # 三色の配置は《終末の到来》（各色1つずつ、即時解決）
            if (self.ability_available(state, idx, 'shumatsu')
                    and box[WHITE] >= 1 and box[BLACK] >= 1):
                add({'type': 'place_unit', 'R': 1, 'W': 1, 'B': 1})
        if (self.ability_available(state, idx, 'kuro')
                and box[WHITE] >= 1 and box[BLACK] >= 1):
            for w, b in sorted({(1, 1), (box[WHITE], box[BLACK])}):
                add({'type': 'place_kuro', 'W': w, 'B': b})
        if box[WHITE] >= 1:
            for n in sorted({1, box[WHITE]}):
                add({'type': 'place_white', 'n': n})
        if box[BLACK] >= 1:
            for n in sorted({1, box[BLACK]}):
                add({'type': 'load_basket', 'n': n})
        if (self.config.get('black_alone_unit') and box[BLACK] >= 1):
            # K-004（裁定済み: 認めない）。デフォルトでは生成されない。
            add({'type': 'place_unit', 'R': 0, 'W': 0, 'B': box[BLACK]})
        if (self.config.get('white_alone_unit') and box[WHITE] >= 1):
            # K-004（裁定済み: 認めない）。デフォルトでは生成されない。
            add({'type': 'place_unit', 'R': 0, 'W': box[WHITE], 'B': 0})
        return moves

    def _legal_ruby_moves(self, state):
        idx = state['current']
        p = state['players'][idx]
        box = p['box']
        moves = [{'type': 'ruby_alone'}]
        if not state['ability_used']:
            if box[BLACK] >= 1:
                moves.append({'type': 'ruby_mix', 'W': 0, 'B': 1})
            if box[WHITE] >= 1:
                for w in sorted({1, box[WHITE]}):
                    moves.append({'type': 'ruby_mix', 'W': w, 'B': 0})
            if (box[WHITE] >= 1 and box[BLACK] >= 1
                    and self.ability_available(state, idx, 'shumatsu')):
                moves.append({'type': 'ruby_shumatsu'})
        return moves

    def _legal_actions(self, state):
        idx = state['current']
        p = state['players'][idx]
        opp = state['players'][1 - idx]
        moves = [{'type': 'none'}]
        unit = opp['unit']
        if unit is not None:
            # 白石で除去: 価格は下の六角の白石で払う（第3節・第5節）
            if p['hex_white'] >= 1 + unit[BLACK]:
                moves.append({'type': 'clear_white'})
            # 黒石で除去: 使用可能な黒石は、相手の単位が予約盤に
            # ある時にしか使えない（第3節）。ここでは対象の単位が
            # その条件そのものである。
            if p['hex_black'] >= 1 + unit[WHITE]:
                moves.append({'type': 'clear_black'})
            # 防御破壊: 同じ使用条件が適用される（第3節）
            if p['hex_black'] >= 1 and opp['hex_white'] >= 1:
                moves.append({'type': 'break_black'})
        return moves

    # ---------- 手の適用 ----------
    def apply(self, state, move):
        """手を適用した新しい状態を返す。入力の状態は変更しない。
        合法でない手には IllegalMove を送出する。"""
        phase = state['phase']
        if phase == 'placement':
            return self._apply_placement(state, move)
        if phase == 'ruby':
            return self._apply_ruby(state, move)
        if phase == 'action':
            return self._apply_action(state, move)
        raise IllegalMove('no move expected in phase %r' % (phase,))

    def skip_placement(self, state):
        """設置の強制パス（第5節）。木箱が空で置ける石が無い時だけ
        使える。強制パスは「石を出す」ことにだけかかり、出番その
        ものは無くならない。ルビーの周期なら追加配置へ進む。"""
        if state['phase'] != 'placement':
            raise IllegalMove('skip_placement outside placement phase')
        if self._legal_placements(state):
            raise IllegalMove('placement is possible; cannot pass')
        s = copy.deepcopy(state)
        s['stats']['forced_passes'] += 1
        s['phase'] = 'ruby' if self.is_ruby_turn(s) else 'action'
        return s

    def _apply_placement(self, state, move):
        s = copy.deepcopy(state)
        idx = s['current']
        p = s['players'][idx]
        box = p['box']
        kind = move.get('type')

        def take(color, n):
            if box[color] < n:
                raise IllegalMove('not enough %s in box' % color)
            box[color] -= n

        if kind == 'place_unit':
            r, w, b = move['R'], move['W'], move['B']
            if r == 0:
                # K-004（裁定済み: 認めない）: 黒単独・白単独の配置は
                # 設定でのみ有効で、デフォルトでは弾かれる
                black_alone = (self.config.get('black_alone_unit')
                               and w == 0 and b >= 1)
                white_alone = (self.config.get('white_alone_unit')
                               and b == 0 and w >= 1)
                if not (black_alone or white_alone):
                    raise IllegalMove('unit must contain red')
            if r > self.config['red_place_cap']:
                raise IllegalMove('red cap exceeded')
            if w > 0 and b > 0:
                # 三色の配置は《終末の到来》: 各色1つずつに正規化
                # され、超える分は木箱に残る（第3節）。即時解決。
                if r == 0:
                    raise IllegalMove('three-color placement needs red')
                if not self.ability_available(s, idx, 'shumatsu'):
                    raise IllegalMove('shumatsu not available')
                take(RED, 1)
                take(WHITE, 1)
                take(BLACK, 1)
                self._resolve_shumatsu(s, idx, used_ruby=False)
                s['ability_used'] = True
            else:
                if r > 0 and w > 0 and not self.ability_available(
                        s, idx, 'jusou'):
                    raise IllegalMove('jusou not available')
                if r > 0 and b > 0 and not self.ability_available(
                        s, idx, 'kantsu'):
                    raise IllegalMove('kantsu not available')
                take(RED, r)
                take(WHITE, w)
                take(BLACK, b)
                if p['unit'] is not None:
                    raise IllegalMove('unit already on reservation board')
                p['unit'] = {'R': r, 'W': w, 'B': b, 'ruby': False}
                # 混合は赤を含む単位でのみ能力の発動と数える
                # （K-004 の単独配置は能力ではない）
                s['ability_used'] = (r > 0 and (w > 0 or b > 0))
                s['stats']['placements'] += 1
        elif kind == 'place_kuro':
            w, b = move['W'], move['B']
            if not self.ability_available(s, idx, 'kuro'):
                raise IllegalMove('kuro no owari not available')
            if w < 1 or b < 1:
                raise IllegalMove('kuro no owari needs white and black')
            take(WHITE, w)
            take(BLACK, b)
            # 即時解決（第6節）: 合計-1 まで相手の黒石を取り除く。
            # 順番は相手の使用可能な黒石（右下の六角）から、
            # 次にカゴの中身。取り除いた石も出した石も袋へ戻る。
            opp = s['players'][1 - idx]
            capacity = w + b - 1
            removed = 0
            take_hex = min(capacity, opp['hex_black'])
            opp['hex_black'] -= take_hex
            self._to_bag(s, [BLACK] * take_hex)
            capacity -= take_hex
            removed += take_hex
            take_basket = min(capacity, opp['basket'])
            opp['basket'] -= take_basket
            self._to_bag(s, [BLACK] * take_basket)
            removed += take_basket
            self._to_bag(s, [WHITE] * w)
            self._to_bag(s, [BLACK] * b)
            s['ability_used'] = True
            s['stats']['kuro_uses'] += 1
            s['stats']['kuro_removed'] += removed
        elif kind == 'place_white':
            n = move['n']
            if n < 1:
                raise IllegalMove('place_white needs n >= 1')
            take(WHITE, n)
            p['hex_white'] += n
        elif kind == 'load_basket':
            n = move['n']
            if n < 1:
                raise IllegalMove('load_basket needs n >= 1')
            take(BLACK, n)
            p['basket'] += n
        else:
            raise IllegalMove('unknown placement move: %r' % (move,))
        s['phase'] = 'ruby' if self.is_ruby_turn(s) else 'action'
        return s

    def _apply_ruby(self, state, move):
        s = copy.deepcopy(state)
        idx = s['current']
        assert idx == CHARON
        p = s['players'][idx]
        box = p['box']
        kind = move.get('type')
        if s['rubies_at_feet'] < 1:
            raise IllegalMove('no ruby at Kotsu feet')
        s['stats']['ruby_uses'] += 1

        if kind == 'ruby_shumatsu':
            # 追加配置が《終末の到来》の形: 即時解決のため単位には
            # 統合されず、ルビーはコツの足元に戻る（第7節）。
            if s['ability_used']:
                raise IllegalMove('ability already used this turn')
            if not self.ability_available(s, idx, 'shumatsu'):
                raise IllegalMove('shumatsu not available')
            if box[WHITE] < 1 or box[BLACK] < 1:
                raise IllegalMove('ruby shumatsu needs white and black')
            box[WHITE] -= 1
            box[BLACK] -= 1
            self._resolve_shumatsu(s, idx, used_ruby=True)
            # ルビーは足元へ戻るため、足元の数は変わらない
        elif kind in ('ruby_alone', 'ruby_mix'):
            w = move.get('W', 0) if kind == 'ruby_mix' else 0
            b = move.get('B', 0) if kind == 'ruby_mix' else 0
            if w > 0 and b > 0:
                raise IllegalMove('ruby_mix takes one color only')
            if (w > 0 or b > 0) and s['ability_used']:
                # 能力の二重発動の禁止（第7節）
                raise IllegalMove('ability already used this turn')
            if box[WHITE] < w or box[BLACK] < b:
                raise IllegalMove('not enough stones for ruby_mix')
            box[WHITE] -= w
            box[BLACK] -= b
            s['rubies_at_feet'] -= 1
            if p['unit'] is not None:
                # 通常配置の単位へ統合（第7節）。除去価格は合算した
                # 構成で計算される（価格式は単位の内訳から決まる）。
                unit = p['unit']
                unit['R'] += 1
                unit['W'] += w
                unit['B'] += b
                unit['ruby'] = True
                s['stats']['ruby_merged'] += 1
            else:
                p['unit'] = {'R': 1, 'W': w, 'B': b, 'ruby': True}
                s['stats']['placements'] += 1
        else:
            raise IllegalMove('unknown ruby move: %r' % (move,))
        s['phase'] = 'action'
        return s

    def _apply_action(self, state, move):
        s = copy.deepcopy(state)
        idx = s['current']
        p = s['players'][idx]
        opp = s['players'][1 - idx]
        kind = move.get('type')
        if kind == 'clear_white':
            unit = opp['unit']
            if unit is None:
                raise IllegalMove('no opponent unit')
            cost = 1 + unit[BLACK]  # 確定式: 白石 1＋単位の中の黒石
            if p['hex_white'] < cost:
                raise IllegalMove('not enough white on hex')
            p['hex_white'] -= cost
            self._to_bag(s, [WHITE] * cost)  # 使った石は袋に戻る
            self._remove_unit(s, 1 - idx, scored=False)
        elif kind == 'clear_black':
            unit = opp['unit']
            if unit is None:
                raise IllegalMove('no opponent unit')
            cost = 1 + unit[WHITE]  # 確定式: 黒石 1＋単位の中の白石
            if p['hex_black'] < cost:
                raise IllegalMove('not enough usable black')
            p['hex_black'] -= cost
            self._to_bag(s, [BLACK] * cost)
            self._remove_unit(s, 1 - idx, scored=False)
        elif kind == 'break_black':
            # 防御破壊: 黒石の使用条件（相手の単位が予約盤にある
            # こと）が適用される（第3節）。
            if opp['unit'] is None:
                raise IllegalMove('black needs opponent unit on board')
            if p['hex_black'] < 1 or opp['hex_white'] < 1:
                raise IllegalMove('cannot break')
            p['hex_black'] -= 1
            opp['hex_white'] -= 1
            self._to_bag(s, [BLACK, WHITE])
        elif kind == 'none':
            pass
        else:
            raise IllegalMove('unknown action move: %r' % (move,))
        # 出番の終了
        s['turn'] += 1
        s['current'] = 1 - idx
        s['phase'] = 'start'
        s['placement_snapshot'] = None
        s['ability_used'] = False
        return s

    # ---------- やり直し ----------
    def undo_placement(self, state):
        """設置フェイズ開始時点まで巻き戻した状態を返す（第5節）。
        石の移動も即時解決の能力の処理も含めて全て戻る。"""
        snapshot = state.get('placement_snapshot')
        if snapshot is None:
            raise IllegalMove('no placement snapshot')
        s = copy.deepcopy(snapshot)
        # 巻き戻した先でも、再度やり直せるよう控えを保持する
        s['placement_snapshot'] = copy.deepcopy(snapshot)
        return s

    # ---------- 整合性 ----------
    def check_integrity(self, state):
        """石の総数と所在の整合性を検査し、問題の文字列のリストを
        返す（空なら正常）。待機を含めた全量は常に16個相当
        （初期袋の総数7＋待機9）で、盤・木箱・袋に出ている総数は
        「7＋3×追加セット数」と一致しなければならない（第4節）。"""
        errors = []
        cfg = self.config
        exp = expected_in_play(cfg, state['sets_added'])
        counts = {RED: 0, WHITE: 0, BLACK: 0}
        counts[RED] += state['bag'].count(RED)
        counts[WHITE] += state['bag'].count(WHITE)
        counts[BLACK] += state['bag'].count(BLACK)
        for p in state['players']:
            for color in COLORS:
                counts[color] += p['box'][color]
                if p['box'][color] < 0:
                    errors.append('negative box count')
            counts[WHITE] += p['hex_white']
            counts[BLACK] += p['hex_black']
            counts[BLACK] += p['basket']
            counts[RED] += p['received']
            if min(p['hex_white'], p['hex_black'], p['basket'],
                   p['received']) < 0:
                errors.append('negative hex/basket/received count')
            unit = p['unit']
            if unit is not None:
                # ルビーは通常の赤石6個の外にある7番目の赤石として
                # 別に数える（第7節）ため、単位の赤から差し引く
                counts[RED] += unit['R'] - (1 if unit['ruby'] else 0)
                counts[WHITE] += unit['W']
                counts[BLACK] += unit['B']
                if (unit['R'] == 0 and not cfg.get('black_alone_unit')
                        and not cfg.get('white_alone_unit')):
                    errors.append('unit without red on board')
        # 得点として左下の六角に置かれた赤石（received）の中には、
        # 得点になったルビーも通常の赤石と合算されて残っている。
        # ルビーは通常の赤石の数には含めない（第1節・第7節）。
        counts[RED] -= state['rubies_scored']
        for color in COLORS:
            if counts[color] != exp[color]:
                errors.append(
                    'in-play %s count %d != expected %d'
                    % (color, counts[color], exp[color]))
        total_in_play = sum(counts.values())
        if total_in_play != exp['total']:
            errors.append('in-play total %d != expected %d'
                          % (total_in_play, exp['total']))
        waiting_expected = 3 * cfg['waiting_sets'] - 3 * state['sets_added']
        if len(state['waiting']) != waiting_expected:
            errors.append('waiting %d != expected %d'
                          % (len(state['waiting']), waiting_expected))
        deployed = 0
        for p in state['players']:
            if p['unit'] is not None and p['unit']['ruby']:
                deployed += 1
        if (state['rubies_at_feet'] + deployed + state['rubies_scored']
                != cfg['ruby_count']):
            errors.append('ruby conservation broken: feet=%d deployed=%d '
                          'scored=%d' % (state['rubies_at_feet'], deployed,
                                         state['rubies_scored']))
        return errors

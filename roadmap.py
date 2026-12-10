#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
『刻響盤』ロードマップの骨格（画面を持たないデータと進行処理）

正本: ~/workspace/user/刻響盤-ver2.26-2026-12-07.txt
計画書: ~/workspace/user/刻響盤-開発計画書-2026-12-07.txt 第2節(5)
裁定管理: ~/workspace/user/刻響盤-裁定管理-2026-12-07.md

計画書 第2節(5): ロードマップは「周回をまたぐ情報（解放済みの
能力、進んだマス）だけを別に保存する」。対戦の状態とは分離し、
このモジュールは次だけを持つ。

  - 地図の定義（データ駆動）: マス（種類・能力との対応・段階）と
    道のつながり（分岐と合流を含む）を、宣言的な並びから組む。
  - 保存データ: 現在位置と、解放済みの強化段階だけ。
  - 進行処理: 対戦に勝つたびに1マス進む。進んだ先のマスの効果
    （強化の解放など）は保存データへ反映する。
  - エンジンとの接続: 保存データの強化段階を、Engine の
    enhancements 引数（設定表の上書き）へ渡す形に変換する。

裁定との関係:
  - K-002（裁定済み）: 秘密のマスは「枠」としてデータ駆動で持ち、
    設定 include_secret で丸ごと外せる（外しても地図は壊れない）。
    中身（種明かし）はこの骨格では持たない。
  - K-001（回答待ち・裁定案を既定として製作）: 強化はプレイヤー
    （労働者）側だけに効く。設定 enhance_players で対象を切り替え
    られる。カロン側の変化は「条件が変わる対戦マス」が担う想定で、
    マスには charon_config の置き場だけを用意した（中身は後続の層）。
  - K-003（回答待ち・裁定案を既定として製作）: 能力ごとに1本の道
    （計4本）、各道にその能力の強化マス2個（計8個）。道は途中で
    枝分かれし、最後に1か所（合流点）へ集まる。秘密のマスは
    合流点の先に1個。
  - K-005（未提出・裁定案で製作）: 分岐では進む先をプレイヤーが
    選ぶ。advance() は行き先を指定する形にした。
  - K-006（未提出・裁定案で製作）: 合流点はハブを兼ね、合流点から
    別の道の入口へ進める。秘密のマスは、8段階全ての強化を解放した
    後に合流点から行ける（設定 secret_requires_all で切替可能）。

マスの種類:
  start           出発点（初期位置）
  battle          通常の対戦マス
  enhance         強化マス（ability と stage を持つ）
  talk            コツと話すマス
  charon_variant  カロンの条件が変わる対戦マス（charon_config 置き場）
  gather          合流点（全ての道が集まり、別の道と秘密への入口）
  secret          秘密のマス（枠のみ。中身は持たない）
"""

import copy
import json

from config import WORKER, CHARON, DEFAULT_CONFIG

START = 'start'
GATHER = 'gather'
SECRET = 'secret'

# 道を持つ能力（設定表の abilities と同じ4つ）
ABILITIES = ('kantsu', 'jusou', 'kuro', 'shumatsu')

ROADMAP_DEFAULTS = {
    # K-002（裁定済み）: 秘密のマスの枠は、用意と削除の両方が可能。
    'include_secret': True,
    # K-001（裁定案）: 強化が効くプレイヤー。既定は労働者だけ。
    'enhance_players': (WORKER,),
    # K-006（裁定案）: 秘密のマスは全強化の解放後に開く。
    'secret_requires_all': True,
}

# 1本の道の並び（K-003 の裁定案）。'branch' は2つの並行マスに
# 分かれて、次のマスで合流する。強化マスは各道に2個（段階1と2）。
PATH_LAYOUT = (
    ('battle', {}),
    ('enhance', {'stage': 1}),
    ('battle', {}),
    ('branch', (('talk', {}), ('charon_variant', {}))),
    ('enhance', {'stage': 2}),
    ('battle', {}),
)


def _merge_defaults(override):
    cfg = dict(ROADMAP_DEFAULTS)
    if override:
        cfg.update(override)
    return cfg


def build_map(override=None):
    """地図を組んで返す。{'config': 設定, 'nodes': {id: マス}}。
    マスは {'id', 'kind', 'ability', 'stage', 'next', 'charon_config'}
    の dict。並びは PATH_LAYOUT と ABILITIES から決定的に組むので、
    構造を変える時はこの2つを直す。"""
    cfg = _merge_defaults(override)
    nodes = {}

    def add(node_id, kind, ability=None, stage=None):
        nodes[node_id] = {
            'id': node_id, 'kind': kind, 'ability': ability,
            'stage': stage, 'next': [], 'charon_config': None,
        }

    add(START, 'start')
    add(GATHER, 'gather')
    entries = []
    for ability in ABILITIES:
        # 道のマスを順に作り、分岐は並行マスの組として作る。
        # frontier は「次のマスへつながる末端」のリスト。
        seq = []  # (node_id のリスト) を並び順に並べたもの
        counter = 0
        for kind, extra in PATH_LAYOUT:
            counter += 1
            if kind == 'branch':
                group = []
                for sub_kind, _sub_extra in extra:
                    nid = '%s_%d%s' % (ability, counter,
                                       chr(ord('a') + len(group)))
                    add(nid, sub_kind, ability=ability)
                    group.append(nid)
                seq.append(group)
            else:
                nid = '%s_%d' % (ability, counter)
                add(nid, kind, ability=ability,
                    stage=extra.get('stage'))
                seq.append([nid])
        # つながりを張る: 前の組の全マスから次の組の全マスへ。
        for prev_group, next_group in zip(seq, seq[1:]):
            for nid in prev_group:
                nodes[nid]['next'] = list(next_group)
        # 道の最後は合流点へ。
        for nid in seq[-1]:
            nodes[nid]['next'] = [GATHER]
        entries.append(seq[0][0])
    # 出発点と合流点から、各道の入口へ進める（合流点がハブを兼ねる。
    # K-006 の裁定案）。
    nodes[START]['next'] = list(entries)
    nodes[GATHER]['next'] = list(entries)
    if cfg['include_secret']:
        add(SECRET, 'secret')
        nodes[GATHER]['next'].append(SECRET)
    return {'config': cfg, 'nodes': nodes}


# ---------- 保存データ ----------

def new_save():
    """周回をまたぐ保存データ。対戦の状態とは分離し、現在位置と
    解放済みの強化段階（と秘密への到達）だけを持つ。"""
    return {
        'version': 1,
        'position': START,
        'enhancements': {},   # ability -> 解放済みの段階（0は持たない）
        'secret_reached': False,
    }


def save_to_json(save):
    return json.dumps(save, ensure_ascii=False, sort_keys=True)


def save_from_json(text):
    save = json.loads(text)
    if save.get('version') != 1:
        raise ValueError('unsupported save version: %r'
                         % (save.get('version'),))
    for key in ('position', 'enhancements', 'secret_reached'):
        if key not in save:
            raise ValueError('save is missing key: %s' % key)
    return save


def save_to_file(save, path):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(save_to_json(save))


def load_from_file(path):
    with open(path, encoding='utf-8') as f:
        return save_from_json(f.read())


# ---------- 進行処理 ----------

def max_stage(roadmap, ability):
    """地図の中でその能力の強化マスが持つ最大の段階。"""
    stages = [n['stage'] for n in roadmap['nodes'].values()
              if n['kind'] == 'enhance' and n['ability'] == ability]
    return max(stages) if stages else 0


def all_enhanced(roadmap, save):
    """8段階全ての強化を解放済みかどうか。"""
    return all(save['enhancements'].get(ab, 0) >= max_stage(roadmap, ab)
               for ab in ABILITIES)


def choices(roadmap, save):
    """現在位置から次に進めるマスの id のリスト。
    秘密のマスは、設定 secret_requires_all の間は全強化の解放後
    でないと候補に出ない（K-006 の裁定案）。"""
    node = roadmap['nodes'][save['position']]
    opts = list(node['next'])
    if (SECRET in opts and roadmap['config']['secret_requires_all']
            and not all_enhanced(roadmap, save)):
        opts.remove(SECRET)
    return opts


def advance(roadmap, save, next_id=None):
    """対戦に勝った時の進行: 1マス進んだ新しい保存データを返す
    （入力は変更しない）。行き先が複数ある時は next_id で指定する
    （分岐ではプレイヤーが選ぶ。K-005 の裁定案）。
    進んだ先が強化マスなら、その段階まで解放済みとして記録する。"""
    opts = choices(roadmap, save)
    if next_id is None:
        if len(opts) != 1:
            raise ValueError('destination must be chosen from %r'
                             % (opts,))
        next_id = opts[0]
    if next_id not in opts:
        raise ValueError('cannot advance from %s to %s'
                         % (save['position'], next_id))
    new = copy.deepcopy(save)
    new['position'] = next_id
    node = roadmap['nodes'][next_id]
    if node['kind'] == 'enhance':
        ability = node['ability']
        if node['stage'] > new['enhancements'].get(ability, 0):
            new['enhancements'][ability] = node['stage']
    if next_id == SECRET:
        new['secret_reached'] = True
    return new


def on_battle_result(roadmap, save, winner):
    """対戦の結果を受けた進行。労働者が勝った時だけ1マス進む
    （進み方は対戦に勝つたびに1マス。K-003 の裁定案）。
    行き先の選択が必要な場合は advance を直接呼ぶこと。"""
    if winner != WORKER:
        return save
    return advance(roadmap, save)


# ---------- エンジンとの接続 ----------

def engine_enhancements(roadmap, save):
    """保存データの強化段階を、Engine の enhancements 引数の形
    （{player: {ability: level}}）に変換する。設定表の abilities の
    列への上書きとして、エンジン側の解放進行を早める。
    対象プレイヤーは設定 enhance_players（K-001 の裁定案では
    労働者だけ）に従う。"""
    levels = {ab: lv for ab, lv in save['enhancements'].items() if lv > 0}
    return {p: dict(levels) for p in roadmap['config']['enhance_players']}


def battle_setup(roadmap, save):
    """次の対戦の前提を返す。enhancements は Engine へそのまま
    渡せる。charon_config は現在位置のマスが持つ置き場（「条件が
    変わる対戦マス」の中身は後続の層で決めるため、骨格では
    そのまま返すだけ）。"""
    node = roadmap['nodes'][save['position']]
    return {
        'enhancements': engine_enhancements(roadmap, save),
        'charon_config': node['charon_config'],
        'node': node['id'],
        'kind': node['kind'],
    }


# ---------- 地図の検査 ----------

def validate_map(roadmap):
    """地図の構造の不整合を文字列のリストで返す（空なら正常）。
    つながりの実在、到達可能性、強化マスの数と段階、設定表の
    能力の段階列との整合を検査する。"""
    errors = []
    nodes = roadmap['nodes']
    cfg = roadmap['config']
    if START not in nodes:
        errors.append('start node missing')
        return errors
    if GATHER not in nodes:
        errors.append('gather node missing')
    if cfg['include_secret'] and SECRET not in nodes:
        errors.append('secret node missing though include_secret')
    if not cfg['include_secret'] and SECRET in nodes:
        errors.append('secret node present though not include_secret')
    for nid, node in nodes.items():
        for nxt in node['next']:
            if nxt not in nodes:
                errors.append('%s points to missing node %s' % (nid, nxt))
    # 出発点から全マスへ到達できること（秘密の開き方は進行上の
    # 条件であり、構造としては到達可能でなければならない）
    seen = set()
    stack = [START]
    while stack:
        cur = stack.pop()
        if cur in seen or cur not in nodes:
            continue
        seen.add(cur)
        stack.extend(nodes[cur]['next'])
    for nid in nodes:
        if nid not in seen:
            errors.append('node %s unreachable from start' % nid)
    # 秘密以外の全マスから合流点へ到達できること（道が集まる形）
    reverse = {nid: [] for nid in nodes}
    for nid, node in nodes.items():
        for nxt in node['next']:
            if nxt in reverse:
                reverse[nxt].append(nid)
    can_gather = set()
    stack = [GATHER]
    while stack:
        cur = stack.pop()
        if cur in can_gather:
            continue
        can_gather.add(cur)
        stack.extend(reverse.get(cur, []))
    for nid in nodes:
        if nid != SECRET and nid not in can_gather:
            errors.append('node %s cannot reach gather' % nid)
    # 強化マス: 能力ごとに段階1・2の2個、合計8個（K-003 の裁定案）
    total = 0
    for ability in ABILITIES:
        stages = sorted(n['stage'] for n in nodes.values()
                        if n['kind'] == 'enhance'
                        and n['ability'] == ability)
        total += len(stages)
        if stages != [1, 2]:
            errors.append('enhance stages for %s are %r' % (ability,
                                                             stages))
        # 設定表の段階列に収まること（レベル2までしか無い能力に
        # 段階3のマスを置かない）
        levels = DEFAULT_CONFIG['abilities'][ability]
        if stages and max(stages) > len(levels) - 1:
            errors.append('enhance stage for %s exceeds config levels'
                          % ability)
    if total != 8:
        errors.append('enhance squares total %d != 8' % total)
    # 分岐と合流: 2つ以上の行き先を持つマスと、2つ以上の入り方を
    # 持つマスが、それぞれ存在すること
    if not any(len(n['next']) >= 2 for n in nodes.values()):
        errors.append('no branching node')
    indegree = {nid: 0 for nid in nodes}
    for node in nodes.values():
        for nxt in node['next']:
            indegree[nxt] += 1
    if not any(d >= 2 for d in indegree.values()):
        errors.append('no converging node')
    return errors

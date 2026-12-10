#!/usr/bin/env python3
# 会話の中で『千響札×迷宮』を遊ぶためのチャット対戦ドライバ。
#
# 使い方:
#   python3 chat_game.py new              新規対局 (CPU の1手目まで進む)
#   python3 chat_game.py board            現在の盤面を表示
#   python3 chat_game.py options <駒>     ユーザー側の駒の合法手を番号つきで表示
#   python3 chat_game.py play <駒> <番号> その手を実行し、CPU の手番まで進める
#
# <駒> は駒名 (縦走 / 爆壁 / 強 など) または座標 (行,列 例: 3,4) で指定する。
#
# 条件: 6v6、7x7。編成は「一括」設定 (両軍とも《先壁》を《爆壁》に
# 置き換えた編成: 強打・八方・縦走・横走・双壁・爆壁)。
# CPU (side 0) が先手、ユーザー (side 1) が後手。
# CPU は maze_cpu18 の AntiStallVentHuntSealV31 (fb6)。
# 手番終了時の処理順序は run_points_7x7_v34seal.py の play_game と
# 同じ: 反則 (全呼吸点の消滅) → 通常勝敗 → 分断 (分類一) → 封殺
# (分類三) → 決着しなかった場合のみ硬直解消 (apply_release)。
# 状態は chat_game_state.json に保存する (CPU の内部状態も含む)。
import sys, os, json, random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maze_engine5 import (legal_actions, apply_action, winner, new_state,
                          separation_result, blockade_result, apply_release,
                          piece_name, mk_piece, NICK, NICK1, NB, LONG2,
                          COR, BAK, CHO, KNIGHT_OFFS, _bak_bits, synth_mid)
from maze_engine2 import VENT_CELLS, VENT_SET, _edge_bit
from maze_cpu18 import AntiStallVentHuntSealV31
from maze_forbid5 import self_destruct_flags, has_safe_alternative

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'chat_game_state.json')
SEED_START = 20261210   # 初期配置の固定シード
SEED_RNG = 20261211     # 手番ごとの乱数 (ply と合わせて使う)
CPU = 0
USER = 1
SIDE_JP = {0: '相（CPU）', 1: 'ユ（あなた）'}

_BIT2EDGE = {}
for _a in range(49):
    for _b, _bit in NB[_a]:
        if _a < _b:
            _BIT2EDGE[_bit] = (_a, _b)


# ---------------- 座標・表示の基本 ----------------

def coord(cell):
    r, c = divmod(cell, 7)
    return f'({r + 1},{c + 1})'


def edge_desc(bit):
    a, b = _BIT2EDGE[bit]
    if b == a + 1:
        return f'{coord(a)}の右'
    return f'{coord(a)}の下'


def walls_desc(bits):
    edges = sorted(_BIT2EDGE[bit] for bit in _bits_list(bits))
    return 'と'.join(edge_desc(_edge_bit(min(a, b), max(a, b)))
                     for a, b in edges)


def _bits_list(bits):
    out = []
    m = bits
    while m:
        low = m & -m
        out.append(low)
        m ^= low
    return out


def piece_label_on_board(p):
    return ('ユ' if p[0] == USER else '相') + NICK1[p[1]]


# ---------------- 手の説明 ----------------

def _crossed_bits(walls, src, dest):
    """src から dest への移動で横切る辺のビット (直線のみ)。"""
    if src == dest:
        return 0
    dr = abs(src // 7 - dest // 7)
    dc = abs(src % 7 - dest % 7)
    if dr + dc == 1:
        return _edge_bit(min(src, dest), max(src, dest))
    for _mid, b1, b2, d2, _ax in LONG2[src]:
        if d2 == dest:
            return b1 | b2
    return 0


def describe_action(state, side, action, captured, gone):
    """action を state で打った結果を日本語で説明する。
    captured / gone は apply_action の戻り値。"""
    pieces, walls, _vents, _t0, _t1, _turn = state
    src, dest, disp, pre, wb = action
    p = pieces[src]
    name = piece_name(p)
    clauses = []
    if pre:
        clauses.append(f'移動前に壁を{walls_desc(pre)}に置き')
    destroyed = _bak_bits(walls, p, src, dest, disp)
    if disp == -2:  # 合成
        rname = piece_name(pieces[dest])
        mid = synth_mid(src, dest)
        if mid is not None:
            clauses.append(
                f'{name}が{coord(src)}から{coord(mid)}へ進み、'
                f'{coord(dest)}の{rname}に「{NICK1[p[1]]}」を与えた（合成）')
        else:
            clauses.append(
                f'{name}が{coord(dest)}の{rname}に'
                f'「{NICK1[p[1]]}」を与えた（合成）')
    elif disp >= 0:  # ずらし
        opp, t = divmod(disp, 49)
        oname = piece_name(pieces[opp])
        if abs(src // 7 - opp // 7) + abs(src % 7 - opp % 7) == 2:
            mid = synth_mid(src, opp)
            clauses.append(
                f'{name}が{coord(src)}から{coord(mid)}へ進んで接敵し、'
                f'{oname}を{coord(opp)}から{coord(t)}へずらして'
                f'{coord(opp)}へ入った')
        elif destroyed:
            clauses.append(
                f'{name}が壁を破壊して{coord(opp)}へ入り、'
                f'{oname}を{coord(t)}へずらした')
        else:
            clauses.append(
                f'{name}が{oname}を{coord(opp)}から{coord(t)}へずらし、'
                f'{coord(opp)}へ入った')
    elif dest == src:
        clauses.append(f'{name}は{coord(src)}に留まった')
    else:
        sr, sc = divmod(src, 7)
        tr, tc = divmod(dest, 7)
        if destroyed:
            clauses.append(
                f'{name}が{coord(src)}から壁を破壊して{coord(dest)}へ進んだ')
        elif (tr - sr, tc - sc) in KNIGHT_OFFS:
            clauses.append(
                f'{name}が{coord(src)}からナイトの動きで{coord(dest)}へ跳んだ')
        elif (p[2] >> CHO) & 1 and (_crossed_bits(walls, src, dest) & walls):
            clauses.append(
                f'{name}が{coord(src)}から壁を跳び越えて{coord(dest)}へ移動した')
        else:
            clauses.append(f'{name}が{coord(src)}から{coord(dest)}へ移動した')
    if wb:
        clauses.append(f'壁を{walls_desc(wb)}に置いた')
    text = '、'.join(clauses) + '。'
    for cell, cp in captured:
        if cp[0] != side:
            text += f'相手の{piece_name(cp)}（{coord(cell)}）が取り除かれた。'
        else:
            text += f'自分の{piece_name(cp)}（{coord(cell)}）が取り除かれた。'
    for v in gone:
        text += f'呼吸点{coord(v)}が消滅した。'
    return text


# ---------------- 盤面表示 ----------------

def render_board(st):
    pieces, walls, vents, t0, t1, turn = st
    out = []
    out.append(f'得点: 相（CPU） {t0} - {t1} ユ（あなた）')
    vent_txt = ' '.join(
        f'{coord(v)}{"○" if (vents >> v) & 1 else "×"}' for v in VENT_CELLS)
    out.append(f'呼吸点: {vent_txt}')
    out.append('　　１　２　３　４　５　６　７')
    for r in range(7):
        row = f'{r + 1} '
        hline = '　'
        for c in range(7):
            cell = r * 7 + c
            p = pieces.get(cell)
            if p is not None:
                row += piece_label_on_board(p)
            elif cell in VENT_SET:
                row += '○・' if (vents >> cell) & 1 else '×・'
            else:
                row += '・・'
            if c < 6:
                bit = _edge_bit(cell, cell + 1)
                row += '┃' if walls & bit else '　'
            if r < 6:
                bit = _edge_bit(cell, cell + 7)
                hline += '━━' if walls & bit else '　　'
                if c < 6:
                    hline += '━' if walls & bit else '　'
        out.append(row)
        if r < 6:
            out.append(hline)
    for side in (USER, CPU):
        items = [f'{piece_name(p)}{coord(cell)}'
                 for cell, p in sorted(pieces.items()) if p[0] == side]
        out.append(f'{SIDE_JP[side]}の駒: ' + '、'.join(items))
    return '\n'.join(out)


# ---------------- 状態の保存・復元 ----------------

def state_to_json(st):
    pieces, walls, vents, t0, t1, turn = st
    return {'pieces': {str(c): list(p) for c, p in pieces.items()},
            'walls': walls, 'vents': vents, 't0': t0, 't1': t1,
            'turn': turn}


def state_from_json(d):
    pieces = {int(c): tuple(p) for c, p in d['pieces'].items()}
    return (pieces, d['walls'], d['vents'], d['t0'], d['t1'], d['turn'])


def cpu_to_json(cpu):
    return {'limit': cpu.limit,
            'last_key': list(cpu.last_key) if cpu.last_key is not None else None,
            'quiet': cpu.quiet,
            'focus_base': cpu.focus_base,
            'hunt': cpu.hunt,
            'prev_line': cpu.prev_line,
            'seal': cpu.seal,
            'prev_pos': ([list(x) for x in cpu.prev_pos]
                         if cpu.prev_pos is not None else None)}


def cpu_from_json(d):
    cpu = AntiStallVentHuntSealV31()
    if d is None:
        return cpu
    cpu.limit = d['limit']
    cpu.last_key = tuple(d['last_key']) if d['last_key'] is not None else None
    cpu.quiet = d['quiet']
    cpu.focus_base = d['focus_base']
    cpu.hunt = d['hunt']
    cpu.prev_line = d['prev_line']
    cpu.seal = d['seal']
    cpu.prev_pos = (frozenset(tuple(x) for x in d['prev_pos'])
                    if d['prev_pos'] is not None else None)
    return cpu


def save_data(data):
    tmp = STATE_PATH + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, STATE_PATH)


def load_data():
    if not os.path.exists(STATE_PATH):
        return None
    with open(STATE_PATH) as f:
        return json.load(f)


def state_sig(st):
    pieces, walls, vents, _t0, _t1, turn = st
    return [sorted((c, list(p)) for c, p in pieces.items()), walls, vents, turn]


# ---------------- 手番の処理 (play_game と同じ順序) ----------------

def end_of_turn(st, mover):
    """手番終了時の判定。戻り値: (state, result or None, released)
    result は dict(winner, text)。"""
    if st[2] == 0:
        return st, {'winner': 1 - mover,
                    'text': f'{SIDE_JP[mover]}の反則負け'
                            f'（全ての呼吸点を消滅させた）'}, False
    w = winner(st[0], st[3], st[4], mover)
    if w is not None:
        taken = (st[3], st[4])
        if taken[w] >= 4:
            why = '相手の駒を4つ取った'
        else:
            why = '相手の駒を全て無くした'
        return st, {'winner': w,
                    'text': f'{SIDE_JP[w]}の勝ち（通常勝敗: {why}）'}, False
    sep = separation_result(st, mover)
    if sep is not None:
        if sep[1] == 'blockade':
            return st, {'winner': sep[0],
                        'text': f'{SIDE_JP[sep[0]]}の封殺勝ち'
                                f'（分断: 駒数に差がある）'}, False
        return st, {'winner': sep[0],
                    'text': f'{SIDE_JP[1 - sep[0]]}の反則負け'
                            f'（同数で区画を閉じた = 逃亡扱い）'}, False
    blk = blockade_result(st)
    if blk is not None:
        return st, {'winner': blk[0],
                    'text': f'{SIDE_JP[blk[0]]}の封殺勝ち'
                            f'（片方だけが混合の区画で条件を満たした）'}, False
    st2, rel = apply_release(st)
    return st2, None, rel


def do_cpu_turn(data):
    """CPU の手番を実行する。戻り値: (手の説明, 判定テキストのリスト)"""
    st = state_from_json(data['state'])
    acts = legal_actions(st, CPU)
    if not acts:
        data['over'] = True
        data['result'] = (f'{SIDE_JP[USER]}の勝ち'
                          f'（相（CPU）に合法手がなかった）')
        return None, [data['result']]
    cpu = cpu_from_json(data.get('cpu'))
    rng = random.Random(SEED_RNG * 1000003 + data['ply'])
    a = cpu(st, CPU, rng)
    if a not in acts:
        safe = legal_actions(st, CPU, exclude_foul=True)
        a = safe[0] if safe else acts[0]
    data['cpu'] = cpu_to_json(cpu)
    nst, cap, gone = apply_action(st, CPU, a)
    desc = describe_action(st, CPU, a, cap, gone)
    data['ply'] += 1
    notes = []
    nst, result, rel = end_of_turn(nst, CPU)
    if rel:
        notes.append('硬直解消が発動し、線通路の壁が全て取り除かれた。')
    data['state'] = state_to_json(nst)
    if result is not None:
        data['over'] = True
        data['result'] = result['text']
        notes.append('終局: ' + result['text'])
    elif not legal_actions(nst, USER):
        data['over'] = True
        data['result'] = (f'{SIDE_JP[CPU]}の勝ち'
                          f'（ユ（あなた）に合法手がなかった）')
        notes.append('終局: ' + data['result'])
    return desc, notes


# ---------------- 駒の指定 ----------------

def resolve_piece(st, arg):
    """ユーザー側の駒を名前または座標で探す。戻り値: (cell or None, 候補リスト)"""
    pieces = st[0]
    arg = arg.strip().replace('（', '(').replace('）', ')').replace(' ', '')
    coord_arg = None
    if ',' in arg:
        try:
            rr, cc = arg.strip('()').split(',')
            coord_arg = (int(rr) - 1) * 7 + (int(cc) - 1)
        except ValueError:
            coord_arg = None
    cands = []
    for cell, p in pieces.items():
        if p[0] != USER:
            continue
        if coord_arg is not None:
            if cell == coord_arg:
                cands.append(cell)
            continue
        if arg in (piece_name(p), NICK[p[1]], NICK1[p[1]]):
            cands.append(cell)
    return cands


def user_piece_list_text(st):
    items = [f'{piece_name(p)}{coord(cell)}'
             for cell, p in sorted(st[0].items()) if p[0] == USER]
    return 'あなたの駒: ' + '、'.join(items)


# ---------------- コマンド ----------------

def cmd_new(seed=None):
    if seed is None:
        seed = random.SystemRandom().randrange(1, 10 ** 9)
    rng0 = random.Random(seed)
    st = new_state(rng0)
    # 一括設定: 両軍とも《先壁》を《爆壁》に置き換える
    pieces = {c: (mk_piece(p[0], BAK) if p[1] == COR else p)
              for c, p in st[0].items()}
    st = (pieces, st[1], st[2], st[3], st[4], st[5])
    data = {'state': state_to_json(st), 'cpu': cpu_to_json(
        AntiStallVentHuntSealV31()), 'ply': 0, 'over': False,
        'result': None, 'last_options': None, 'history': [], 'seed': seed}
    desc, notes = do_cpu_turn(data)
    data['history'].append('相（CPU）: ' + (desc or ''))
    save_data(data)
    out = ['新規対局を開始しました。編成は両軍とも「一括」'
           '（先壁を爆壁に置き換え）です。相（CPU）が先手です。'
           f'（シード: {seed}）']
    if desc:
        out.append(f'相（CPU）の手: {desc}')
    out.extend(notes)
    out.append('')
    out.append(render_board(state_from_json(data['state'])))
    if not data['over']:
        out.append('あなたの手番です。options <駒名> で合法手を表示し、'
                   'play <駒名> <番号> で指してください。')
    return '\n'.join(out)


def cmd_board():
    data = load_data()
    if data is None:
        return '対局がありません。new で開始してください。'
    st = state_from_json(data['state'])
    out = []
    if data.get('history'):
        out.append('直近の手: ' + data['history'][-1])
    out.append(render_board(st))
    if data['over']:
        out.append('終局: ' + data['result'])
    else:
        out.append('あなたの手番です。')
    return '\n'.join(out)


def _options_for(st, src):
    acts = [a for a in legal_actions(st, USER) if a[0] == src]

    def key(a):
        _s, dest, disp, pre, wb = a
        typ = 0 if disp == -1 else (1 if disp == -2 else 2)
        return (dest, typ, disp, bin(pre | wb).count('1'), pre, wb)

    return sorted(acts, key=key)


def cmd_options(arg):
    data = load_data()
    if data is None:
        return '対局がありません。new で開始してください。'
    if data['over']:
        return 'この対局は終了しています。new で新しい対局を始めてください。'
    st = state_from_json(data['state'])
    cands = resolve_piece(st, arg)
    if not cands:
        return (f'「{arg}」に当たるあなたの駒が見つかりません。\n'
                + user_piece_list_text(st))
    if len(cands) > 1:
        names = '、'.join(f'{piece_name(st[0][c])}{coord(c)}' for c in cands)
        return f'候補が複数あります。座標で指定してください: {names}'
    src = cands[0]
    p = st[0][src]
    acts = _options_for(st, src)
    data['last_options'] = {'src': src, 'sig': state_sig(st),
                            'actions': [list(a) for a in acts]}
    save_data(data)
    out = [f'{piece_name(p)}{coord(src)} の合法手（{len(acts)}件）:']
    for i, a in enumerate(acts, 1):
        nst, cap, gone = apply_action(st, USER, a)
        desc = describe_action(st, USER, a, cap, gone)
        if nst[2] == 0:
            desc += '※この手を打つと全ての呼吸点が消滅し、反則負けになります'
        out.append(f'{i}. {desc}')
    return '\n'.join(out)


def cmd_play(arg_piece, arg_num):
    data = load_data()
    if data is None:
        return '対局がありません。new で開始してください。'
    if data['over']:
        return 'この対局は終了しています。new で新しい対局を始めてください。'
    st = state_from_json(data['state'])
    cands = resolve_piece(st, arg_piece)
    if not cands:
        return (f'「{arg_piece}」に当たるあなたの駒が見つかりません。\n'
                + user_piece_list_text(st))
    if len(cands) > 1:
        names = '、'.join(f'{piece_name(st[0][c])}{coord(c)}' for c in cands)
        return f'候補が複数あります。座標で指定してください: {names}'
    src = cands[0]
    try:
        num = int(arg_num)
    except ValueError:
        return f'番号は整数で指定してください: {arg_num}'
    lo = data.get('last_options')
    if lo and lo['src'] == src and lo['sig'] == state_sig(st):
        acts = [tuple(a) for a in lo['actions']]
    else:
        acts = _options_for(st, src)
    if not (1 <= num <= len(acts)):
        return (f'番号 {num} は範囲外です（{piece_name(st[0][src])} の合法手は'
                f' {len(acts)} 件）。options で確認してください。')
    a = acts[num - 1]
    if a not in legal_actions(st, USER):
        return 'その手は現在の局面では合法手ではありません。options で確認してください。'
    # ユーザーの手を実行
    hsa = has_safe_alternative(st, USER)
    nst, cap, gone = apply_action(st, USER, a)
    desc = describe_action(st, USER, a, cap, gone)
    flags = self_destruct_flags(st, USER, a, nst, cap, gone, has_safe_alt=hsa)
    data['ply'] += 1
    data['history'].append('ユ（あなた）: ' + desc)
    out = [f'あなたの手: {desc}']
    if 'A_self_loss' in flags:
        note = '（自駒を失う手でした'
        if 'A_avoidable' in flags:
            note += '。自駒を失わない代替手がありました'
        out.append(note + '）')
    nst, result, rel = end_of_turn(nst, USER)
    if rel:
        out.append('硬直解消が発動し、線通路の壁が全て取り除かれた。')
    data['state'] = state_to_json(nst)
    data['last_options'] = None
    if result is not None:
        data['over'] = True
        data['result'] = result['text']
        out.append('終局: ' + result['text'])
        save_data(data)
        out.append('')
        out.append(render_board(state_from_json(data['state'])))
        return '\n'.join(out)
    # CPU の手番
    desc_cpu, notes = do_cpu_turn(data)
    if desc_cpu:
        out.append(f'相（CPU）の手: {desc_cpu}')
        data['history'].append('相（CPU）: ' + desc_cpu)
    out.extend(notes)
    save_data(data)
    out.append('')
    out.append(render_board(state_from_json(data['state'])))
    if not data['over']:
        out.append('あなたの手番です。')
    return '\n'.join(out)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == 'new':
        seed = int(argv[2]) if len(argv) >= 3 else None
        print(cmd_new(seed))
    elif cmd == 'board':
        print(cmd_board())
    elif cmd == 'options' and len(argv) >= 3:
        print(cmd_options(argv[2]))
    elif cmd == 'play' and len(argv) >= 4:
        print(cmd_play(argv[2], argv[3]))
    else:
        print('使い方: chat_game.py new | board | options <駒> | play <駒> <番号>')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

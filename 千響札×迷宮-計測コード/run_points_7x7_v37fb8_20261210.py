# 7x7 / 5v5 計測 (2026-12-10): fb8 (maze_cpu20) 対 fb6 (maze_cpu18)
# 本人の設計指示 (2026-12-10): 5v5 (先に3つ落とした側の勝ち)、
# 3プライ式、硬直解消後は擬似的に壁を呼吸点が止まる手のみに制限、
# 互いの領地の呼吸点を積極的に止める。
# 土台は現行 maze_engine5 (ver.3.5 条件(4)・ver.3.6 通路条件を含む)。
# 対局ループ・開始局面・集計は run_points_7x7_v37_20261210.py の
# ものをそのまま使う (シード基準 20261215、標本の作り方も同一)。
import sys, random, json, time
from collections import Counter
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
import importlib.util
_spec = importlib.util.spec_from_file_location(
    'rt37', '/home/hatch/workspace/maze-sim/run_points_7x7_v37_20261210.py')
rt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rt)
from maze_cpu20 import VentHuntTerritoryDeepV31
from maze_cpu18 import AntiStallVentHuntSealV31

FACT = {'fb8': lambda: VentHuntTerritoryDeepV31(),
        'fb6': lambda: AntiStallVentHuntSealV31()}
CAP = rt.CAP
FORMATS = rt.FORMATS

import maze_engine5 as E
from maze_engine2 import MANH, VENT_MASK0, components


def _place(rng, comp):
    """初期配置の作法 (maze_engine5.generate と同じ構成的な配置) で、
    両陣営とも comp の5種を1つずつ置いた配置を作る。"""
    allcells = list(range(49))
    for _attempt in range(300):
        chosen = []
        ok = True
        for idx in range(10):
            own = chosen[5:idx] if idx >= 5 else chosen[:idx]
            cands = [c for c in allcells if c not in chosen
                     and all(MANH[c][o] >= 4 for o in own)]
            if not cands:
                ok = False
                break
            chosen.append(rng.choice(cands))
        if not ok:
            continue
        pieces = {cell: E.mk_piece(0 if idx < 5 else 1, comp[idx % 5])
                  for idx, cell in enumerate(chosen)}
        walls = E.gen_walls(pieces)
        success = False
        for _rep in range(500):
            comp_c, _sizes, vc = components(walls, VENT_MASK0)
            bad = None
            for cell in pieces:
                has_open = any(not (walls & bit) for _nb, bit in E.NB[cell])
                if not has_open or vc[comp_c[cell]] == 0:
                    bad = cell
                    break
            if bad is None:
                success = True
                break
            piece = pieces.pop(bad)
            side = piece[0]
            cands = [c for c in allcells if c not in pieces]
            rng.shuffle(cands)
            placed = None
            for cd in cands:
                if all(pieces[c2][0] != side or MANH[cd][c2] >= 4
                       for c2 in pieces):
                    placed = cd
                    break
            if placed is None:
                break
            pieces[placed] = piece
            walls = E.gen_walls(pieces)
        if success:
            return pieces, walls
    return None, 0


def gen_position_comp(rng):
    """編成方式の開始局面 (本人の追加決定 2026-12-10):
    8種から5種をランダムに選び、両陣営とも同じ5種の編成にする
    (対称)。初期配置の作法で置き、ランダムに手を進めた中盤局面。
    駒の除去はしない (開始時点で各陣営は選ばれた5種が1つずつ、
    ちょうど5つ)。戻り値: (state, comp) または (None, comp)。"""
    comp = sorted(rng.sample(range(8), 5))
    for _attempt in range(300):
        pieces, walls = _place(rng, comp)
        if pieces is None:
            continue
        st = (pieces, walls, VENT_MASK0, 0, 0, 0)
        k = rng.randint(4, 24)
        ok = True
        for _ply in range(k):
            side = st[5]
            acts = E.legal_actions(st, side, exclude_foul=True)
            if not acts:
                ok = False
                break
            a = rng.choice(acts)
            st, cap, _g = E.apply_action(st, side, a)
            if cap or st[2] == 0 or E.winner(st[0], st[3], st[4], side) is not None:
                ok = False
                break
        if not ok:
            continue
        pieces, walls, vents, _t0, _t1, turn = st
        # 編成の確認: 各陣営の駒の base が選ばれた5種と一致すること
        for s in (0, 1):
            bases = sorted(p[1] for p in pieces.values() if p[0] == s)
            if bases != comp:
                ok = False
                break
        if not ok:
            continue
        comp_c, _sizes, vc = components(walls, vents)
        if any(vc[comp_c[c]] < 2 for c in pieces):
            continue
        nst = (pieces, walls, vents, 1, 1, turn)  # 5v5: start_taken 1
        if E.winner(pieces, 1, 1, turn) is not None:
            continue
        if not E.legal_actions(nst, turn, exclude_foul=True):
            continue
        return nst, comp
    return None, comp


def start_state_comp(rng):
    while True:
        st, comp = gen_position_comp(rng)
        if st is not None:
            return st, comp


def _flags(pols):
    hunt_on = any(getattr(p, 'hunt_ever', False) or getattr(p, 'hunt', False)
                  for p in pols)
    seal_on = any(getattr(p, 'seal', False) for p in pols)
    return hunt_on, seal_on


def run_pair(seed, fmt, name_a, name_b):
    rng0 = random.Random(seed)
    st0, comp = start_state_comp(rng0)
    out = []
    for first, second in ((name_a, name_b), (name_b, name_a)):
        rng = random.Random(seed * 7919 + (0 if first == name_a else 1))
        p_first, p_second = FACT[first](), FACT[second]()
        res, plies, stats, ending, err, rel_n = rt.play_game(
            st0, p_first, p_second, rng)
        hunt_on, seal_on = _flags((p_first, p_second))
        out.append({'first': first, 'second': second, 'winner': res,
                    'plies': plies, 'stats': stats, 'ending': ending,
                    'error': err, 'releases': rel_n, 'comp': comp,
                    'seal_triggered': seal_on, 'hunt_triggered': hunt_on})
    return out


def run_mirror(seed, fmt, name):
    rng0 = random.Random(seed)
    st0, comp = start_state_comp(rng0)
    rng = random.Random(seed * 104729 + 7)
    p_first, p_second = FACT[name](), FACT[name]()
    res, plies, stats, ending, err, rel_n = rt.play_game(
        st0, p_first, p_second, rng)
    hunt_on, seal_on = _flags((p_first, p_second))
    return {'first': name, 'second': name, 'winner': res, 'plies': plies,
            'stats': stats, 'ending': ending, 'error': err,
            'releases': rel_n, 'comp': comp,
            'seal_triggered': seal_on, 'hunt_triggered': hunt_on}


def main():
    n_pair = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    n_mirror = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    seed_base = int(sys.argv[3]) if len(sys.argv) > 3 else 20261215
    fmt = sys.argv[4] if len(sys.argv) > 4 else '5v5'
    out_path = (sys.argv[5] if len(sys.argv) > 5 else
                '/home/hatch/workspace/maze-sim/points_7x7_v37fb8_20261210.json')
    raw_path = out_path + '.raw.json'
    raw = rt._load_raw(raw_path)
    t0 = time.time()
    report = {'conditions': {
        'board': '7x7 (49 cells), standard vents',
        'model': 'ルール正本 ver.3.7 準拠の現行エンジン maze_engine5 (ver.3.5 の硬直解消・発動条件(4)、ver.3.6 の F区間の通路条件を含む)。本計測に合わせて、エンジンに2つの裁定を追加した。(1)《爆壁》の一般原則: 「爆」は移動が本来は壁で止まるのを壁を破壊する処理で、移動の形によらず一律。縦走・横走の2マス移動では経路の辺2本まで、両方の辺に壁がある場合は両方とも破壊して2マス先へ進める。(2)《跳走》 (ビット7、基本駒) の最終設計: 基本の四方1マスの移動に加え、壁を破壊せずに越える跳び越えと、桂馬 (ナイト) の動き (縦2マス・横1マス、または横2マス・縦1マスのL字。途中の壁や駒に関係なく跳ぶ) ができる。着地の判定は跳び越えと同じ扱い (相手の駒がいれば通常のずらし、自軍の駒なら通常の合成判定、活動不能領域へは移動できない)。合成で「跳」の性質を得た駒も両方ができる。爆との関係は移動の形で分かれる: 縦横の移動では爆が壁を破壊し (跳び越えは上書きされて消える)、桂馬の動きでは爆を持っていても壁を破壊しない。《爆壁》も基本駒として初期配置に使える。形式は 5v5 のみ (駒5つずつ・start_taken 1・captures_needed 3 = 先に相手の駒を3つ落とした側の勝ち) で、編成は8種から5種を選ぶ方式 (start_positions 参照)。fb8 = maze_cpu20 (design_policy_fb8): fb7 の3プライ探索 (BEAM1=6 / OPP_KEEP=3 / REPLY_KEEP=6) + fb6 の評価・安全機構を土台に、本人の指示 (2026-12-10) で、ハントモード (硬直解消後) 中は候補生成の各段階で壁を置く手を「その手で新たに止まる呼吸点が1つ以上ある手」だけに擬似的に制限し、呼吸点を止める手に +120点/個、止めた呼吸点が互いの領地 (一方の陣営の駒だけがいる領域。相手の領地でも自分の領地でも同じ扱い) にあった場合はさらに +60点/個、領地にある生存呼吸点への評価圧力 -55点/個を加える。ハントモードは生存呼吸点4つ以上の間だけ有効 (3つ以下では通常評価)。fb6 = maze_cpu18 で、fb6 側も同じエンジン・同じ編成で動く。判断は公開情報のみ、探索中の盤面更新には⑦硬直解消を含む。',
        'counting': 'piece death credits the opponent regardless of cause (engine settle); win at taken >= 4 or opponent annihilation (engine winner())',
        'formats': {fmt: {'pieces_each': FORMATS[fmt]['pieces'],
                          'start_taken_each': FORMATS[fmt]['start_taken'],
                          'captures_needed': 4 - FORMATS[fmt]['start_taken']}},
        'start_positions': '編成方式 (本人の追加決定 2026-12-10): 開始局面ごとに8種 (強打・八方・縦走・横走・双壁・先壁・爆壁・跳走) から5種をランダムに選び、両陣営とも同じ5種の編成にする (対称)。初期配置の作法で置き、ランダムに手を進めた中盤局面で、駒の除去はしない (開始時点で各陣営は選ばれた5種が1つずつ、ちょうど5つ)。全駒が呼吸点2つ以上の領域にいること、taken counts は形式の値 (1,1) に上書き。選ばれた編成は各対局の comp に記録し、comp_distribution に集計する。従来の gen_position_counts (ランダム除去で駒数を揃える方式) とは開始局面の作りが違うため、従来の5v5計測とは単純比較できない。',
        'cap_plies': CAP,
        'engine_base_note': '過去の 5v5 の数字 (points_7x7_v31_20261209.json の 5v5: fb4as 対 fb3 で fb4 26勝・fb3 28勝・未決着46、決着内勝率48.1%) は ver.3.4 反映前のエンジンで、対戦カードも fb6 ではない。fb6 の 5v5 の過去計測は無い。土台もカードも違うため単純比較はできない。',
        'n_pair_positions_per_format': n_pair,
        'n_mirror_each_per_format': n_mirror,
        'seed_base': seed_base,
    }, 'formats': {}}
    fraw = raw['formats'].setdefault(fmt, {'h2h': [], 'mirrors': {}})
    h2h = fraw['h2h']
    start_pair = len(h2h) // 2
    if start_pair:
        print(f'{fmt} resume: h2h pairs {start_pair}/{n_pair}', flush=True)
    for i in range(start_pair, n_pair):
        h2h.extend(run_pair(seed_base + FORMATS[fmt]['pieces'] * 1000003
                            + i * 131, fmt, 'fb8', 'fb6'))
        rt._save_raw(raw_path, raw)
        if (i + 1) % 10 == 0:
            print(f'{fmt} h2h pairs {i + 1}/{n_pair} elapsed '
                  f'{time.time() - t0:.0f}s', flush=True)
    mirrors = {}
    for name in ('fb8', 'fb6'):
        gs = fraw['mirrors'].setdefault(name, [])
        for i in range(len(gs), n_mirror):
            gs.append(run_mirror(seed_base + FORMATS[fmt]['pieces'] * 1000003
                                 + 500000 + i * 137, fmt, name))
            rt._save_raw(raw_path, raw)
        mirrors[name] = gs
        print(f'{fmt} mirror {name} done elapsed {time.time() - t0:.0f}s',
              flush=True)
    all_games = h2h + mirrors['fb8'] + mirrors['fb6']
    errors = [g['error'] for g in all_games if g['error']]
    report['formats'][fmt] = {
        'h2h_fb8_vs_fb6': rt.agg_match(h2h, 'fb8', 'fb6'),
        'mirror_results': {n: rt.agg_match(gs, n, n)
                           for n, gs in mirrors.items()},
        'endings_by_loser_policy': rt.agg_endings_by_loser_policy(all_games),
        'policy_stats_all': {n: rt.agg_policy(all_games, n)
                             for n in ('fb8', 'fb6')},
        'policy_stats_h2h': {n: rt.agg_policy(h2h, n) for n in ('fb8', 'fb6')},
        'policy_stats_mirror': {n: rt.agg_policy(mirrors[n], n)
                                for n in ('fb8', 'fb6')},
        'n_errors': len(errors),
        'first_error': errors[0] if errors else None,
        'seal_triggered_games': sum(1 for g in all_games
                                    if g.get('seal_triggered')),
        'seal_triggered_h2h': sum(1 for g in h2h if g.get('seal_triggered')),
        'hunt_triggered_games': sum(1 for g in all_games
                                    if g.get('hunt_triggered')),
        'hunt_triggered_h2h': sum(1 for g in h2h if g.get('hunt_triggered')),
        'releases_total': sum(g.get('releases', 0) for g in all_games),
        'releases_games': sum(1 for g in all_games
                              if g.get('releases', 0) > 0),
        'comp_distribution': dict(Counter(
            '・'.join(E.NICK[b] for b in g['comp'])
            for g in all_games if g.get('comp'))),
    }
    report['elapsed_sec'] = time.time() - t0
    with open(out_path, 'w') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()

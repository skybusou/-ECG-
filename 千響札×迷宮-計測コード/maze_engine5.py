# 千響札×迷宮 エンジン v5 (ルール正本 ver.3.1 対応、2026-12-09)
# maze_engine4.py (ver.2.17 計測モデル) からの差分:
#  ・白駒 (縦走・横走とその能力を引き継いだ駒) の接敵を ver.3.1 の形へ:
#    被さり (進入) と「四方は対等」を廃止し、「隣接した状態から通常の
#    駒と全く同じずらし」へ統一した。直線2マス先の相駒へは1マス移動
#    して隣接してから接敵する (移動とずらしの両立はこの形のみで、
#    この接近の移動は必ずずらしを伴うため、間のマスへの単独の移動は
#    生成しない)。隣接した白駒のずらしは通常の駒と同じく任意である。
#  ・《八方》の後ろ側の置き先は、R1と、その左右のマスと、Bの斜め後ろ
#    のマスの、どちらもが置き先になる (2026-12-09 本人の裁定)。
#    R1の左右への配置の壁判定は、R1を通る経路 (BからPを通り抜けて
#    R1へ、そこから横へ) の辺だけで決める (本人の裁定: 「そこで壁に
#    よる設置の可否が決まるから」)。従来の角の二経路判定のうち、
#    R1を経由しない側の経路は数えない。
#  ・《爆壁》の接敵は、爆壁が立っているマスを接敵位置Pとして通常の
#    ずらしの規則でずらす形にした (従来は entry_targets = 被さり型の
#    計算を使っていた)。判定は壊した壁を取り除いた盤面で行う。
#  ・直線2マス先への合成で、与え手が間のマスへ進む形 (ver.2.16/2.17 で
#    確定しスペース側に実装済みだった形) を計測エンジンにも揃えた
#    (壁設置の基準位置も間のマス)。
#  ・新ルール「硬直解消」(第2部) を apply_release として追加した。
#    手番終了時の処理順序⑦でのみ呼び出すこと (①〜⑥で勝敗が決まる
#    手番では発動しない)。apply_action 自体には含めない。
#  ・ver.3.5 で発動条件 (4) を追加: F区間の扉を壁にした時にできる
#    二つの部屋が両陣営で別れている場合に限る (混色・片側が空なら
#    発動しない)。検証は test_v35_release.py。
#  ・2026-12-10 本人の指摘で、F区間の候補に「通路であること」を追加:
#    連続する2マス (F1, F2) の横側の4辺 (通路の向きに対して垂直な
#    辺、F1 の両側2辺と F2 の両側2辺) が全て壁でなければ発動しない
#    (単に2マスが連続しているだけでは F区間とみなさない)。
#    検証は test_release_corridor.py。
#  ・ver.3.12 の裁定 (2026-12-10 本人) を追加: 爆を持つ白駒は、
#    接敵のための接近でも、直線2マス先の自軍の駒への合成でも、
#    間の2つの辺の壁を両方とも破壊できる。接近のずらし先は破壊後の
#    盤面で計算する。合成の破壊範囲は _bak_bits で両辺に広げた。
#    与え手の可否は通常の can_synth に従う (合成で能力を得た駒は、
#    爆を持つ白駒を含め、例外合成でも与え手になれない。受け手には
#    なれる。2026-12-10 本人の確認で確定。当初置いた特例
#    (_can_synth_exception) は本人の確認により撤回した)。
#    跳走の桂馬の動きは従来どおり壁を破壊しない。
#    検証は test_bak_approach.py。
#  ・ver.3.18 で硬直解消に発動条件 (B) を追加 (2026-12-10 本人の
#    裁定、整合性検査の論点7): 生存呼吸点の全てが互いに経路のない
#    2つの区画に分かれ (配分は 2+2 または 3+2)、二つの区画の
#    それぞれに駒があり、両陣営の駒の数が同数の場合も発動する。
#    F区間では届かない引き分け盤面のための条件で、効果と処理順序
#    (⑦) は (A) と同じ。区画の中で両陣営の駒が混ざっていてもよい。
#    片方の区画に駒が無い場合は発動しない。検証は
#    test_v318_release_split.py。
#  ・ver.3.20 で終局判定の分類を全面的に再整理 (2026-12-10 本人の
#    整理): 既に二つの区画に閉じられている場合の調べる順を
#    (一) 駒が混ざっていない場合の決着、(二) どちらも混ざっている
#    場合は続行 (同数なら硬直解消b)、(三) 片方だけが混合の場合の
#    封殺、(四) それ以外は戦闘中、に統一した。(一) は、同数なら
#    閉じた陣営の反則負け (逃亡扱い)、差があれば数が多い側の
#    封殺勝ち (separation_result)。「判定勝ち」「判定負け」の
#    呼び方は廃止し、封殺勝ちと反則負けに統一した。ver.3.18 の
#    (B) は硬直解消b に置き換えた: 条件は「区画が完全に切り離
#    されていること」と「両陣営の駒数が同数であること」のみで、
#    生存呼吸点の数は条件ではない (発動する盤面では物理的に4つ
#    以上になるという本人の観察)。b が発動するのは、(一) と (三)
#    が起きなかった場合、すなわち二つの区画がどちらも混ざって
#    いる盤面に限る。(B) の優先関係の例外 (分断の同数判定より
#    先に効く) は廃止し、処理順序は常に ⑤ (一) → ⑥ (三) → ⑦
#    硬直解消 で一意になった。検証は test_v320_classification.py
#    と test_v318_release_split.py (ver.3.20 仕様に更新済み)。
# 千響札×迷宮 エンジン v4 (ver.1.4 裁定対応)
# 正本: ~/workspace/user/千響札×迷宮-ver1.3-2026-11-30.txt ＋ 2026-11-30 本人の合成裁定
# v3 (maze_engine3.py) からの差分は合成のみ:
#  ・与えるのは未強化の基本駒だけ・一度だけ・元の能力のみ (全能力の連鎖伝播なし)
#  ・受け取りは2回まで、能力は3つが限度 (無制限の積み上げなし)
# v2 (maze_engine2.py) からの差分:
#  ・合成(能力の譲渡): 自軍の駒のマスへ移動すると、移動元の駒は元のマスに留まり
#    自分の属性を移動先へ与える (能力は加算、与えた側は属性を失わない)。
#    与えられるのは一度だけ。一度与えた駒は受け取ることもできない。
#    一度合成に関わった駒同士はそれ以上合成できない。
#  ・反則負け: 全ての呼吸点を同時に消滅させた側の負け。
#    legal_actions(exclude_foul=True) ではそのような手を合法手から除外する。
#  ・縦走・横走の2マス移動は、途中の1マス目に他の駒があれば飛び越せずそこで止まる
#    (駒がいればそのマスで相駒ずらし/合成の判定)。壁は従来どおり両辺が条件。
#  ・八方の斜め経路は、壁だけでなく角のマスにいる他の駒にも塞がれる。
#    (強打の直線ずらしは v2 でも駒で止まる仕様だったので不変)
#  ・先壁(腐蝕): 移動前1枚 + 移動後と合わせて計0〜2枚。
#  ・相駒ずらしがパス扱いの場合も壁設置は通常通り
#    (= その場待機+壁設置の行動と等価であり、行動生成上は待機行動がそれを担う)。
# 2026-12-06 本人の定義による接敵処理の改訂 (実プレイで本人が発見):
#  ・接敵とは、自駒が相駒に隣接している状態を指す。自駒は相駒のマスへ
#    入らない。移動後に隣接した相駒をずらすかどうかは任意であり、
#    ずらしても自駒が相駒のいた位置へ移動することはない。
#  ・壁設置は常に自駒の場所 (移動先、合成時は移動元) の四方から判定する。
#    (旧処理は「自駒が相駒のマスへ入り、自駒がそのマスへ移動し、壁も
#     そのマス = 相駒のいた場所から判定する」モデルだった)
#  ・ずらし先は相駒の位置から計算する。強打は自駒のマスを通り抜けて
#    その後ろの空きマスへ置ける (止まることはできない)。八方の斜めは
#    角の経路が駒のあるマス (自駒のマスを含む) を通る場合は開かない。
#  ・action の disp は (ずらす相駒のマス * 49 + ずらし先) に符号化する。
# 2026-12-06 本人の定義の確定による接敵判定の再改訂 (実プレイで本人が発見):
#  ・接敵は、行動の開始時点で既に成立している状態である。移動によって
#    新たに接敵は作れない (移動後に隣接しても、その手番ではずらしは
#    発生しない。歩いて近づいた後に更に相駒まで動かせるのは間違い)。
#  ・開始時点で、間に空きがなければ (隣接していれば) 全ての駒が接敵できる。
#  ・横に1マス空いている相手には横走だけが、縦に1マス空いている相手には
#    縦走だけが接敵できる (横走は横2・縦1、縦走は縦2・横1 の移動の届く
#    範囲が、そのまま接敵の範囲になる)。他の駒は接敵できない。
#  ・ずらしの処理そのもの (ずらし先は相駒の位置から計算、壁設置は
#    自駒の場所から判定) は上の改訂のまま変えない。
#  ・追加の確定 (本人のおさらい): ずらしは「移動の代わり」に行う。
#    ずらしを選んだ時、自駒は動かない (disp >= 0 の手は dest = src)。
#    相手の駒を動かした後も、自駒の四方に壁を作ることは従来どおり
#    できる。合法手の構造は「移動して壁」か「ずらして壁」かになる。
#  ・その例外 (本人の補足): 横走・縦走の能力を持つ駒は、必ずしも
#    自駒が動かないわけではない。自駒の移動とずらしが両立する。
#  ・先壁と接敵の順序 (2026-12-06 本人の裁定): 先壁で壁を作ったら、
#    接敵出来ない。接敵の判定は先壁を置いた後の盤面で行う
#    (自駒と相駒の間の辺に先壁を置けば、その手番ではその相駒に
#    接敵しない)。先壁を置かない場合は開始時点の配置どおり。
#    legal_actions では pre の選択ごとに contact_cells を w1
#    (先壁適用後の壁) で計算する。
#
# 2026-12-08 本人の確定による接敵の根本訂正と ver.2.1 への書き直し:
#  ・接敵とは、移動した後に、移動先で相手の駒と接している事を指す。
#    行動の開始時点で接敵しているかの判定は無い (従来の「開始時点で
#    成立している状態」という定義は誤りだったと本人が訂正)。
#  ・通常の駒は移動とずらしが両立しない (ずらしは移動の代わり。
#    その場で隣接している相駒をずらす)。《横走》《縦走》とその能力を
#    引き継いだ駒が特別で、移動した先で接した相駒をずらせる。相駒の
#    マス自体も移動先になり、そのマスへ移動する事が接敵になる。
#  ・ずらした後、自駒は相駒のあった位置へ移動する。その後に壁を置く
#    (壁設置は相駒のあったマスの四方から判定する。全ての駒に共通)。
#  ・接敵が可能なのは、接敵した駒を実際に移動させられる時だけ
#    (ずらし先が無い相駒には接敵行為が出来ず、そのマスへの進入も
#    生成しない)。
#  ・ずらし先の原則は、相駒から見て移動可能な四方か、自分のマスの
#    後ろ (通り抜け先)。《強打》は自分の方向を除く3方へ1マスでも
#    2マスでも押し出せ、後ろ方向も後ろと更に先の2マス目まで。
#    《八方》は斜めを含む八方へ1マス、自分の後ろとその左右
#    (斜め後ろ) にも置ける。
#  ・旧来の軸またぎ接敵 (ver.1.10) と1マス越し接敵の枠組み
#    (contact_cells / gap_mid_cell) は新定義では不要となり、削除した。
#
# 2026-12-08 本人自身の手による正本 ver.2.2 への追随 (同日、ver.2.1 から差し替え):
#  ・《縦走》《横走》の接敵は、相駒のマス自体に被さる (入る) 事だけが
#    接敵になる。移動先で相駒に隣接しただけでは接敵にならない
#    (ver.2.1 の隣接接敵は廃止)。
#  ・被さった後のずらしは必ず行う。ずらし先は相駒の四方1マスで、
#    自駒が通ってきた側のマス (隣接進入なら元のマス、直線2マス進入
#    なら間のマス) も含む。《縦走》《横走》は相駒を2マス先へは
#    ずらせない (《強打》を持つ場合も、進入のずらしは1マスまで)。
#    《八方》を持つ場合は斜め1マスも候補になる (角の二経路判定は
#    通常のずらしと同じ)。
#  ・通常の駒のずらし (移動の代わり、その場で隣接する相駒) は
#    ver.2.1 のまま。接敵の定義は「相駒をずらせる状態のことで、
#    ずらしを行う時に成立する」。
#
# 駒の表現: piece = (side, base, attrs_mask, gave, partners_mask)
#   side: 0/1, base: 0..5 (攻撃/溜撃/防御/重鎧/対策/腐蝕), attrs_mask: 能力の集合 (bit)
#   gave: 1 なら既に属性を与えた, partners_mask: 合成に関わった相手の base の集合
# 2026-12-07 ver.1.8 裁定対応 (実プレイで本人が発見した2件のバグへの対処):
#  ・分断デッドロック: 壁で両軍が互いに行き来できなくなった状態を
#    検知する仕組みが無く、対戦が膠着していた。本人の裁定は2段階:
#    第1に行き来不能になったら残った駒の数が多い陣営の勝ち、第2に
#    同数なら閉じた陣営の負け (戦意喪失)。「閉じた陣営」の定義は
#    「初めて行き来出来なくなった (移動しても何も変えられなくなった)
#    陣営の、前の陣営」であり、分断を初めて成立させた手の実行者が
#    それに当たる (separation_result を参照)。
#  ・縦走・横走の1マス越し接敵: 判定だけ接敵となり自駒が元のマスから
#    動かず、壁の設置も移動前の四方で判定されていた。本人の裁定:
#    直し方は「動いてから、相手の駒をずらす」。1マス越しの接敵では
#    間のマス (相駒に隣接する位置) へ動いてからずらす形に限定し、
#    留まってのずらしと、他のマスへ動いてのずらしはできない
#    (legal_actions の gap_mid_cell による制限を参照)。
# 2026-12-08 本人の裁定による、ずらしの通り抜けの拡張 (実プレイで本人が発見):
#  ・通り抜けは《強打》だけの能力ではない。どの駒でも、相駒から見た
#    直線の先に自駒がある場合、そのマスを通り抜けて真っ直ぐ後ろの
#    空きマスへ相駒を置ける (自駒のマス自体には止まれない。後ろの
#    マスが盤内で、辺に壁がなく、空きの時だけ)。自駒以外の駒は
#    通り抜けられない。スペース側の修正 (修正記録 項目19) と同形。
# 2026-12-08 本人の承認による接敵の拡張 (ver.1.10。実プレイで本人が発見):
#  ・《縦走》《横走》のどちらかを持つ駒は、持っていない側の軸でも、
#    間のマスが空きで両辺 (自駒→間のマス、間のマス→相駒) に壁が
#    なければ、直線2マス先の相手を1マス越し接敵として扱う。
#    ずらしは従来どおり間のマスへ移動する手に限る (留まったままの
#    ずらしは無し)。駒の移動範囲そのものは変えない (縦走が横に
#    2マス動けるようにはならない)。先にスペース側へ実装された形と
#    同形 (contact_cells の追加分と gap_mid_cell の条件緩和)。
# 2026-12-08 本人の裁定による新しい勝ち方「封殺勝ち」:
#  ・行き来できない空間が出来て、片側が一方の陣営の駒のみ・もう一方が
#    混合 (片側陣営の駒が少なくとも1つ混じっている。完全に分かれた
#    分断 = 判定勝ち・判定負けの状態ではない) になった時、片側陣営
#    のみの空間の駒の数と、混合側の相手の駒の数を比べて、4対3以下
#    または5対4以下の2通りのどちらかなら片側陣営の封殺勝ち。
#    混合側の陣営は駒が減ることはあっても増えることがなく、4駒取りに
#    届かないため勝ち目がない (blockade_result を参照)。
#  ・併せて、実装済みの分断の決着 (separation_result) は「判定勝ち」
#    「判定負け」と呼ぶことが決まった (名前付けのみで判定は不変)。
#
# state = (pieces: dict cell->piece, walls: int, vents_mask: int, taken0, taken1, turn)
import random
import sys
sys.path.insert(0, '/home/hatch/workspace/maze-sim')
from maze_engine2 import NB, LONG2, MANH, VENT_CELLS, VENT_MASK0, VENT_SET, components, _edge_bit

N = 7
NAMES = ['攻撃', '溜撃', '防御', '重鎧', '対策', '腐蝕']
NICK = ['強打', '八方', '縦走', '横走', '双壁', '先壁', '爆壁', '跳走']
NICK1 = ['強', '八', '縦', '横', '双', '先', '爆', '跳']  # 性質の1文字表記
ATK, CHG, DEF, ARM, CNT, COR = range(6)
BAK = 6  # 《爆壁》 (基本駒。壁を破壊して進む)
CHO = 7  # 《跳走》 (基本駒。壁を破壊せずに越えて移動できる。2026-12-10 計測用に追加)
CENTER = 24  # (3,3) 0-indexed = (列4,行4)

# DIAG2[cell] = [(target, bitA1, bitA2, bitB1, bitB2, cornerA, cornerB)]
#   経路A: cell -> cornerA -> target / 経路B: cell -> cornerB -> target
DIAG2 = []
for _cell in range(49):
    _r, _c = divmod(_cell, N)
    _lst = []
    for _dr, _dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        _nr, _nc = _r + _dr, _c + _dc
        if 0 <= _nr < N and 0 <= _nc < N:
            _t = _nr * N + _nc
            _va = (_r + _dr) * N + _c
            _vb = _r * N + (_c + _dc)
            _lst.append((_t,
                         _edge_bit(min(_cell, _va), max(_cell, _va)),
                         _edge_bit(min(_va, _t), max(_va, _t)),
                         _edge_bit(min(_cell, _vb), max(_cell, _vb)),
                         _edge_bit(min(_vb, _t), max(_vb, _t)),
                         _va, _vb))
    DIAG2.append(_lst)

ALL_EDGES = []
for _a in range(49):
    for _b, _bit in NB[_a]:
        if _a < _b:
            ALL_EDGES.append((_a, _b, _bit))

def mk_piece(side, base):
    return (side, base, 1 << base, 0, 0)

def piece_name(p):
    return '・'.join(NICK[i] for i in range(8) if (p[2] >> i) & 1)

def piece_attrs(p):
    return [i for i in range(8) if (p[2] >> i) & 1]

# ---------------- 初期配置 (v2 と同じ基準) ----------------

def gen_walls(pieces):
    walls = 0
    cells = list(pieces.keys())
    for i, a in enumerate(cells):
        sa = pieces[a][0]
        for b in cells[i + 1:]:
            if pieces[b][0] == sa:
                continue
            d = MANH[a][b]
            if d == 1:
                walls |= _edge_bit(min(a, b), max(a, b))
            elif d == 2:
                for m, _bit in NB[a]:
                    if MANH[m][b] == 1:
                        walls |= _edge_bit(min(a, m), max(a, m))
                        walls |= _edge_bit(min(m, b), max(m, b))
    return walls

def generate(rng, max_attempt=300):
    allcells = list(range(49))
    pieces = None
    walls = 0
    for _attempt in range(max_attempt):
        pieces = None
        # 自軍の駒同士は4歩以上離れる (ver.2.12 第4節)。条件を満たす
        # 配置は一様サンプリングでは滅多に得られないため、置けるマス
        # から1つずつランダムに選ぶ構成的な配置にする
        for _t in range(200):
            chosen = []
            ok = True
            for idx in range(12):
                own = chosen[6:idx] if idx >= 6 else chosen[:idx]
                cands = [c for c in allcells if c not in chosen
                         and all(MANH[c][o] >= 4 for o in own)]
                if not cands:
                    ok = False
                    break
                chosen.append(rng.choice(cands))
            if ok:
                pieces = {cell: mk_piece(0 if idx < 6 else 1, idx % 6)
                          for idx, cell in enumerate(chosen)}
                break
        if pieces is None:
            continue
        walls = gen_walls(pieces)
        success = False
        for _rep in range(500):
            comp, _sizes, vc = components(walls, VENT_MASK0)
            bad = None
            for cell in pieces:
                has_open = False
                for _nb, bit in NB[cell]:
                    if not (walls & bit):
                        has_open = True
                        break
                if not has_open or vc[comp[cell]] == 0:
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
                good = True
                for c2, pp in pieces.items():
                    if pp[0] == side and MANH[cd][c2] < 4:
                        good = False
                        break
                if good:
                    placed = cd
                    break
            if placed is None:
                break
            pieces[placed] = piece
            walls = gen_walls(pieces)
        if success:
            return pieces, walls
    return pieces, walls

def new_state(rng):
    pieces, walls = generate(rng)
    return (pieces, walls, VENT_MASK0, 0, 0, 0)

# 区切り壁ありの初期配置 (2026-12-06 本人の案で追加):
# 通常の初期配置に、上から3行目と4行目の間の横の境目の壁7本を
# 最初から加えた形。盤は上3行x7列と下4行x7列の2領域に分かれる。
# 駒の割り当ては通常と同じ (generate の結果に壁を足すだけ)。
DIVIDE_WALLS = 0
for _c in range(N):
    DIVIDE_WALLS |= _edge_bit(2 * N + _c, 3 * N + _c)

def _start_healthy(pieces, walls):
    """初期配置の健全性: 全駒に開いた扉があり、呼吸点2つ以上を含む
    領域にいること (settle で即座に取り除かれる駒が無いこと)。
    通常の開始局面が実質満たしている条件を、区切りありでも保つ。"""
    comp, _sizes, vc = components(walls, VENT_MASK0)
    for cell in pieces:
        has_open = False
        for _nb, bit in NB[cell]:
            if not (walls & bit):
                has_open = True
                break
        if not has_open or vc[comp[cell]] < 2:
            return False
    return True

def new_state_divided(rng, max_attempt=300):
    pieces, walls = None, 0
    for _attempt in range(max_attempt):
        pieces, walls = generate(rng)
        if pieces is None:
            continue
        w2 = walls | DIVIDE_WALLS
        if _start_healthy(pieces, w2):
            return (pieces, w2, VENT_MASK0, 0, 0, 0)
    return (pieces, walls | DIVIDE_WALLS, VENT_MASK0, 0, 0, 0)

def winner(pieces, t0, t1, just):
    taken = (t0, t1)
    counts = [0, 0]
    for p in pieces.values():
        counts[p[0]] += 1
    # 双方が同一の処理で4点以上に到達した場合は、得点の多い陣営の
    # 勝ち。同点なら、その手番を実行した陣営の負け (ver.2.12 第8節)
    if taken[0] >= 4 and taken[1] >= 4:
        if taken[0] != taken[1]:
            return 0 if taken[0] > taken[1] else 1
        return 1 - just
    for s in (just, 1 - just):
        if taken[s] >= 4 or counts[1 - s] == 0:
            return s
    return None

def separation_result(state, mover):
    """二つの区画による決着のうち (一) 駒が混ざっていない場合
    (ルール正本 ver.3.20 第1部8節、2026-12-10 本人の整理)。
    壁によって盤面が二つの区画に閉じられ、どちらの区画にも両軍の
    駒が共存していない (駒が混ざっていない) 場合に決着する:
      ・陣営ごとの駒数に差がある場合: 数が多い陣営の封殺勝ち
        (どちらが閉じたかは関係ない)。
      ・駒数が同数の場合: 区画を閉じた陣営の反則負け (逃亡扱い)。
    駒は開いた扉の上しか移動・ずらしができず、壁は増える一方なので、
    一度分断が成立すれば二度と解けることはない。したがって「分断が
    初めて成立した手」は一局の中で一意に定まり、その実行者が
    「閉じた陣営」になる:
      ・壁で完成した場合: 最後の壁を置いた手の実行者が閉じた側。
      ・取得で完成した場合: 共有領域から相手の最後の駒を取り除いた
        手の実行者が閉じた側。
    どちらの場合も、分断成立の直後に手番となる側が「移動しても何も
    変えられなくなった陣営」であり、その前の陣営 (= 実行者) が
    定義の指す「閉じた陣営」に一致する。
    戻り値: None (混ざっていない分断ではない) または (勝者, 理由)
      理由 'blockade':    駒数に差があるため、多い陣営の封殺勝ち
      理由 'foul_closed': 同数のため閉じた陣営 (mover) の反則負け
    呼び出し側は、通常の勝敗 (winner) と反則負け (全呼吸点の消滅) を
    先に判定すること。"""
    pieces, walls, vents_mask, _t0, _t1, _turn = state
    if not pieces:
        return None
    comp, _sizes, _vc = components(walls, vents_mask)
    sides_in_comp = {}
    counts = [0, 0]
    for cell, p in pieces.items():
        counts[p[0]] += 1
        sset = sides_in_comp.get(comp[cell])
        if sset is None:
            sides_in_comp[comp[cell]] = {p[0]}
        else:
            sset.add(p[0])
    for sset in sides_in_comp.values():
        if len(sset) == 2:
            return None  # 共存する領域がある = まだ行き来できる
    if counts[0] != counts[1]:
        return (0 if counts[0] > counts[1] else 1), 'blockade'
    return (1 - mover), 'foul_closed'

def blockade_result(state):
    """二つの区画による決着のうち (三) 片方だけが混合の場合の
    封殺勝ち (ルール正本 ver.3.20 第1部8節、2026-12-10 本人の整理。
    閾値そのものは 2026-12-08 本人の裁定から不変)。
    行き来できない空間が出来て、片方の空間が片側陣営の駒のみに
    なり、もう一方が混合の空間 (両軍の駒が共存し、片側陣営の駒が
    少なくとも1つ混じっている) になった時、その片側陣営について:
      ・片側陣営のみの空間の駒が4つで、混合側の相手の駒が3以下
      ・片側陣営のみの空間の駒が5つで、混合側の相手の駒が4以下
    のどちらかなら、片側陣営の封殺勝ち。正本 ver.3.20 の列挙
    (単独5 で相手4つと自軍1つ、または相手3つと自軍1つ。単独4 で
    相手3つと自軍2つ、または相手3つと自軍1つ) と、到達可能な
    盤面では一致する (相手の駒が2つ以下の場合は、その陣営は既に
    4つ取られて通常勝敗で決着している)。混合側の陣営は、駒が
    減ることはあっても増えることがなく、4駒取りに届かないため、
    逆転はできない。
    「混合側の相手の駒の数」は、相手の駒の総数で数える。相手の駒は
    片側陣営のみの空間には存在せず、相手だけの空間が別に分かれる
    局面は呼吸点の数 (5つ) の制約から実戦では生じないため、実戦では
    「相手の駒は全て混合側にある」形と一致する。
    戻り値: None (封殺なし) または (勝者, 'blockade')
    呼び出し側は、通常の勝敗 (winner) と反則負け (全呼吸点の消滅) を
    先に判定すること。混合の空間が1つも無い完全な分断は
    separation_result (分類一) の領分であり、ここでは None を返す
    (両者は排他)。"""
    pieces, walls, vents_mask, _t0, _t1, _turn = state
    if not pieces:
        return None
    comp, _sizes, _vc = components(walls, vents_mask)
    counts_by_comp = {}
    totals = [0, 0]
    for cell, p in pieces.items():
        totals[p[0]] += 1
        cc = counts_by_comp.get(comp[cell])
        if cc is None:
            counts_by_comp[comp[cell]] = cc = [0, 0]
        cc[p[0]] += 1
    has_mixed = False
    for a, b in counts_by_comp.values():
        if a > 0 and b > 0:
            has_mixed = True
            break
    if not has_mixed:
        return None  # 混合の空間が無い = 完全な分断であり、封殺ではない
    for s in (0, 1):
        pure = 0
        for cc in counts_by_comp.values():
            if cc[1 - s] == 0 and cc[s] > pure:
                pure = cc[s]
        opp = totals[1 - s]
        if (pure == 4 and opp <= 3) or (pure == 5 and opp <= 4):
            return s, 'blockade'
    return None

# ---------------- 移動・ずらし ----------------

def _bak_bits(walls, p, src, dest, disp):
    """《爆壁》の性質を持つ駒の移動で破壊される壁のビット。
    《爆壁》とは「移動が本来は壁で止まるのを、壁を破壊する処理」
    であり、移動の形によらず一律に適用される (2026-12-10 本人の
    裁定)。隣接1マスの移動・進入・合成では間の辺1本、縦走・横走の
    2マス移動では経路の辺2本 (両方の辺に壁がある場合は、1回の
    移動で両方とも破壊して2マス先へ進める) が対象になる。
    直線2マス先への合成の例外と、直線2マス先の相駒への接近
    (ずらし) でも、経路の辺2本が対象になる (ver.3.12 の裁定)。"""
    if not (p[2] >> BAK) & 1 or dest == src:
        return 0
    if disp == -2:  # 合成: 与え手が実際に動く先 (間のマス or 留まる)
        mid = synth_mid(src, dest)
        if mid is not None:
            # 直線2マス先への合成の例外 (ver.3.12 の裁定):
            # 与え手が実際に進むのは間のマスまでだが、破壊の
            # 対象は直線2マスの2つの辺の両方である (間のマスと
            # 受け手の間の辺も含む)。
            for _m, b1, b2, d2, _ax in LONG2[src]:
                if d2 == dest:
                    return (b1 | b2) & walls
            return 0
        if dest == src:
            return 0
        bit = _edge_bit(min(src, dest), max(src, dest))
        return bit if walls & bit else 0
    if MANH[src][dest] == 1:
        bit = _edge_bit(min(src, dest), max(src, dest))
        return bit if walls & bit else 0
    for _mid, b1, b2, d2, _ax in LONG2[src]:
        if d2 == dest:
            return (b1 | b2) & walls
    return 0


def move_dests(walls, pieces, src, attrs, vents_mask=None):
    dests = [src]
    jump = (attrs >> CHO) & 1
    bak = (attrs >> BAK) & 1
    _act = [None]

    def _active(cell):
        # 《跳走》: 活動不能領域 (呼吸点が2つ未満の領域) へは移動
        # できない (正本 ver.3.7 第4部)。跳躍でしか届かないマスの
        # 判定にだけ使う。
        if vents_mask is None:
            return True
        if _act[0] is None:
            _act[0] = components(walls, vents_mask)
        comp, _sizes, vc = _act[0]
        return vc[comp[cell]] >= 2

    for nb, bit in NB[src]:
        if not (walls & bit):
            dests.append(nb)
        elif jump and (bak or _active(nb)):
            # 跳躍: 壁を破壊せずに越える。ただし「爆」も持つ場合は
            # 跳躍が爆に上書きされるため、活動不能領域でも対象に
            # なる (到達後は爆の破壊として処理される)
            dests.append(nb)
    for mid, b1, b2, d2, ax in LONG2[src]:
        if ax == 'v' and not (attrs >> DEF) & 1:
            continue
        if ax == 'h' and not (attrs >> ARM) & 1:
            continue
        walled = (walls & b1) or (walls & b2)
        if walled and not jump and not bak:
            continue
        if mid in pieces:
            continue  # v1.3: 途中の駒は飛び越せない (そのマスで判定する)
        if walled and jump and not bak and not _active(d2):
            continue  # 跳躍のみの場合、活動不能領域へは移動できない
        dests.append(d2)
    return dests

KNIGHT_OFFS = ((-2, -1), (-2, 1), (-1, -2), (-1, 2),
               (1, -2), (1, 2), (2, -1), (2, 1))  # (dr, dc) 桂馬の動き


def _knight_disp_targets(pieces, walls, opp_cell, attrs):
    """桂馬の着地で相手の駒をずらす先の候補。着地の判定は跳走の
    跳び越えと同じ扱いで、ずらしは通常の形 (相駒の四方で、辺に
    壁がなく、空いているマス。壁がある方向へは移動できない)。
    桂馬の着地は隣接した接敵ではないため、《強打》の2マス押し出し
    のような方向依存の拡張は適用せず、基本形と《八方》の斜めだけ
    を候補にする。"""
    out = []
    for nb, bit in NB[opp_cell]:
        if walls & bit:
            continue
        if nb in pieces:
            continue
        out.append(nb)
    if (attrs >> CHG) & 1:
        for t, a1, a2, b1, b2, va, vb in DIAG2[opp_cell]:
            if t in pieces:
                continue
            route_a = (not (walls & a1)) and (not (walls & a2)) and (va not in pieces)
            route_b = (not (walls & b1)) and (not (walls & b2)) and (vb not in pieces)
            if route_a or route_b:
                out.append(t)
    return out


def disp_targets(pieces, walls, mover_cell, opp_cell, attrs):
    """接敵時のずらし先候補 (ver.2.1、2026-12-08 本人の確定形)。
    接敵とは、移動した後に、移動先で相駒と接している事を指す。
    ずらし先は相駒の位置 (opp_cell) から計算する。pieces は自駒が
    mover_cell にいる配置として渡す (通常の駒は開始位置、横走・縦走の
    駒は移動先、相駒のマスへ進入する場合は進入直前の隣接マス)。
    mover_cell と opp_cell は四方に隣接し、間の辺に壁がない前提。
    ・基本: 相駒から見て移動可能な四方のいずれか (盤内・辺に壁なし・
      空き)。自分のマスの方向は、自分のマスを通り抜けた真っ直ぐ
      後ろの空きマスだけが候補になる (自駒のマス自体には止まれない)。
      自駒以外の駒は通り抜けられない。
    ・強打: 自分の駒のある方向を除く3方へ、1マスでも2マスでも
      押し出せる (2マス目は、1マス目が空いていて辺に壁がない場合
      のみ)。自分の後ろの方向も同様に、自分の後ろと、その更に先の
      2マス目まで置ける。
    ・八方: 斜め1マスも可。角の経路が駒のあるマス (自駒のマスを含む)
      を通る場合は、その経路では斜めは開かない。加えて、自分の
      後ろのマスR1と、その左右 (自駒のマスから見た斜め後ろ) にも
      置ける (2026-12-09 本人の裁定で、R1の左右とBの斜め後ろの
      どちらもが置き先)。R1の左右の経路判定は、R1を通る経路
      (BからPを通り抜けてR1へ、そこから横へ) の辺だけで決める。
    候補が空なら、その相駒への接敵行為は出来ない (legal_actions 側で
    ずらし手そのものを生成しない)。"""
    out = []
    orr, occ = divmod(opp_cell, N)
    mrr, mcc = divmod(mover_cell, N)
    dr = mrr - orr  # 相駒から自駒への方向 (四方の単位ベクトル)
    dc = mcc - occ
    if (attrs >> ATK) & 1:
        for drr, dcc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (drr, dcc) == (dr, dc):
                continue  # 自分の駒のある方向は押し出しの対象外
            cur = opp_cell
            for _step in range(2):
                cr, cc = divmod(cur, N)
                nr, nc = cr + drr, cc + dcc
                if not (0 <= nr < N and 0 <= nc < N):
                    break
                t = nr * N + nc
                if walls & _edge_bit(min(cur, t), max(cur, t)):
                    break
                if t in pieces:
                    break  # 他の駒があるマスには止まれず、通り抜けもできない
                out.append(t)
                cur = t
        # 自分の後ろと、その更に先の2マス目 (自分のマスは通り抜ける)
        br, bc = mrr + dr, mcc + dc
        if 0 <= br < N and 0 <= bc < N:
            b = br * N + bc
            if b not in pieces and not (
                    walls & _edge_bit(min(mover_cell, b), max(mover_cell, b))):
                out.append(b)
                br2, bc2 = br + dr, bc + dc
                if 0 <= br2 < N and 0 <= bc2 < N:
                    b2 = br2 * N + bc2
                    if b2 not in pieces and not (
                            walls & _edge_bit(min(b, b2), max(b, b2))):
                        out.append(b2)
    else:
        for nb, bit in NB[opp_cell]:
            if walls & bit:
                continue
            if nb in pieces:
                if nb == mover_cell:
                    # 自分のマスは通り抜けられる (止まれない)。
                    # 真っ直ぐ後ろの空きマスが候補になる。
                    br, bc = mrr + dr, mcc + dc
                    if 0 <= br < N and 0 <= bc < N:
                        t = br * N + bc
                        if t not in pieces and not (
                                walls & _edge_bit(min(nb, t), max(nb, t))):
                            out.append(t)
                continue
            out.append(nb)
    if (attrs >> CHG) & 1:
        for t, a1, a2, b1, b2, va, vb in DIAG2[opp_cell]:
            if t in pieces:
                continue
            # 角のマスに駒がいる経路は塞がれる (自駒のマスも含む)
            route_a = (not (walls & a1)) and (not (walls & a2)) and (va not in pieces)
            route_b = (not (walls & b1)) and (not (walls & b2)) and (vb not in pieces)
            if route_a or route_b:
                out.append(t)
        # 自分の斜め後ろ (R1の左右): 自駒のマスから見て、相駒と反対側
        # の斜め。ver.3.1 + 2026-12-09 本人の裁定: この配置の壁による
        # 可否は、R1を通る経路 (BからPを通り抜けてR1へ、そこから横へ)
        # の辺だけで決まる。角の二経路のうち、R1を中間マスとする経路
        # だけを数え、R1を経由しない側の経路では開かない。
        r1_cell = (mrr + dr) * N + (mcc + dc)
        for t, a1, a2, b1, b2, va, vb in DIAG2[mover_cell]:
            tr, tc = divmod(t, N)
            if dr != 0:
                if tr - mrr != dr:
                    continue
            elif tc - mcc != dc:
                continue
            if t in pieces:
                continue
            route_a = (not (walls & a1)) and (not (walls & a2)) and (va not in pieces)
            route_b = (not (walls & b1)) and (not (walls & b2)) and (vb not in pieces)
            if va == r1_cell:
                ok = route_a
            elif vb == r1_cell:
                ok = route_b
            else:
                ok = route_a or route_b
            if ok:
                out.append(t)
    return out

def synth_mid(src, dest):
    """合成の受け手が与え手から直線2マス先 (LONG2) にいる場合に、
    与え手が受け手へ1マス近づく先 (間のマス) を返す。それ以外は
    None (与え手は元のマスに留まる)。ver.2.16/2.17 で確定した形で、
    壁設置の基準位置もその間のマスになる。"""
    if src is None or dest is None or src == dest:
        return None
    for m, _b1, _b2, d2, _ax in LONG2[src]:
        if d2 == dest:
            return m
    return None

# ---------------- 合成 ----------------

def can_synth(giver, receiver):
    # ver.1.4 裁定 (2026-11-30 本人):
    # ・与えることができるのは、まだ［強化］されていない基本駒だけ
    #   (一度も受けておらず、一度も与えていない駒)。上位駒は与えられない。
    # ・与えるのは一度だけ、しかも元の能力のみ (apply_action 側で base のみ渡す)。
    # ・［強化］を行った駒は、再度［強化］することも、されることもできない。
    # ・受けられるのは2回まで、能力は3つが限度。
    if giver[3]:
        return False  # 与えられるのは一度だけ
    if giver[2] != (1 << giver[1]):
        return False  # 受けたことのある駒 (上位・超越) は与えられない
    if receiver[3]:
        return False  # 一度与えた駒は受け取ることもできない
    if bin(receiver[2]).count("1") >= 3:
        return False  # 受け取りは2回まで、能力3つが限度
    if (giver[4] >> receiver[1]) & 1:
        return False  # 一度合成に関わった駒同士はそれ以上合成できない
    if (receiver[4] >> giver[1]) & 1:
        return False
    return True

# ---------------- 壁 ----------------

def _wall_subsets(open_bits, maxn):
    opts = [0]
    if maxn >= 1:
        opts.extend(open_bits)
    if maxn >= 2:
        for i in range(len(open_bits)):
            for j in range(i + 1, len(open_bits)):
                opts.append(open_bits[i] | open_bits[j])
    return opts

_FOUL_CACHE = {}

def is_foul_walls(walls, vents_mask):
    """その壁配置で全ての呼吸点が同時に消滅するか (反則負けになるか)"""
    key = (walls, vents_mask)
    r = _FOUL_CACHE.get(key)
    if r is not None:
        return r
    _comp, _sizes, vc = components(walls, vents_mask)
    foul = True
    for v in VENT_CELLS:
        if (vents_mask >> v) & 1:
            if vc[_comp[v]] >= 2:
                foul = False
                break
    _FOUL_CACHE[key] = foul
    return foul

# ---------------- 合法手 ----------------

def legal_actions(state, side, exclude_foul=False):
    """action = (src, dest, disp, pre_bit, wall_bits)
       dest = 自駒の最終位置 (通常の移動は移動先、合成は受け手のマス、
              ずらしは相駒のあったマス)
       disp = -1: ずらし無し / -2: 合成 (dest は受け手のマス)
              >=0: ずらし (disp = ずらす相駒のマス * 49 + ずらし先)
       ver.3.1 の接敵モデル (2026-12-09 本人自身の正本):
       ・接敵とは、相駒をずらせる状態のことで、ずらしを行う時に
         成立する。相駒に隣接しただけでは接敵にならない。
       ・通常の駒は移動とずらしが両立しない。ずらしは移動の代わりに
         行うもので、その場で隣接している相駒をずらす (任意)。
       ・横走・縦走の能力を持つ駒 (白駒) も、隣接した相駒に対しては
         通常の駒と全く同じ接敵になる (現在地が接敵位置P)。
       ・白駒だけの特例: 相駒が軸方向の直線2マス先にいて、間のマスが
         空きで間の2辺に壁がない場合は、まず1マス移動して隣接し
         (そのマスがP)、通常の駒と同じにずらす。移動とずらしが
         両立するのはこの形のみであり、接近して接敵する場合は
         必ずずらしを伴う。ただし、間のマスへの単独の移動は通常の
         移動として別に生成する (2026-12-09 本人裁定: 白駒であって
         も、接敵しない単なる1マス移動は可能。接近が成立する配置
         でも、間のマスは候補から消えない)。
       ・「爆」を持つ白駒の接近 (ver.3.12): 間の2辺に壁がある場合は、
         跳躍ではなく壁の破壊として接近する。2つの辺の壁を同時に
         破壊して間のマスへ進み、ずらし先は破壊後の盤面で計算する。
       ・ずらし先は P・B・R1/R2 の規則どおり (Pには置けない。後ろは
         R1、《強打》はR2まで、《八方》はR1とその左右とBの斜め後ろも)。
       ・ずらした後、自駒は相駒のあったマスにいる。壁設置は
         そのマスの四方から判定する (全ての駒に共通)。
       ・接敵が可能なのは、接敵した駒を実際に移動させられる時だけ
         である。ずらし先が1つも無い相駒については、ずらし手を
         生成しない。
       ・通常の駒 (隣接した白駒を含む) のずらしは任意であり、
         接敵していても「ずらさない」手が常に存在する。
       ・接敵とずらし先の判定は、先壁を置いた後の盤面 (w1) で行う
         (自駒と相駒の間の辺に先壁を置けば、その相駒とは接して
         いないことになる)。
       ・《跳走》 (ビット7、基本駒) は、通常の移動範囲内であれば
         移動先との間に壁があっても、その壁を破壊せずに越えて
         移動できる。移動先に相手の駒がいる場合は相手の駒を
         ずらせるが、壁がある方向 (自駒の真後ろ) へは相手の駒を
         移動できない。活動不能領域へは移動できない。合成で
         「跳」の性質を得た駒も同じ跳躍ができる。加えて、桂馬
         (ナイト) の動き (縦2マス・横1マス、または横2マス・
         縦1マスのL字) でも移動でき、途中の壁や駒に関係なく
         跳ぶ。着地の判定は跳び越えと同じ扱い。「爆」の性質も
         持つ場合は、縦横の移動では跳躍が爆に上書きされて壁を
         破壊して進むが、桂馬の動きでは壁を破壊しない
         (2026-12-10 本人の裁定による最終設計)。
       ・基本の跳走 (「跳」の性質だけを持つ駒) の弱体化 (2026-12-10
         本人の裁定、ver.3.14): 四方への1マス移動はできず、移動は
         桂馬の動きだけ。隣接した相手の駒への接敵 (その場のずらし
         と、壁を越えて入る進入) もできない。ずらしの仕組み自体は
         従来どおりで、桂馬の着地で相手の駒をずらす場合のずらし先
         も従来どおり。ただし、ずらし先 (壁がなく駒もない場所) が
         1つも無い相手の駒は、桂馬の着地でずらす対象として選べ
         ない。壁の設置1枚と、合成の受け手は従来どおり。合成の
         与え手は特殊で、跳走は移動せず、受け手は跳走から桂馬の
         動きで届くマスにいる味方に限る。与えると受け手が「跳」
         を得て、与え手の跳走は元のマスに留まり、駒数は減ら
         ない。その後の壁設置は通常どおり。通常の合成との違い
         は、与え手が受け手のマスへ移動しようとしない点だけで
         ある。"""
    pieces, walls, _vents, _t0, _t1, _turn = state
    acts = []
    for src, p in pieces.items():
        if p[0] != side:
            continue
        attrs = p[2]
        has_cor = (attrs >> COR) & 1
        has_cnt = (attrs >> CNT) & 1
        # 横走・縦走の駒は移動とずらしが両立する (通常の駒は代わり)
        has_long = ((attrs >> DEF) & 1) or ((attrs >> ARM) & 1)
        has_jump = (attrs >> CHO) & 1
        has_bak = (attrs >> BAK) & 1
        # 基本の跳走 (「跳」の性質だけを持つ駒) の弱体化 (2026-12-10
        # 本人の裁定、ver.3.14): 四方への1マス移動ができず、移動は
        # 桂馬の動きだけ。隣接した相手の駒への接敵 (ずらし) も
        # できない。合成して別の性質を得た駒 (跳を含む上位駒) は、
        # 四方1マスの移動 (跳躍つき)・接敵・与え手が通常どおり
        # できる。壁の設置1枚と、合成の受け手は従来どおり。
        # 合成の与え手は特殊で、受け手は桂馬の動きで届くマスに
        # いる味方に限られる (下の桂馬の処理で生成する)。与えた
        # 跳走は移動せず元のマスに留まり、駒数は減らない。
        pure_jump = (attrs == (1 << CHO))
        maxpost = 2 if has_cnt else 1
        pre_opts = [0]
        if has_cor:
            for _nb, bit in NB[src]:
                if not (walls & bit):
                    pre_opts.append(bit)
        nb_src = {nb for nb, _bit in NB[src]}
        for pre in pre_opts:
            w1 = walls | pre
            pre_n = 1 if pre else 0
            post_max = min(maxpost, 2 - pre_n) if has_cor else maxpost
            # ずらし候補 (opp -> ずらし先の集合)。参照マス (接敵の
            # 基準になる自駒の位置) ごとに集め、結果の盤面が同じに
            # なる手は1つにまとめる。
            disp_map = {}

            def add_disp(ref, opp, dwalls=None):
                if dwalls is None:
                    dwalls = w1
                if ref == src:
                    ref_pieces = pieces
                else:
                    ref_pieces = dict(pieces)
                    del ref_pieces[src]
                    ref_pieces[ref] = p
                ts = disp_targets(ref_pieces, dwalls, ref, opp, attrs)
                if ts:
                    disp_map.setdefault(opp, set()).update(ts)

            # 直線2マス先の相駒への接近 (1マス移動+ずらし) を生成
            # する。間のマスへの単独の移動は、通常の移動先として
            # 下の dest ループで別に生成される (2026-12-09 裁定)。
            if has_long:
                for mid, b1, b2, d2, ax in LONG2[src]:
                    if ax == 'v' and not (attrs >> DEF) & 1:
                        continue
                    if ax == 'h' and not (attrs >> ARM) & 1:
                        continue
                    q = pieces.get(d2)
                    if q is None or q[0] == side:
                        continue
                    if mid in pieces:
                        continue
                    if (w1 & b1) or (w1 & b2):
                        if has_bak:
                            # 「爆」を持つ白駒の接近 (ver.3.12 の
                            # 裁定): 跳躍は爆に上書きされるため、
                            # 接近も壁の破壊として処理する。間の
                            # 2つの辺の壁を同時に破壊して間のマスへ
                            # 進み、通常のずらしを行う。ずらし先は
                            # 破壊後の盤面で計算する (破壊そのものは
                            # apply_action 側の _bak_bits が行う)。
                            destroyed_app = (b1 | b2) & walls
                            add_disp(mid, d2, w1 & ~destroyed_app)
                            continue
                        if not has_jump:
                            continue
                        # 《跳走》の接近: 壁があっても跳んで近づける。
                        # ただし活動不能領域の相駒は対象にしない。
                        _comp, _sz, _vc = components(w1, _vents)
                        if _vc[_comp[d2]] < 2:
                            continue
                    # 接近: 間のマスへ1マス移動した状態 (自駒が間の
                    # マスにいる配置) で、通常の駒と同じにずらし先を
                    # 計算する。ずらし先は必ず1つ以上ある (R1 = 元の
                    # マスが空いている) が、判定は通常どおり行う。
                    add_disp(mid, d2)

            for dest in move_dests(w1, pieces, src, attrs, _vents):
                occ = pieces.get(dest) if dest != src else None
                if pure_jump and dest != src:
                    # 基本の跳走は四方1マスへは移動できない
                    # (ver.3.14 の裁定)。隣接する味方への合成の
                    # 与え手にもなれない (与え手は桂馬の範囲の
                    # 味方に限られ、下の桂馬の処理が担当する)。
                    # その場に留まる手と、桂馬の手だけが残る。
                    continue
                if occ is not None and occ[0] == side:
                    # 合成: 原則として与え手は元のマスに留まり、壁は
                    # 移動元 (src) の四方に置く。ただし受け手が直線
                    # 2マス先の場合は、与え手は間のマスへ1マス近づき、
                    # 壁設置の基準位置もその間のマスになる。
                    # 与え手の可否は通常の can_synth に従う。合成で
                    # 能力を得た駒 (爆を持つ白駒を含む) は、直線
                    # 2マス先への合成の例外でも与え手になれない
                    # (2026-12-10 本人の確認。第7節の従来どおりの
                    # 制限で、受け手にはなれる)。両辺破壊の処理
                    # (_bak_bits) 自体は維持する。
                    ok_synth = can_synth(p, occ)
                    if ok_synth:
                        mid = synth_mid(src, dest)
                        base = mid if mid is not None else src
                        # 爆で破壊した辺は開いた扉として扱い、基準
                        # 位置の四方に含まれれば壁設置の候補に入る
                        # (2026-12-10 本人の裁定)
                        destroyed = _bak_bits(walls, p, src, dest, -2)
                        open_bits = [bit for _nb, bit in NB[base]
                                     if not (w1 & bit) or (destroyed & bit)]
                        for wb in _wall_subsets(open_bits, post_max):
                            acts.append((src, dest, -2, pre, wb))
                    continue
                if occ is not None:
                    # 相駒のマスは移動先にならない。隣接する相駒は
                    # 通常のずらし (下) が、直線2マス先の相駒は接近の
                    # ずらし (上) が担当する。
                    continue
                # 空きマスへの移動 (その場待機を含む)。接近が成立する
                # 間のマスも、単独の移動先としてここで生成される
                # (2026-12-09 裁定)。移動先で相駒に
                # 隣接しても、それだけでは接敵にならない (ver.3.1)。
                # 爆で破壊した辺は開いた扉として扱い、移動先の
                # 四方に含まれれば壁設置の候補に入る (2026-12-10
                # 本人の裁定)。2マス移動では目的地に接する辺
                # (間のマスと目的地の間の辺) だけが対象になり、
                # 出発点と間のマスの間の辺は含まれない。
                destroyed = _bak_bits(walls, p, src, dest, -1)
                open_bits = [bit for _nb, bit in NB[dest]
                             if not (w1 & bit) or (destroyed & bit)]
                wsubs = _wall_subsets(open_bits, post_max)
                for wb in wsubs:
                    acts.append((src, dest, -1, pre, wb))

            if (attrs >> BAK) & 1:
                # 《爆壁》: 元から壁のある辺を破壊して隣接マスへ進める
                # (ver.2.14 変更点、本人の裁定)。進む先に駒がある場合も
                # 移動でき、自軍の駒なら合成判定 (通常の合成と同じ)、
                # 相手の駒なら接敵として扱い、そのマスへ入って相手の
                # 駒を通常のずらしの規則でずらす。ずらし先が無ければ、
                # その移動自体を選べない。壁の破壊は apply_action 側で
                # 行う (合成の場合は、破壊して進む先への合成として
                # 辺の壁を取り除く)。
                for nb, bit in NB[src]:
                    if not (walls & bit):
                        continue
                    occ = pieces.get(nb)
                    if occ is not None and occ[0] == side:
                        if can_synth(p, occ):
                            open_bits = [b for _n, b in NB[src]
                                         if not (w1 & b)]
                            if bit not in open_bits:
                                # 破壊した辺は開いた扉として扱う
                                open_bits.append(bit)
                            for wb in _wall_subsets(open_bits, post_max):
                                acts.append((src, nb, -2, pre, wb))
                        continue
                    if occ is not None:
                        # 接敵として扱い、《爆壁》が立っているマスを
                        # 接敵位置Pとして、通常のずらしの規則
                        # (disp_targets) で相手の駒をずらす (ver.3.1
                        # 第4部)。判定は、破壊した壁を取り除いた後の
                        # 盤面で行う。ずらし先が無い場合は、その移動
                        # 自体を選べない。
                        w_entry = w1 & ~bit
                        ts = disp_targets(pieces, w_entry, src, nb, attrs)
                        if ts:
                            disp_map.setdefault(nb, set()).update(ts)
                        continue
                    open_bits = [b for _n, b in NB[nb] if not (w1 & b)]
                    if bit not in open_bits:
                        # 破壊した辺は開いた扉として扱う
                        open_bits.append(bit)
                    for wb in _wall_subsets(open_bits, post_max):
                        acts.append((src, nb, -1, pre, wb))
            if has_jump and not has_bak and not pure_jump:
                # 《跳走》: 壁の向こうの相駒へ跳んで入り、相手の駒を
                # ずらす (正本 ver.3.7 第4部)。壁は破壊しない。
                # 基本の跳走は隣接した相手に何もできないため、この
                # 進入も対象外 (ver.3.14 の裁定)。
                # 「爆」も持つ場合は跳躍が爆に上書きされ、進入は
                # 上の《爆壁》の処理 (壁を破壊して入る) が担当する。空き
                # マスへの跳躍と自軍の駒への合成は dest ループが
                # 担当する。ずらし先は通常どおり disp_targets で
                # 決めるが、壁がある方向 (自駒の真後ろ = その壁を
                # 越える先) へは相手の駒を移動できないため、その
                # 候補は除く。活動不能領域の相駒は対象にしない。
                for nb, bit in NB[src]:
                    if not (w1 & bit):
                        continue
                    q = pieces.get(nb)
                    if q is None or q[0] == side:
                        continue
                    _comp, _sz, _vc = components(w1, _vents)
                    if _vc[_comp[nb]] < 2:
                        continue
                    ts = disp_targets(pieces, w1, src, nb, attrs)
                    behind1 = 2 * src - nb
                    behind2 = 3 * src - 2 * nb
                    ts = [t for t in ts if t != behind1 and t != behind2]
                    if ts:
                        disp_map.setdefault(nb, set()).update(ts)
            if has_jump:
                # 《跳走》の桂馬 (ナイト) の動き (2026-12-10 本人の
                # 裁定で確定した最終設計): 縦2マス・横1マス、または
                # 横2マス・縦1マスのL字のマスへ、途中の壁や駒に
                # 関係なく跳ぶ。着地の判定は跳び越えと同じ扱い
                # (相手の駒がいれば通常のずらし、自軍の駒なら通常
                # の合成判定、活動不能領域へは移動できない)。
                # 「爆」を持っていても、桂馬の動きでは壁を破壊
                # しない (破壊は縦横の移動だけに付く)。
                sr, sc = divmod(src, N)
                _comp, _sz, _vc = components(w1, _vents)
                for dr, dc in KNIGHT_OFFS:
                    nr, nc = sr + dr, sc + dc
                    if not (0 <= nr < N and 0 <= nc < N):
                        continue
                    t = nr * N + nc
                    occ = pieces.get(t)
                    if occ is not None and occ[0] == side:
                        # 合成の受け手。基本の跳走が与え手になるのは
                        # この形だけ (受け手は桂馬で届く味方に限る。
                        # 与えた跳走は元のマスに留まる。ver.3.14)。
                        if can_synth(p, occ):
                            open_bits = [b for _n, b in NB[src]
                                         if not (w1 & b)]
                            for wb in _wall_subsets(open_bits, post_max):
                                acts.append((src, t, -2, pre, wb))
                        continue
                    if _vc[_comp[t]] < 2:
                        continue  # 活動不能領域へは移動できない
                    if occ is not None:
                        ts = _knight_disp_targets(pieces, w1, t, attrs)
                        if ts:
                            disp_map.setdefault(t, set()).update(ts)
                        continue
                    open_bits = [b for _n, b in NB[t] if not (w1 & b)]
                    for wb in _wall_subsets(open_bits, post_max):
                        acts.append((src, t, -1, pre, wb))
            # 通常のずらし: ずらしは移動の代わり。その場で隣接する
            # 相駒だけが対象になる。白駒 (横走・縦走) も、隣接した
            # 相駒に対しては通常の駒と全く同じ接敵になるため、
            # 全ての駒が対象になる (ver.3.1)。ただし基本の跳走は、
            # 隣接した相手の駒への接敵ができない (ver.3.14 の裁定)。
            if not pure_jump:
                for nb, bit in NB[src]:
                    if w1 & bit:
                        continue
                    q = pieces.get(nb)
                    if q is not None and q[0] != side:
                        add_disp(src, nb)
            # ずらし手: 自駒は相駒のあったマスへ移動し、壁設置は
            # そのマスの四方から判定する。
            for opp, ts in disp_map.items():
                open_bits = [bit for _nb, bit in NB[opp] if not (w1 & bit)]
                if has_bak:
                    # 爆で破壊して入った・接近した場合、破壊した
                    # 辺は開いた扉として扱い、入ったマス (opp) の
                    # 四方に含まれる辺は壁設置の候補に入れる
                    # (2026-12-10 本人の裁定。隣接の進入では間の
                    # 辺、接近では間のマスと相駒の間の辺がこれに
                    # 当たる。出発点と間のマスの間の辺は opp の
                    # 四方に含まれないため候補に入らない)
                    destroyed = _bak_bits(walls, p, src, opp, 1)
                    if destroyed:
                        opp_bits = {bit for _nb, bit in NB[opp]}
                        _d = destroyed
                        while _d:
                            _low = _d & -_d
                            if _low in opp_bits and _low not in open_bits:
                                open_bits.append(_low)
                            _d ^= _low
                wsubs = _wall_subsets(open_bits, post_max)
                for t in ts:
                    for wb in wsubs:
                        acts.append((src, opp, opp * (N * N) + t, pre, wb))
    if exclude_foul:
        def _eff_walls(a):
            pp = pieces.get(a[0])
            destroyed = _bak_bits(walls, pp, a[0], a[1], a[2]) \
                if pp is not None else 0
            return (walls & ~destroyed) | a[3] | a[4]
        filtered = [a for a in acts
                    if not is_foul_walls(_eff_walls(a), state[2])]
        if filtered:
            acts = filtered
    return acts

# ---------------- 生存確認・適用 ----------------

def settle(pieces, walls, vents_mask, t0, t1):
    comp, _sizes, vc = components(walls, vents_mask)
    gone = [v for v in VENT_CELLS if (vents_mask >> v) & 1 and vc[comp[v]] <= 1]
    if gone:
        for v in gone:
            vents_mask &= ~(1 << v)
    captured = []
    dead = [cell for cell in pieces if vc[comp[cell]] < 2]
    # 全ての呼吸点が消滅した場合は、呼吸点から切り離されて取り除か
    # れる駒を取った数に数えない (ver.2.7 第8節。反則負けが優先する)
    credit = vents_mask != 0
    for cell in dead:
        p = pieces.pop(cell)
        captured.append((cell, p))
        if credit:
            if p[0] == 0:
                t1 += 1
            else:
                t0 += 1
    return pieces, vents_mask, t0, t1, captured, gone

def apply_action(state, side, action):
    pieces, walls, vents_mask, t0, t1, _turn = state
    src, dest, disp, pre, wb = action
    pieces = dict(pieces)
    p = pieces[src]
    if disp == -2:  # 合成: 属性を受け手へ与える (与えた側は失わない)。
        # 原則として与え手は元のマスに留まるが、受け手が直線2マス先の
        # 場合は、与え手は受け手へ1マス近づいた間のマスへ移動して、
        # そのマスから与える (ver.2.16/2.17、スペース側と同形)。
        # 基本の跳走が与え手の場合も、この原則どおり元のマスに
        # 留まる (ver.3.14: 受け手が桂馬の範囲の味方に限られる点
        # だけが通常と違い、駒数は減らない。生成側で受け手を
        # 桂馬の範囲に限っているため、ここでの扱いは通常と同じ)。
        r = pieces[dest]
        pieces[dest] = (r[0], r[1], r[2] | (1 << p[1]), r[3], r[4] | (1 << p[1]))
        giver = (p[0], p[1], p[2], 1, p[4] | (1 << r[1]))
        mid = synth_mid(src, dest)
        if mid is not None:
            del pieces[src]
            pieces[mid] = giver
        else:
            pieces[src] = giver
    elif disp >= 0:  # ずらし (ver.2.1): 相駒が opp から t へ動き、
        # 自駒は相駒のあったマス (dest = opp) へ移動する
        opp, t = divmod(disp, N * N)
        e = pieces.pop(opp)
        del pieces[src]
        pieces[t] = e
        pieces[dest] = p
    elif dest != src:
        del pieces[src]
        pieces[dest] = p
    # 《爆壁》が壁を破壊して進む: 移動の形によらず一律に、経路の
    # 辺の壁が取り除かれる (隣接1マスは1本、2マス移動は2本まで。
    # 2026-12-10 本人の裁定)。破壊した辺は開いた扉として扱い、
    # その出番の壁設置 (wb) で作り直した場合は壁として残る
    # (同じく 2026-12-10 本人の裁定)。
    walls2 = (walls & ~_bak_bits(walls, p, src, dest, disp)) | pre | wb
    pieces, vents_mask, t0, t1, captured, gone = settle(pieces, walls2, vents_mask, t0, t1)
    nstate = (pieces, walls2, vents_mask, t0, t1, 1 - side)
    return nstate, captured, gone

# ---------------- 硬直解消 (第2部、ver.3.1 で新設。発動条件 (4) は ver.3.5 で追加) ----------------

# 線通路: 呼吸点 (2,2) (2,6) (6,6) (6,2) を4隅として中央の呼吸点
# (4,4) を囲む正方形のマスの列 ( (列,行) は正本の1始まり表記を
# 0始まりに直したもの)。この順に環状に隣り合う16マス。
LINE_CELLS = []
for _c, _r in [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1),
               (5, 2), (5, 3), (5, 4), (5, 5),
               (4, 5), (3, 5), (2, 5), (1, 5),
               (1, 4), (1, 3), (1, 2)]:
    LINE_CELLS.append(_r * N + _c)
LINE_BITS = 0
for _i in range(len(LINE_CELLS)):
    _a = LINE_CELLS[_i]
    _b = LINE_CELLS[(_i + 1) % len(LINE_CELLS)]
    LINE_BITS |= _edge_bit(min(_a, _b), max(_a, _b))

def _bridges(walls):
    """開いた扉のうち、壁にすると盤面の連結が2つに分かれる扉 (橋) の
    一覧 [(a, b, bit)]。DFS の lowlink で求める。"""
    idx = [-1] * 49
    low = [0] * 49
    timer = [0]
    out = []

    def dfs(u, parent_bit):
        idx[u] = low[u] = timer[0]
        timer[0] += 1
        for v, bit in NB[u]:
            if walls & bit or bit == parent_bit:
                continue
            if idx[v] >= 0:
                low[u] = min(low[u], idx[v])
                continue
            dfs(v, bit)
            low[u] = min(low[u], low[v])
            if low[v] > idx[u]:
                out.append((u, v, bit))

    for s in range(49):
        if idx[s] < 0:
            dfs(s, 0)
    return out

def _side_cells(walls, start, banned_bit):
    seen = {start}
    stack = [start]
    while stack:
        cur = stack.pop()
        for nb, bit in NB[cur]:
            if bit != banned_bit and not (walls & bit) and nb not in seen:
                seen.add(nb)
                stack.append(nb)
    return seen

_RELEASE_CACHE = {}

def _corridor_ok(walls, u, v):
    """F区間が「通路」であること (2026-12-10 本人の指摘)。連続する
    2マス (u, v) の横側の4辺 (通路の向きに対して垂直な辺、u の
    両側2辺と v の両側2辺) が全て壁である場合に限り True。これで
    両端だけが出口になる。盤の外側の辺は元々通れないため、壁と
    同じ扱いにする (NB に無い方向は調べない)。"""
    perp = (-N, N) if v == u + 1 else (-1, 1)
    for cell in (u, v):
        nbs = dict(NB[cell])
        for d in perp:
            bit = nbs.get(cell + d)
            if bit is not None and not (walls & bit):
                return False
    return True

def _rooms_split_by_side(pieces, room_a, room_b):
    """正本 第2部 3.(4) (ver.3.5): 二つの部屋が両陣営で別れているか。
    各部屋に駒があり、各部屋の駒は一方の陣営のみで、二つの部屋の
    陣営が異なる場合に限り True。どちらかの部屋に両陣営の駒が
    混ざっている場合や、片方の部屋に駒が無い場合は False。"""
    sides_a = {pieces[c][0] for c in room_a if c in pieces}
    sides_b = {pieces[c][0] for c in room_b if c in pieces}
    return len(sides_a) == 1 and len(sides_b) == 1 and sides_a != sides_b

def _components_of(walls):
    """盤面全体の連結成分 (開いた扉で辿れるマスの集合) を求め、
    マス -> 成分番号 のリストを返す。"""
    comp = [-1] * 49
    cid = 0
    for s in range(49):
        if comp[s] >= 0:
            continue
        comp[s] = cid
        stack = [s]
        while stack:
            cur = stack.pop()
            for nb, bit in NB[cur]:
                if not (walls & bit) and comp[nb] < 0:
                    comp[nb] = cid
                    stack.append(nb)
        cid += 1
    return comp

def _split_release_ok(pieces, walls, alive):
    """正本 第2部 3.(b) 硬直解消b (ver.3.20 で ver.3.18 の (B) を
    置き換え): 二つの区画への分断による条件。条件は、盤面が既に
    二つの区画に分かれて区画を繋ぐ経路がないこと (区画が完全に
    切り離されていること) と、両陣営の駒の数が同数であることの
    2つだけである。生存呼吸点の数は条件ではない (発動する盤面
    では物理的に4つ以上になるという本人の観察であり、alive
    引数は呼び出し互換のために残しているだけで使わない)。
    b が発動するのは二つの区画がどちらも混ざっている盤面に
    限るため、各区画に両陣営の駒が少なくとも1つずつあることを
    ここで確認する (駒が混ざっていない盤面は separation_result
    が、片方だけが混合の盤面は blockade_result が、それぞれ先に
    判定する)。片方の区画に駒が無い場合 (駒のある区画が1つだけ
    の場合) は False。"""
    comp = _components_of(walls)
    by_comp = {}
    for cell, p in pieces.items():
        cc = by_comp.setdefault(comp[cell], [0, 0])
        cc[p[0]] += 1
    if len(by_comp) != 2:
        return False
    for cc in by_comp.values():
        if cc[0] == 0 or cc[1] == 0:
            return False
    n0 = sum(1 for p in pieces.values() if p[0] == 0)
    n1 = sum(1 for p in pieces.values() if p[0] == 1)
    return n0 == n1

def apply_release(state):
    """硬直解消 (第2部) の判定と適用。手番終了時の処理順序⑦として、
    ①〜⑥で勝敗が決まらなかった場合に限り呼び出すこと。
    発動条件は (A) と (b) の2通りで、どちらか一方を満たせば発動する。
    (A) F区間による条件 (硬直解消a): 生存呼吸点が4つまたは5つで、
    生存呼吸点の全てを2つのグループ (2+2、または3+2) に分けられ、
    その間を結ぶ全ての経路が1つのF区間 (橋になっている扉) のみを
    通り、かつ、そのF区間が通路であること (2マスの横側の4辺が全て
    壁であること、2026-12-10 本人の指摘)、かつ、そのF区間の扉を
    壁にした時にできる二つの部屋が両陣営で別れていること
    (条件 (4)、ver.3.5)。
    (b) 硬直解消b (ver.3.20 で ver.3.18 の (B) を置き換え): 盤面が
    既に二つの区画に完全に切り離され、二つの区画がどちらも混ざって
    いて、両陣営の駒の数が同数であること。生存呼吸点の数は条件では
    ない (発動する盤面では物理的に4つ以上になる)。
    効果: 線通路上の扉16本のうち壁がある扉の壁を全て取り除く。
    線通路上に壁が1枚も無い場合は発動しない。
    戻り値: (新しい state, 発動したかどうか)。駒・呼吸点・得点は
    変わらない (消滅した呼吸点は復活しない)。"""
    pieces, walls, vents_mask, t0, t1, turn = state
    # 条件 (4) は駒の配置と陣営に依存するため、キャッシュキーには
    # 駒の状態も含める。
    key = (walls, vents_mask, tuple(sorted(pieces.items())))
    cached = _RELEASE_CACHE.get(key)
    if cached is not None:
        if cached == 0:
            return state, False
        return (pieces, cached, vents_mask, t0, t1, turn), True
    alive = [v for v in VENT_CELLS if (vents_mask >> v) & 1]
    new_walls = 0
    if len(alive) in (4, 5):
        for u, v, bit in _bridges(walls):
            if not _corridor_ok(walls, u, v):
                continue
            side = _side_cells(walls, u, bit)
            cnt = sum(1 for x in alive if x in side)
            other = len(alive) - cnt
            if min(cnt, other) != 2 or max(cnt, other) != len(alive) - 2:
                continue
            other_side = _side_cells(walls, v, bit)
            if not _rooms_split_by_side(pieces, side, other_side):
                continue
            if walls & LINE_BITS:
                new_walls = walls & ~LINE_BITS
            break
    if not new_walls and _split_release_ok(pieces, walls, alive):
        # 硬直解消b (ver.3.20): 完全に切り離された二つの区画 +
        # 両区画とも混合 + 駒数同数。効果は (A) と同じ (線通路の
        # 壁の全除去)。生存呼吸点の数は条件ではないため、この判定は
        # (A) の呼吸点数の前提の外で行う。
        if walls & LINE_BITS:
            new_walls = walls & ~LINE_BITS
    _RELEASE_CACHE[key] = new_walls
    if not new_walls:
        return state, False
    return (pieces, new_walls, vents_mask, t0, t1, turn), True

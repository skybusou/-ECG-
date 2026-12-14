#!/usr/bin/env python3
# 追補11: eval11-summary.json (今回) と eval10-summary.json (追補10) の
# 最終章・奈落の数字を並べ、勝率の標準誤差・95%区間 (Wilson) を添える。
import json, math

def load(p):
    return json.load(open(p))

def pool(g, mode):
    out = None
    for k in sorted(g):
        if not k.startswith(f'ch4|{mode}|'):
            continue
        v = g[k]
        if out is None:
            out = json.loads(json.dumps(v))
        else:
            def add(d, s):
                for kk, vv in s.items():
                    if isinstance(vv, (int, float)):
                        d[kk] = d.get(kk, 0) + vv
                    elif isinstance(vv, dict):
                        add(d.setdefault(kk, {}), vv)
            add(out, {kk: v[kk] for kk in
                      ('games', 'stuck', 'turnsSum', 'focalWins', 'otherWins',
                       'greenWins', 'redWins', 'firstWins', 'sides')})
    return out

def wilson(x, n):
    if not n:
        return (0, 0, 0)
    p = x / n
    z = 1.96
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    se = math.sqrt(p * (1 - p) / n)
    return p, se, (c - h, c + h)

def pct(x, n, d=1):
    return f'{100*x/n:.{d}f}%' if n else '-'

for label, path in [('追補10', 'eval10-summary.json'), ('追補11', 'eval11-summary.json')]:
    g = load(path)
    print(f'\n===== {label} ({path}) =====')
    for rep in ['strong', 'defense', 'claw', 'combo']:
        a = g[f'ch4|ablate|{rep}|swap']
        f, o = a['sides']['focal'], a['sides']['other']
        p, se, ci = wilson(a['focalWins'], a['games'])
        print(f"{rep}: focalWin {a['focalWins']}/{a['games']}={pct(a['focalWins'],a['games'])} "
              f"SE={100*se:.2f}pt 95%CI={100*ci[0]:.1f}-{100*ci[1]:.1f}% "
              f"focalSel {f['narakuPlays']}/{f['narakuAliveTurns']}={pct(f['narakuPlays'],f['narakuAliveTurns'])} "
              f"otherSel {o['narakuPlays']}/{o['narakuAliveTurns']}={pct(o['narakuPlays'],o['narakuAliveTurns'])} "
              f"stuck={a['stuck']}")
    for mode in ['self', 'ablate']:
        a = pool(g, mode)
        f, o = a['sides']['focal'], a['sides']['other']
        p, se, ci = wilson(a['focalWins'], a['games'])
        print(f"[{mode} 合計] games={a['games']} stuck={a['stuck']} avgTurns={a['turnsSum']/a['games']:.2f} "
              f"focalWin {a['focalWins']}/{a['games']}={pct(a['focalWins'],a['games'])} "
              f"SE={100*se:.2f}pt 95%CI={100*ci[0]:.1f}-{100*ci[1]:.1f}%")
        for name, s in [('focal', f), ('other', o)]:
            ns = s['naraku']
            print(f"  {name}: turns={s['turns']} sel {s['narakuPlays']}/{s['narakuAliveTurns']}"
                  f"={pct(s['narakuPlays'],s['narakuAliveTurns'])} enhPlays={s['narakuEnhancedPlays']}"
                  f" stats={ns} playFalls own/foe={s['narakuPlayOwnFalls']}/{s['narakuPlayFoeFalls']}"
                  f" perSel own={s['narakuPlayOwnFalls']/max(1,s['narakuPlays']):.3f}"
                  f" foe={s['narakuPlayFoeFalls']/max(1,s['narakuPlays']):.3f}")
        # both sides (self の両側合計用)
        both = {}
        for s in (f, o):
            for kk, vv in s['naraku'].items():
                both[kk] = both.get(kk, 0) + vv
        plays = f['narakuPlays'] + o['narakuPlays']
        enh = f['narakuEnhancedPlays'] + o['narakuEnhancedPlays']
        print(f"  both: plays={plays} enh={enh} stats={both} "
              f"holeFallRate={pct(both['holeFalls'], both['holesCreated'], 2)}")

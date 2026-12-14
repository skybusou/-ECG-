// 追補13: eval13-out/ のチャンクJSONを合算し、構成ごとの表と合計を出す。
'use strict';
const fs = require('fs');
const path = require('path');
const dir = process.argv[2] || 'eval13-out';
const files = fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort();

function sumInto(dst, src) {
  for (const k in src) {
    if (typeof src[k] === 'number') dst[k] = (dst[k] || 0) + src[k];
    else if (src[k] && typeof src[k] === 'object') {
      if (!dst[k]) dst[k] = {};
      sumInto(dst[k], src[k]);
    }
  }
  return dst;
}
const groups = {};
for (const f of files) {
  const a = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
  const key = `ch${a.chapter}|${a.mode}|${a.swapReplace}|${a.narakuReplace || '-'}`;
  if (!groups[key]) {
    groups[key] = { chapter: a.chapter, mode: a.mode, swapReplace: a.swapReplace, narakuReplace: a.narakuReplace, chunks: 0 };
  }
  groups[key].chunks++;
  sumInto(groups[key], {
    games: a.games, stuck: a.stuck, turnsSum: a.turnsSum,
    focalWins: a.focalWins, otherWins: a.otherWins,
    greenWins: a.greenWins, redWins: a.redWins, firstWins: a.firstWins,
    focalFirstWins: a.focalFirstWins, focalFirstN: a.focalFirstN,
    focalSecondWins: a.focalSecondWins, focalSecondN: a.focalSecondN,
    sides: a.sides,
  });
}
const pct = (x, n) => n ? (100 * x / n).toFixed(1) + '%' : '-';
const se = n => n ? (100 * Math.sqrt(0.25 / n)).toFixed(1) : '-';
const per = (x, n, d) => n ? (x / n).toFixed(d == null ? 3 : d) : '-';
function bothSides(g) {
  const out = {};
  sumInto(out, g.sides.focal);
  sumInto(out, g.sides.other);
  return out;
}
function pool(list) {
  const out = { games: 0, stuck: 0, turnsSum: 0, focalWins: 0, greenWins: 0, firstWins: 0, sides: { focal: {}, other: {} } };
  for (const g of list) sumInto(out, {
    games: g.games, stuck: g.stuck, turnsSum: g.turnsSum, focalWins: g.focalWins,
    greenWins: g.greenWins, firstWins: g.firstWins, sides: g.sides,
  });
  return out;
}

const keys = Object.keys(groups).sort();
console.log(`chunks=${files.length}`);
for (const key of keys) {
  const g = groups[key];
  const b = bothSides(g);
  console.log(`\n== ${key} chunks=${g.chunks} games=${g.games} stuck=${g.stuck} avgTurns=${per(g.turnsSum, g.games, 2)} ` +
    `focalWin=${g.focalWins}/${g.games}=${pct(g.focalWins, g.games)} (SE~${se(g.games)}pt) ` +
    `greenWin=${pct(g.greenWins, g.games)} firstWin=${pct(g.firstWins, g.games)}`);
  for (const side of ['focal', 'other']) {
    const s = g.sides[side];
    console.log(`  ${side}: turns=${s.turns} moves=${JSON.stringify(s.moveTypes)} fallen=${s.fallenTotal}`);
    console.log(`    swap: aliveTurns=${s.swapAliveTurns} plays=${s.swapPlays} (${pct(s.swapPlays, s.swapAliveTurns)} of alive) enhPlays=${s.swapEnhancedPlays} ` +
      `grow=${JSON.stringify(s.grow)} playFalls own/foe=${s.swapPlayOwnFalls}/${s.swapPlayFoeFalls} ` +
      `window own/foe=${s.swapWindowOwnFalls}/${s.swapWindowFoeFalls} (complete=${s.swapWindowComplete})`);
    console.log(`    naraku: aliveTurns=${s.narakuAliveTurns} plays=${s.narakuPlays} (${pct(s.narakuPlays, s.narakuAliveTurns)} of alive) enhPlays=${s.narakuEnhancedPlays} ` +
      `stats=${JSON.stringify(s.naraku)} playFalls own/foe=${s.narakuPlayOwnFalls}/${s.narakuPlayFoeFalls} ` +
      `window own/foe=${s.narakuWindowOwnFalls}/${s.narakuWindowFoeFalls} (complete=${s.narakuWindowComplete})`);
  }
  console.log(`  both: swapPlays=${b.swapPlays} narakuPlays=${b.narakuPlays}`);
}

// 合計: 章×mode、さらに第4章は奈落が転重を置き換える構成とそうでない構成
console.log('\n===== POOLED =====');
for (const chapter of [3, 4]) {
  for (const mode of ['self', 'ablate']) {
    const list = keys.map(k => groups[k]).filter(g => g.chapter === chapter && g.mode === mode);
    if (!list.length) continue;
    const p = pool(list);
    const b = bothSides(p);
    console.log(`\nch${chapter} ${mode}: games=${p.games} stuck=${p.stuck} avgTurns=${per(p.turnsSum, p.games, 2)} ` +
      `focalWin=${p.focalWins}/${p.games}=${pct(p.focalWins, p.games)} (SE~${se(p.games)}pt) ` +
      `greenWin=${pct(p.greenWins, p.games)} firstWin=${pct(p.firstWins, p.games)}`);
    for (const side of ['focal', 'other']) {
      const s = p.sides[side];
      console.log(`  ${side}: turns=${s.turns} moves=${JSON.stringify(s.moveTypes)} fallen=${s.fallenTotal}`);
      console.log(`    swap plays=${s.swapPlays}/${s.swapAliveTurns}=${pct(s.swapPlays, s.swapAliveTurns)} enh=${s.swapEnhancedPlays} grow=${JSON.stringify(s.grow)}`);
      console.log(`    swap playFalls own/foe=${s.swapPlayOwnFalls}/${s.swapPlayFoeFalls} window=${s.swapWindowOwnFalls}/${s.swapWindowFoeFalls} complete=${s.swapWindowComplete}`);
      console.log(`    naraku plays=${s.narakuPlays}/${s.narakuAliveTurns}=${pct(s.narakuPlays, s.narakuAliveTurns)} enh=${s.narakuEnhancedPlays} stats=${JSON.stringify(s.naraku)}`);
      console.log(`    naraku playFalls own/foe=${s.narakuPlayOwnFalls}/${s.narakuPlayFoeFalls} window=${s.narakuWindowOwnFalls}/${s.narakuWindowFoeFalls} complete=${s.narakuWindowComplete}`);
    }
    console.log(`  both: swapPlays=${b.swapPlays} narakuPlays=${b.narakuPlays} grow=${JSON.stringify(b.grow)} naraku=${JSON.stringify(b.naraku)}`);
  }
}
for (const mode of ['self', 'ablate']) {
  for (const replacesSwap of [true, false]) {
    const list = keys.map(k => groups[k]).filter(g =>
      g.chapter === 4 && g.mode === mode && (g.narakuReplace === 'swap') === replacesSwap);
    if (!list.length) continue;
    const p = pool(list);
    console.log(`\nch4 ${mode} narakuReplaces=${replacesSwap ? 'swap' : 'other'}: games=${p.games} avgTurns=${per(p.turnsSum, p.games, 2)} ` +
      `focalWin=${p.focalWins}/${p.games}=${pct(p.focalWins, p.games)} (SE~${se(p.games)}pt)`);
    const f = p.sides.focal;
    console.log(`  focal naraku plays=${f.narakuPlays} stats=${JSON.stringify(f.naraku)}`);
  }
}
fs.writeFileSync('eval13-summary.json', JSON.stringify(groups, null, 1));
console.log('\nwrote eval13-summary.json');

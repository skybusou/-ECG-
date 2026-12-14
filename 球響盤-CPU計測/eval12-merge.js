// 追補12: eval12-out/ のチャンクJSONを mode ごとに合算して表示する。
'use strict';
const fs = require('fs');
const path = require('path');
const dir = process.argv[2] || 'eval12-out';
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
  const key = a.mode;
  if (!groups[key]) groups[key] = { mode: a.mode, chunks: 0 };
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
function wilson(x, n) {
  if (!n) return '-';
  const p = x / n, z = 1.96, den = 1 + z * z / n;
  const c = (p + z * z / (2 * n)) / den;
  const h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den;
  return `${(100 * (c - h)).toFixed(1)}-${(100 * (c + h)).toFixed(1)}%`;
}
function sideLine(name, s) {
  const refl = s.comboReflOwnTurn + s.comboReflFoeTurn;
  console.log(`  ${name}: turns=${s.turns} moves=${JSON.stringify(s.moveTypes)} fallen=${s.fallenTotal}`);
  console.log(`    combo: plays=${s.comboPlays}/${s.comboAliveTurns}=${pct(s.comboPlays, s.comboAliveTurns)} of alive, enhPlays=${s.comboEnhancedPlays}`);
  console.log(`    playFalls own/foe=${s.comboPlayOwnFalls}/${s.comboPlayFoeFalls} perPlay own=${per(s.comboPlayOwnFalls, s.comboPlays)} foe=${per(s.comboPlayFoeFalls, s.comboPlays)}`);
  console.log(`    windowFalls own/foe=${s.comboWindowOwnFalls}/${s.comboWindowFoeFalls} (complete=${s.comboWindowComplete}) perPlay foe=${per(s.comboWindowFoeFalls, s.comboPlays)}`);
  console.log(`    trapRefl ownTurn/foeTurn=${s.comboReflOwnTurn}/${s.comboReflFoeTurn} total=${refl} perPlay=${per(refl, s.comboPlays, 2)}`);
  console.log(`    wallFalls strict/active=${s.comboWallFallsStrict}/${s.comboWallFallsActive} perPlay=${per(s.comboWallFallsStrict, s.comboPlays)}/${per(s.comboWallFallsActive, s.comboPlays)}`);
}

console.log(`chunks=${files.length}`);
for (const mode of ['self', 'ablate', 'enh']) {
  const g = groups[mode];
  if (!g) continue;
  console.log(`\n== ch2 ${mode} chunks=${g.chunks} games=${g.games} stuck=${g.stuck} avgTurns=${per(g.turnsSum, g.games, 2)}`);
  console.log(`  focalWin=${g.focalWins}/${g.games}=${pct(g.focalWins, g.games)} (SE~${se(g.games)}pt, 95%CI ${wilson(g.focalWins, g.games)}) ` +
    `greenWin=${pct(g.greenWins, g.games)} firstWin=${pct(g.firstWins, g.games)} ` +
    `focalFirst=${g.focalFirstWins}/${g.focalFirstN} focalSecond=${g.focalSecondWins}/${g.focalSecondN}`);
  sideLine('focal', g.sides.focal);
  sideLine('other', g.sides.other);
  if (mode === 'self') {
    const both = {};
    sumInto(both, g.sides.focal);
    sumInto(both, g.sides.other);
    console.log('  [both sides]');
    sideLine('both', both);
  }
}
fs.writeFileSync('eval12-summary.json', JSON.stringify(groups, null, 1));
console.log('\nwrote eval12-summary.json');

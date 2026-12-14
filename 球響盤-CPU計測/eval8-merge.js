// 追補8: eval8.js のチャンクJSONを合算して要約を表示する (eval7-merge.js のコピー)。
// 使い方: node eval8-merge.js [eval8-out-<limit>]
'use strict';
const fs = require('fs');
const path = require('path');
const dir = process.argv[2] || 'eval7-out';
const files = fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort();
function addInto(dst, src) {
  for (const k of Object.keys(src)) {
    if (typeof src[k] === 'number') dst[k] = (dst[k] || 0) + src[k];
    else if (src[k] && typeof src[k] === 'object') { dst[k] = dst[k] || {}; addInto(dst[k], src[k]); }
  }
  return dst;
}
const groups = {};
for (const f of files) {
  const a = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
  const key = `${a.mode}-${a.replace}`;
  if (!groups[key]) groups[key] = { mode: a.mode, replace: a.replace, chunks: 0, agg: {} };
  groups[key].chunks++;
  addInto(groups[key].agg, a);
}
const pct = (x, n) => n ? (100 * x / n).toFixed(1) + '%' : '-';
const f2 = x => x.toFixed(2), f3 = x => x.toFixed(3);
for (const key of Object.keys(groups).sort()) {
  const { mode, replace, chunks, agg: a } = groups[key];
  const F = a.sides.focal, O = a.sides.other;
  const both = {};
  addInto(both, F); addInto(both, O);
  console.log(`\n=== ${mode} replace=${replace} chunks=${chunks} games=${a.games} stuck=${a.stuck} avgTurns=${f2(a.turnsSum / a.games)} ===`);
  console.log(`focalWins=${a.focalWins}/${a.games} (${pct(a.focalWins, a.games)}, SE~${(100 * Math.sqrt(0.25 / a.games)).toFixed(1)}pt) ` +
    `green=${pct(a.greenWins, a.games)} first=${pct(a.firstWins, a.games)} ` +
    `focalFirst=${a.focalFirstWins}/${a.focalFirstN} focalSecond=${a.focalSecondWins}/${a.focalSecondN}`);
  for (const [label, s] of [['focal', F], ['other', O], ['both', both]]) {
    console.log(`[${label}] turns=${s.turns} moveTypes=${JSON.stringify(s.moveTypes)} ` +
      `swapSel=${s.swapPlays}/${s.swapAliveTurns} (${pct(s.swapPlays, s.swapAliveTurns)} of swap-alive, ${pct(s.swapPlays, s.turns)} of turns) ` +
      `enhPlays=${s.swapEnhancedPlays}`);
    console.log(`  swaps=${s.swaps} perSwapPlay=${s.swapPlays ? f3(s.swaps / s.swapPlays) : '-'} perGame=${f3(s.swaps / a.games)} ` +
      `playsWithSwap=${s.swapPlaysWithSwap}/${s.swapPlays} (${pct(s.swapPlaysWithSwap, s.swapPlays)}) dist=${JSON.stringify(s.swapsPerPlayDist)}`);
    if (s.swaps) {
      console.log(`  receiverTypes=${JSON.stringify(s.receiverTypes)} attackerTypes=${JSON.stringify(s.attackerTypes)}`);
      console.log(`  recvEnh=${s.receiverEnhanced} atkEnh=${s.attackerEnhanced} powerEnhSwaps=${s.powerEnhancedSwaps} ` +
        `preAtkSpeedAvg=${f2(s.preAttackerSpeedSum / s.swaps)} preRecvSpeedAvg=${f2(s.preReceiverSpeedSum / s.swaps)} ` +
        `recvGapAvg=${f2(s.receiverGapSum / s.swaps)} atkGapAvg=${f2(s.attackerGapSum / s.swaps)}`);
    }
    console.log(`  swappedFallsSameTurn recvOwn=${s.swappedFallsReceiverOwn} recvFoe=${s.swappedFallsReceiverFoe} ` +
      `atkOwn=${s.swappedFallsAttackerOwn} atkFoe=${s.swappedFallsAttackerFoe}`);
    console.log(`  swapPlayFalls own=${s.swapPlayOwnFalls} foe=${s.swapPlayFoeFalls} ` +
      `(perPlay own=${s.swapPlays ? f3(s.swapPlayOwnFalls / s.swapPlays) : '-'} foe=${s.swapPlays ? f3(s.swapPlayFoeFalls / s.swapPlays) : '-'}) ` +
      `window own=${s.swapWindowOwnFalls} foe=${s.swapWindowFoeFalls} complete=${s.swapWindowComplete} clawFiredInSwapPlay=${s.swapPlayClawFired} fallenTotal=${s.fallenTotal}`);
  }
}

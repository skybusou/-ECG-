// 追補8 用の集計: eval8-out-<limit> のチャンクJSONから必要数字を正確に出す。
'use strict';
const fs = require('fs');
const path = require('path');
function addInto(dst, src) {
  for (const k of Object.keys(src)) {
    if (typeof src[k] === 'number') dst[k] = (dst[k] || 0) + src[k];
    else if (src[k] && typeof src[k] === 'object') { dst[k] = dst[k] || {}; addInto(dst[k], src[k]); }
  }
  return dst;
}
function load(dir) {
  const groups = {};
  for (const f of fs.readdirSync(dir).filter(x => x.endsWith('.json')).sort()) {
    const a = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
    const key = `${a.mode}-${a.replace}`;
    if (!groups[key]) groups[key] = { mode: a.mode, replace: a.replace, agg: {} };
    addInto(groups[key].agg, a);
  }
  return groups;
}
const REPS = ['strong', 'defense', 'claw', 'combo'];
const RED_BOTH = ['defense', 'claw'];   // 強打・連打が両方残る構成
const RED_ONE_GONE = ['strong', 'combo']; // 赤系の片方が転重に置き換わる構成
for (const L of process.argv.slice(2)) {
  const g = load(`eval8-out-${L}`);
  console.log(`\n########## limit=${L} ##########`);
  // self: both sides
  let sPlays = 0, sSwaps = 0, sPlaysWith = 0, sGames = 0;
  const selfPerRep = {};
  for (const rep of REPS) {
    const a = g[`self-${rep}`].agg;
    const both = {}; addInto(both, a.sides.focal); addInto(both, a.sides.other);
    selfPerRep[rep] = both;
    sPlays += both.swapPlays; sSwaps += both.swaps; sPlaysWith += both.swapPlaysWithSwap; sGames += a.games;
    console.log(`self ${rep}: games=${a.games} avgTurns=${(a.turnsSum / a.games).toFixed(2)} plays=${both.swapPlays} swaps=${both.swaps} perPlay=${(both.swaps / both.swapPlays).toFixed(3)} perGame=${(both.swaps / a.games).toFixed(3)} playsWith=${both.swapPlaysWithSwap}`);
  }
  console.log(`self TOTAL: games=${sGames} plays=${sPlays} swaps=${sSwaps} perPlay=${(sSwaps / sPlays).toFixed(3)} perGame=${(sSwaps / sGames).toFixed(3)} playsWith=${sPlaysWith}/${sPlays}`);
  // ablate: focal win rates
  let abWins = 0, abGames = 0;
  const abFocalPerRep = {};
  for (const rep of REPS) {
    const a = g[`ablate-${rep}`].agg;
    abFocalPerRep[rep] = a.sides.focal;
    abWins += a.focalWins; abGames += a.games;
    console.log(`ablate ${rep}: focalWins=${a.focalWins}/${a.games} (${(100 * a.focalWins / a.games).toFixed(1)}%) focalPlays=${a.sides.focal.swapPlays} focalSwaps=${a.sides.focal.swaps}`);
  }
  console.log(`ablate TOTAL: focalWins=${abWins}/${abGames} (${(100 * abWins / abGames).toFixed(1)}%, SE~${(100 * Math.sqrt(0.25 / abGames)).toFixed(1)}pt)`);
  // effective-side combined (self both + ablate focal)
  const eff = {};
  for (const rep of REPS) { addInto(eff, selfPerRep[rep]); addInto(eff, abFocalPerRep[rep]); }
  const falls = eff.swappedFallsReceiverOwn + eff.swappedFallsReceiverFoe + eff.swappedFallsAttackerOwn + eff.swappedFallsAttackerFoe;
  console.log(`effective combined: plays=${eff.swapPlays} swaps=${eff.swaps} perPlay=${(eff.swaps / eff.swapPlays).toFixed(3)} playsWith=${eff.swapPlaysWithSwap} (${(100 * eff.swapPlaysWithSwap / eff.swapPlays).toFixed(1)}%)`);
  console.log(`  preAtkSpeedAvg=${(eff.preAttackerSpeedSum / eff.swaps).toFixed(1)} gapAvg(recv+atk)=${((eff.receiverGapSum + eff.attackerGapSum) / (2 * eff.swaps)).toFixed(1)} recvGap=${(eff.receiverGapSum / eff.swaps).toFixed(1)} atkGap=${(eff.attackerGapSum / eff.swaps).toFixed(1)}`);
  console.log(`  swappedBallFallsSameTurn=${falls} (recvOwn=${eff.swappedFallsReceiverOwn} recvFoe=${eff.swappedFallsReceiverFoe} atkOwn=${eff.swappedFallsAttackerOwn} atkFoe=${eff.swappedFallsAttackerFoe}) / swaps=${eff.swaps}`);
  console.log(`  receiverTypes=${JSON.stringify(eff.receiverTypes)} attackerTypes=${JSON.stringify(eff.attackerTypes)}`);
  console.log(`  enhPlays=${eff.swapEnhancedPlays} powerEnhSwaps=${eff.powerEnhancedSwaps} recvEnh=${eff.receiverEnhanced} atkEnh=${eff.attackerEnhanced} clawFired=${eff.swapPlayClawFired}`);
  console.log(`  swapPlayFalls own=${eff.swapPlayOwnFalls} foe=${eff.swapPlayFoeFalls} (perPlay own=${(eff.swapPlayOwnFalls / eff.swapPlays).toFixed(3)} foe=${(eff.swapPlayFoeFalls / eff.swapPlays).toFixed(3)})`);
  // 赤系 analysis
  for (const [label, reps] of [['red-both-remain', RED_BOTH], ['red-one-gone', RED_ONE_GONE]]) {
    let p1 = 0, w1 = 0, p2 = 0, w2 = 0;
    for (const rep of reps) { p1 += selfPerRep[rep].swapPlays; w1 += selfPerRep[rep].swaps; p2 += abFocalPerRep[rep].swapPlays; w2 += abFocalPerRep[rep].swaps; }
    console.log(`  ${label}: self ${w1}/${p1}=${(w1 / p1).toFixed(3)}  ablateFocal ${w2}/${p2}=${(w2 / p2).toFixed(3)}  combined ${w1 + w2}/${p1 + p2}=${((w1 + w2) / (p1 + p2)).toFixed(3)}`);
  }
  // attacker types in red-both-remain configs (self, both sides)
  const rt = { strong: 0, defense: 0, claw: 0, combo: 0, swap: 0 };
  let rSwaps = 0;
  for (const rep of RED_BOTH) { addInto(rt, selfPerRep[rep].attackerTypes); rSwaps += selfPerRep[rep].swaps; }
  console.log(`  red-both self attackerTypes=${JSON.stringify(rt)} totalSwaps=${rSwaps} redAttackers=${rt.strong + rt.combo} (${rSwaps ? (100 * (rt.strong + rt.combo) / rSwaps).toFixed(0) : '-'}%)`);
}

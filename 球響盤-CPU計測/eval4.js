// 追補4 用の汎用対決スクリプト。
// 使い方: node eval4.js <games> <ballTypes> <seedBase> <label> <opp:heur|current> <K> <prune> [band3] [band4]
//   opp=heur    : 変種 (K/prune/band 指定の改善CPU) vs ヒューリスティック
//   opp=current : 変種 vs 現行CPU (K=6・上位5向き・band 0.05)
'use strict';
const { baselineCpu } = require('./policies.js');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const n = parseInt(process.argv[2] || '150', 10);
const ballTypes = parseInt(process.argv[3] || '3', 10);
const seedBase = parseInt(process.argv[4] || '700000', 10);
const label = process.argv[5] || 'eval4';
const opp = process.argv[6] || 'heur';
const K = parseInt(process.argv[7] || '6', 10);
const prune = parseInt(process.argv[8] || '5', 10);
const band3 = process.argv[9] !== undefined ? parseFloat(process.argv[9]) : 0.05;
const band4 = process.argv[10] !== undefined ? parseFloat(process.argv[10]) : 0.05;
const loseTol = process.argv[11] !== undefined ? parseFloat(process.argv[11]) : 0;
const mergeW = (process.argv[12] !== undefined && process.argv[12] !== '' && process.argv[12] !== 'null') ? parseFloat(process.argv[12]) : null;
const refineK = process.argv[13] !== undefined ? parseInt(process.argv[13], 10) : 0;
const refineTop = process.argv[14] !== undefined ? parseInt(process.argv[14], 10) : 4;

const variant = makeImprovedCpu({ K, prunePerBall: prune, band3, band4, loseTol, mergeW, refineK, refineTop });
const opponent = opp === 'current' ? makeImprovedCpu({ K: 6, prunePerBall: 5 }) : baselineCpu;

let vWins = 0, oWins = 0, stuck = 0, turnsSum = 0, vFirst = 0, vFirstN = 0, vSecond = 0;
const t0 = Date.now();
for (let i = 0; i < n; i++) {
  const vColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const policies = vColor === 'green' ? { green: variant, red: opponent } : { green: opponent, red: variant };
  const res = playGame(policies, { seed: seedBase + i, ballTypes, firstSide });
  if (res.stuck || !res.winner) { stuck++; continue; }
  turnsSum += res.turns;
  const vWon = res.winner === vColor;
  if (vWon) vWins++; else oWins++;
  if (firstSide === vColor) { vFirstN++; if (vWon) vFirst++; }
  else if (vWon) vSecond++;
}
const played = vWins + oWins;
console.log(`${label}: n=${n} (決着${played}, stuck=${stuck}, seeds ${seedBase}〜${seedBase + n - 1}) 変種 ${vWins}勝 / 相手(${opp}) ${oWins}勝 → 変種勝率 ${(vWins / Math.max(1, played) * 100).toFixed(1)}%`);
console.log(`  変種が先手 ${vFirst}/${vFirstN}, 後手 ${vSecond}/${played - vFirstN}, 平均ターン ${(turnsSum / Math.max(1, played)).toFixed(1)}, 時間 ${((Date.now() - t0) / 1000).toFixed(0)}s`);

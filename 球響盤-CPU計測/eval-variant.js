// 変種対決: 設定を変えた改善CPU vs 現行の改善CPU。
// 使い方: node eval-variant.js <games> <ballTypes> <variantBonus> <seedBase> <label> [forbidCombo]
//   variantBonus: ヒューリスティックの強打ボーナス (現行は 12)
//   forbidCombo: 'forbidCombo' を付けると「内円内に敵球なしの連打を禁止」変種になる
'use strict';
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const n = parseInt(process.argv[2] || '150', 10);
const ballTypes = parseInt(process.argv[3] || '3', 10);
const variantBonus = parseFloat(process.argv[4] || '0');
const seedBase = parseInt(process.argv[5] || '2000000', 10);
const label = process.argv[6] || 'variant';
const forbidCombo = process.argv[7] === 'forbidCombo';

const current = makeImprovedCpu({ K: 6, prunePerBall: 5 });
const variant = makeImprovedCpu({ K: 6, prunePerBall: 5, strongBonus: variantBonus, forbidComboWhenNoFoeInside: forbidCombo });
let vWins = 0, cWins = 0, stuck = 0, turnsSum = 0;
const t0 = Date.now();
for (let i = 0; i < n; i++) {
  const vColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const policies = vColor === 'green' ? { green: variant, red: current } : { green: current, red: variant };
  const res = playGame(policies, { seed: seedBase + i, ballTypes, firstSide });
  if (res.stuck || !res.winner) { stuck++; continue; }
  turnsSum += res.turns;
  if (res.winner === vColor) vWins++; else cWins++;
  if ((i + 1) % 50 === 0) console.log(`  ...${i + 1}/${n} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
}
const played = vWins + cWins;
console.log(`${label}: n=${n} (決着${played}, stuck=${stuck}) 変種(強打+${variantBonus}${forbidCombo ? ', 連打空振り禁止' : ''}) ${vWins}勝 / 現行 ${cWins}勝 → 変種勝率 ${(vWins / Math.max(1, played) * 100).toFixed(1)}%  平均ターン ${(turnsSum / Math.max(1, played)).toFixed(1)}  時間 ${((Date.now() - t0) / 1000).toFixed(0)}s`);

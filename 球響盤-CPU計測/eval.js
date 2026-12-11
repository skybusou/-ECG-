// 改善CPU vs 現行CPU の直接対決。
// 使い方: node eval.js <games> <ballTypes> <K> <prune> <seedBase> <label>
const { baselineCpu } = require('./policies.js');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const n = parseInt(process.argv[2] || '100', 10);
const ballTypes = parseInt(process.argv[3] || '3', 10);
const K = parseInt(process.argv[4] || '8', 10);
const prune = parseInt(process.argv[5] || "0", 10);
const seedBase = parseInt(process.argv[6] || '100000', 10);
const label = process.argv[7] || 'eval';

const improved = makeImprovedCpu({ K, prunePerBall: prune });
let impWins = 0, baseWins = 0, stuck = 0, impFirst = 0, impSecond = 0, impFirstN = 0, turnsSum = 0;
const t0 = Date.now();
for (let i = 0; i < n; i++) {
  // 改善CPUの色と先手を交互に振る
  const impColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const policies = impColor === 'green' ? { green: improved, red: baselineCpu } : { green: baselineCpu, red: improved };
  const res = playGame(policies, { seed: seedBase + i, ballTypes, firstSide });
  if (res.stuck || !res.winner) { stuck++; continue; }
  turnsSum += res.turns;
  const impWon = res.winner === impColor;
  if (impWon) impWins++; else baseWins++;
  if (firstSide === impColor) { impFirstN++; if (impWon) impFirst++; }
  else if (impWon) impSecond++;
}
const played = impWins + baseWins;
console.log(`${label}: n=${n} (決着${played}, stuck=${stuck}) 改善CPU ${impWins}勝 / 現行CPU ${baseWins}勝 → 改善側勝率 ${(impWins / Math.max(1, played) * 100).toFixed(1)}%`);
console.log(`  改善側が先手の時 ${impFirst}/${impFirstN}, 後手の時 ${impSecond}/${played - impFirstN}, 平均ターン ${(turnsSum / Math.max(1, played)).toFixed(1)}, 時間 ${((Date.now() - t0) / 1000).toFixed(0)}s`);

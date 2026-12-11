// 2-ply 改善CPU vs 現行CPU (新能力入り)
// 使い方: node eval2.js <games> <ballTypes> <K> <seedBase> <label>
const { baselineCpu } = require('./policies.js');
const { makeImprovedCpu2Ply } = require('./improved2.js');
const { playGame } = require('./runner.js');
const n = parseInt(process.argv[2] || '100', 10);
const ballTypes = parseInt(process.argv[3] || '3', 10);
const K = parseInt(process.argv[4] || '4', 10);
const seedBase = parseInt(process.argv[5] || '3000000', 10);
const label = process.argv[6] || 'eval2';
const improved = makeImprovedCpu2Ply({ K, prunePerBall: 5 });
let impWins = 0, baseWins = 0, stuck = 0;
const t0 = Date.now();
for (let i = 0; i < n; i++) {
  const impColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const policies = impColor === 'green' ? { green: improved, red: baselineCpu } : { green: baselineCpu, red: improved };
  const res = playGame(policies, { seed: seedBase + i, ballTypes, firstSide });
  if (res.stuck || !res.winner) { stuck++; continue; }
  if (res.winner === impColor) impWins++; else baseWins++;
}
console.log(`${label}: n=${n} (stuck=${stuck}) 2ply改善 ${impWins}勝 / 現行 ${baseWins}勝 → ${(impWins / Math.max(1, impWins + baseWins) * 100).toFixed(1)}%, 時間 ${((Date.now() - t0) / 1000).toFixed(0)}s`);

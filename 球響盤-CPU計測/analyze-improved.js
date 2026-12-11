// 改善CPU (K=8) が現行CPUと対戦した時の、手の内訳と敗因の変化を見る。
const { baselineCpu } = require('./policies.js');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const improved = makeImprovedCpu({ K: 8, prunePerBall: 0 });
const N = 160, BT = 3;
let impWins = 0;
const impMoves = {}, baseMoves = {};
let impSelfLoss = 0, impGrowthLoss = 0, impFoeLaunchLoss = 0, impFoeClawLoss = 0, impLosses = 0;
let impTurns = 0, impOwnFallTurns = 0, impFoeFallTurns = 0;
for (let i = 0; i < N; i++) {
  const impColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const policies = impColor === 'green' ? { green: improved, red: baselineCpu } : { green: baselineCpu, red: improved };
  const res = playGame(policies, { seed: 900000 + i, ballTypes: BT, firstSide, record: true });
  if (res.stuck || !res.winner) continue;
  if (res.winner === impColor) impWins++;
  for (const rec of res.log) {
    const isImp = rec.mover === impColor;
    const table = isImp ? impMoves : baseMoves;
    const t = table[rec.moveType] || (table[rec.moveType] = { turns: 0, ownFallTurns: 0, foeFallTurns: 0 });
    t.turns++;
    if (rec.ownFalls > 0) t.ownFallTurns++;
    if (rec.foeFalls > 0) t.foeFallTurns++;
    if (isImp) { impTurns++; if (rec.ownFalls > 0) impOwnFallTurns++; if (rec.foeFalls > 0) impFoeFallTurns++; }
  }
  if (res.winner !== impColor) {
    impLosses++;
    const loser = impColor;
    const cum = { green: 0, red: 0 };
    let cause = 'unknown';
    outer:
    for (const rec of res.log) {
      const addFall = (side, n2, kind) => {
        cum[side] += n2;
        if (side === loser && cum[side] >= 2) { cause = kind; return true; }
        return false;
      };
      if (addFall('green', rec.fallsLaunch.green, rec.mover === loser ? 'own-launch' : 'foe-launch')) break outer;
      if (addFall('red', rec.fallsLaunch.red, rec.mover === loser ? 'own-launch' : 'foe-launch')) break outer;
      if (addFall('green', rec.fallsAfterClaw.green, rec.mover === loser ? 'own-claw' : 'foe-claw')) break outer;
      if (addFall('red', rec.fallsAfterClaw.red, rec.mover === loser ? 'own-claw' : 'foe-claw')) break outer;
      if (rec.growthFallsNext) {
        if (addFall('green', rec.growthFallsNext.green, 'growth')) break outer;
        if (addFall('red', rec.growthFallsNext.red, 'growth')) break outer;
      }
    }
    if (cause === 'own-launch' || cause === 'own-claw') impSelfLoss++;
    else if (cause === 'growth') impGrowthLoss++;
    else if (cause === 'foe-launch') impFoeLaunchLoss++;
    else if (cause === 'foe-claw') impFoeClawLoss++;
  }
}
console.log(`改善CPUの勝ち: ${impWins}/${N}`);
console.log('改善CPUの手の内訳:', JSON.stringify(impMoves));
console.log('現行CPUの手の内訳:', JSON.stringify(baseMoves));
console.log(`改善CPUの手番: 自落率 ${(impOwnFallTurns / impTurns * 100).toFixed(1)}%, 敵落率 ${(impFoeFallTurns / impTurns * 100).toFixed(1)}% (手番数 ${impTurns})`);
console.log(`改善CPUの負け ${impLosses} 件の内訳: 自爆 ${impSelfLoss}, 成長 ${impGrowthLoss}, 相手の発射 ${impFoeLaunchLoss}, 相手の鉤爪 ${impFoeClawLoss}`);

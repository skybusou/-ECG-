const { baselineCpu } = require('./policies.js');
const { playGame } = require('./runner.js');

function runSet(n, ballTypes, seedBase) {
  const games = [];
  for (let i = 0; i < n; i++) {
    const firstSide = i % 2 ? 'red' : 'green';
    const res = playGame({ green: baselineCpu, red: baselineCpu }, { seed: seedBase + i, ballTypes, firstSide, record: true });
    games.push({ ...res, firstSide });
  }
  return games;
}

function analyze(games, label) {
  const n = games.length;
  const wins = { green: 0, red: 0 };
  const firstWins = { green: 0, red: 0 };
  let turnsSum = 0, stuck = 0;
  const lossCause = {};
  const turnStats = {};   // moveType -> {turns, ownFallTurns, ownFalls, foeFalls}
  const gapStats = {};    // chosen-ball gap bucket -> {turns, ownFallTurns}
  const clawOut = { turns: 0, foe1: 0, foe2: 0, own1: 0, own2: 0, clean: 0 };
  let firstFallLoses = 0, firstFallKnown = 0;
  for (const g of games) {
    if (g.stuck || !g.winner) { stuck++; continue; }
    wins[g.winner]++;
    if (g.winner === g.firstSide) firstWins[g.winner]++;
    turnsSum += g.turns;
    const loser = g.winner === 'green' ? 'red' : 'green';
    // 敗因: 落下した側の累計が2に達した瞬間を探す
    const cum = { green: 0, red: 0 };
    let cause = 'unknown';
    let firstFallSide = null;
    outer:
    for (const rec of g.log) {
      const addFall = (side, n2, kind) => {
        if (n2 > 0 && firstFallSide === null) firstFallSide = side;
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
    lossCause[cause] = (lossCause[cause] || 0) + 1;
    if (firstFallSide) { firstFallKnown++; if (firstFallSide === loser) firstFallLoses++; }
    for (const rec of g.log) {
      const t = turnStats[rec.moveType] || (turnStats[rec.moveType] = { turns: 0, ownFallTurns: 0, ownFalls: 0, foeFalls: 0, foeFallTurns: 0 });
      t.turns++;
      t.ownFalls += rec.ownFalls; t.foeFalls += rec.foeFalls;
      if (rec.ownFalls > 0) t.ownFallTurns++;
      if (rec.foeFalls > 0) t.foeFallTurns++;
      const bucket = rec.moveBallGap < 0 ? 'touching' : rec.moveBallGap < 25 ? '0-25' : rec.moveBallGap < 70 ? '25-70' : '70+';
      const gs = gapStats[bucket] || (gapStats[bucket] = { turns: 0, ownFallTurns: 0, ownFalls: 0 });
      gs.turns++; gs.ownFalls += rec.ownFalls; if (rec.ownFalls > 0) gs.ownFallTurns++;
      if (rec.clawFired) {
        clawOut.turns++;
        const of = rec.fallsAfterClaw[rec.mover === 'green' ? 'red' : 'green'];
        const ow = rec.fallsAfterClaw[rec.mover];
        if (of >= 1) clawOut.foe1++; if (of >= 2) clawOut.foe2++;
        if (ow >= 1) clawOut.own1++; if (ow >= 2) clawOut.own2++;
        if (of === 0 && ow === 0) clawOut.clean++;
      }
    }
  }
  console.log(`\n===== ${label} (n=${n}, stuck=${stuck}) =====`);
  console.log(`勝敗: green ${wins.green} / red ${wins.red}  先手勝ち: green先手時 ${firstWins.green} / red先手時 ${firstWins.red}`);
  console.log(`平均ターン数: ${(turnsSum / Math.max(1, n - stuck)).toFixed(1)}`);
  console.log('敗因 (敗者の2個目の落下の帰属):', lossCause);
  console.log(`先に球を落とした側が負ける確率: ${(firstFallLoses / Math.max(1, firstFallKnown) * 100).toFixed(1)}% (n=${firstFallKnown})`);
  console.log('手の種類別 (自分の手番で自分の球が落ちる率 / 相手を落とす率):');
  for (const [k, v] of Object.entries(turnStats)) {
    console.log(`  ${k}: turns=${v.turns} 自落率=${(v.ownFallTurns / v.turns * 100).toFixed(1)}% (計${v.ownFalls}) 敵落率=${(v.foeFallTurns / v.turns * 100).toFixed(1)}% (計${v.foeFalls})`);
  }
  console.log('発射する球の深淵までの距離別・自落率:');
  for (const [k, v] of Object.entries(gapStats)) {
    console.log(`  gap ${k}: turns=${v.turns} 自落率=${(v.ownFallTurns / v.turns * 100).toFixed(1)}%`);
  }
  console.log('鉤爪の手番 (引き寄せ後の解決):', clawOut);
}

const t0 = Date.now();
analyze(runSet(600, 3, 20000), '第1章 (3種6球) 現行CPU同士');
analyze(runSet(300, 4, 40000), '第2章 (4種8球) 現行CPU同士');
console.log(`\n計測時間: ${((Date.now() - t0) / 1000).toFixed(0)}s`);

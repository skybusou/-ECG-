// 追補3: 新しい能力セットでの計測。
// 使い方: node analyze-v3.js <baseline|selfplay>
//   baseline : ヒューリスティック同士の自己対戦 (第1章600局/第2章300局、前回と同規模)
//   selfplay : 現行CPU (MC K=6・上位5向き) 同士の自己対戦 (第1章200局/第2章150局)
'use strict';
const { baselineCpu } = require('./policies.js');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const mode = process.argv[2] || 'baseline';
const improved = makeImprovedCpu({ K: 6, prunePerBall: 5 });

function lossCauseOf(g, loser, decisiveFalls) {
  const cum = { green: 0, red: 0 };
  let cause = 'unknown';
  outer:
  for (const rec of g.log) {
    const addFall = (side, n2, kind) => {
      cum[side] += n2;
      if (side === loser && cum[side] >= decisiveFalls) { cause = kind; return true; }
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
  return cause;
}

function analyze(games, label, ballTypes) {
  const decisiveFalls = ballTypes - 1;
  const wins = { green: 0, red: 0 };
  let turnsSum = 0, stuck = 0, decided = 0;
  const lossCause = {};
  const turnStats = {};
  const clawOut = { turns: 0, foe1: 0, foe2: 0, own1: 0, own2: 0 };
  const comboSplit = {
    in0: { turns: 0, ownFallTurns: 0, foeFallTurns: 0, ownFalls: 0, foeFalls: 0 },
    in1: { turns: 0, ownFallTurns: 0, foeFallTurns: 0, ownFalls: 0, foeFalls: 0 },
  };
  let firstFallLoses = 0, firstFallKnown = 0;
  for (const g of games) {
    if (g.stuck || !g.winner) { stuck++; continue; }
    decided++;
    wins[g.winner]++;
    turnsSum += g.turns;
    const loser = g.winner === 'green' ? 'red' : 'green';
    const cause = lossCauseOf(g, loser, decisiveFalls);
    lossCause[cause] = (lossCause[cause] || 0) + 1;
    // 先に落とした側が負けるか
    let firstFallSide = null;
    for (const rec of g.log) {
      const seq = [
        ['green', rec.fallsLaunch.green], ['red', rec.fallsLaunch.red],
        ['green', rec.fallsAfterClaw.green], ['red', rec.fallsAfterClaw.red],
      ];
      for (const [s, n2] of seq) if (n2 > 0 && firstFallSide === null) firstFallSide = s;
      if (firstFallSide) break;
    }
    if (firstFallSide) { firstFallKnown++; if (firstFallSide === loser) firstFallLoses++; }
    for (const rec of g.log) {
      const t = turnStats[rec.moveType] || (turnStats[rec.moveType] = { turns: 0, ownFallTurns: 0, foeFallTurns: 0, ownFalls: 0, foeFalls: 0 });
      t.turns++;
      t.ownFalls += rec.ownFalls; t.foeFalls += rec.foeFalls;
      if (rec.ownFalls > 0) t.ownFallTurns++;
      if (rec.foeFalls > 0) t.foeFallTurns++;
      if (rec.moveType === 'combo') {
        const cs = rec.foeInsideInner >= 1 ? comboSplit.in1 : comboSplit.in0;
        cs.turns++;
        cs.ownFalls += rec.ownFalls; cs.foeFalls += rec.foeFalls;
        if (rec.ownFalls > 0) cs.ownFallTurns++;
        if (rec.foeFalls > 0) cs.foeFallTurns++;
      }
      if (rec.clawFired) {
        clawOut.turns++;
        const of = rec.fallsAfterClaw[rec.mover === 'green' ? 'red' : 'green'];
        const ow = rec.fallsAfterClaw[rec.mover];
        if (of >= 1) clawOut.foe1++; if (of >= 2) clawOut.foe2++;
        if (ow >= 1) clawOut.own1++; if (ow >= 2) clawOut.own2++;
      }
    }
  }
  const totalTurns = Object.values(turnStats).reduce((a, t) => a + t.turns, 0);
  console.log(`\n===== ${label} (n=${games.length}, 決着=${decided}, stuck=${stuck}) =====`);
  console.log(`勝敗: green ${wins.green} / red ${wins.red}  平均ターン: ${(turnsSum / Math.max(1, decided)).toFixed(1)}`);
  console.log('敗因:', lossCause);
  console.log(`先に球を落とした側が負ける確率: ${(firstFallLoses / Math.max(1, firstFallKnown) * 100).toFixed(1)}% (n=${firstFallKnown})`);
  console.log('球種別 (選択率 / 自落率 / 敵落率):');
  for (const [k, v] of Object.entries(turnStats)) {
    console.log(`  ${k}: turns=${v.turns} (${(v.turns / totalTurns * 100).toFixed(1)}%) 自落率=${(v.ownFallTurns / v.turns * 100).toFixed(1)}% (計${v.ownFalls}) 敵落率=${(v.foeFallTurns / v.turns * 100).toFixed(1)}% (計${v.foeFalls})`);
  }
  console.log('鉤爪の引き寄せ解決:', JSON.stringify(clawOut));
  if (turnStats.combo) {
    for (const [k, v] of Object.entries(comboSplit)) {
      if (!v.turns) continue;
      console.log(`  連打・敵の内円内${k === 'in1' ? '1個以上' : '0個'}: turns=${v.turns} 自落率=${(v.ownFallTurns / v.turns * 100).toFixed(1)}% 敵落率=${(v.foeFallTurns / v.turns * 100).toFixed(1)}%`);
    }
  }
  return { turnStats, lossCause };
}

function runSet(n, ballTypes, seedBase, policies) {
  const games = [];
  for (let i = 0; i < n; i++) {
    const firstSide = i % 2 ? 'red' : 'green';
    const res = playGame(policies, { seed: seedBase + i, ballTypes, firstSide, record: true });
    games.push({ ...res, firstSide });
    if ((i + 1) % 50 === 0) console.log(`  ...${i + 1}/${n} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
  }
  return games;
}

const t0 = Date.now();
const seed1 = parseInt(process.argv[3] || '300000', 10);
const seed2 = parseInt(process.argv[4] || '500000', 10);
if (mode === 'baseline') {
  analyze(runSet(600, 3, seed1, { green: baselineCpu, red: baselineCpu }), '第1章 ヒューリスティック同士', 3);
  analyze(runSet(300, 4, seed2, { green: baselineCpu, red: baselineCpu }), '第2章 ヒューリスティック同士', 4);
} else if (mode === 'selfplay') {
  analyze(runSet(200, 3, seed1, { green: improved, red: improved }), '第1章 現行CPU同士', 3);
  analyze(runSet(150, 4, seed2, { green: improved, red: improved }), '第2章 現行CPU同士', 4);
}
console.log(`\n計測時間: ${((Date.now() - t0) / 1000).toFixed(0)}s`);

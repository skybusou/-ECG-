// 追補10 用の CPU 診断スクリプト。
// A: 第3章・転重の選択タイミング (改善CPU同士)。転重が生きている手番で、
//    選んだ時と選ばなかった時の相手球の穴際距離 (minFoeGap) と危険球数
//    (foeInDanger) を比べる。
// B: 第4章・奈落の穴と遅れ生成 (改善CPU同士)。自分の出番に相手の穴へ
//    自球が落ちた回数 (ownTurnHoleFalls)、相手の遅れ生成を完成させた
//    機会と比較した回数などを数える。
// C: B と同じ集計をベースラインCPU (ロールアウトなし) 同士で取り、比較する。
// 使い方: node diag10.js <A|B|C> [gamesPerConfig]
'use strict';
const { makeImprovedCpu } = require('./improved.js');
const { baselineCpu } = require('./policies.js');
const { playGame } = require('./runner.js');

const part = process.argv[2] || 'A';
const N = parseInt(process.argv[3] || '25', 10);
const SEED = 20261213;
const CONFIGS = ['strong', 'defense', 'claw', 'combo'];
const improved = makeImprovedCpu({ K: 6, prunePerBall: 5, band3: 0.17, band4: 0.10 });
const other = c => (c === 'green' ? 'red' : 'green');

function runGames(policyPair, chapter, swapReplace, n, seedBase) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const firstSide = (i % 4 < 2) ? 'green' : 'red';
    const opts = { seed: seedBase + i, ballTypes: 4, firstSide, record: true, swapReplace };
    if (chapter === 4) opts.narakuReplace = 'swap';
    const res = playGame(policyPair, opts);
    if (!res.stuck && res.winner) out.push(res);
  }
  return out;
}

if (part === 'A') {
  const agg = {
    turns: 0, chosen: 0,
    gapChosenSum: 0, gapNotSum: 0,
    danger: { 0: { n: 0, c: 0 }, 1: { n: 0, c: 0 }, 2: { n: 0, c: 0 } },
    foeNearHoleChosen: 0, foeNearHoleNot: 0,
  };
  let games = 0;
  for (const cfg of CONFIGS) {
    const rs = runGames({ green: improved, red: improved }, 3, cfg, N, SEED);
    games += rs.length;
    for (const res of rs) {
      for (const r of res.log) {
        if (!r.swapAliveMine) continue;
        agg.turns++;
        const chosen = r.moveType === 'swap';
        const bucket = r.foeInDanger >= 2 ? 2 : r.foeInDanger;
        agg.danger[bucket].n++;
        if (chosen) {
          agg.chosen++;
          agg.gapChosenSum += r.minFoeGap;
          agg.danger[bucket].c++;
          if (r.minFoeGap < 60) agg.foeNearHoleChosen++;
        } else {
          agg.gapNotSum += r.minFoeGap;
          if (r.minFoeGap < 60) agg.foeNearHoleNot++;
        }
      }
    }
  }
  const not = agg.turns - agg.chosen;
  console.log(`A: ch3 swap timing, improved self, games=${games}`);
  console.log(`  swapAlive turns=${agg.turns} chosen=${agg.chosen} (${(100 * agg.chosen / agg.turns).toFixed(1)}%)`);
  console.log(`  mean minFoeGap chosen=${(agg.gapChosenSum / Math.max(1, agg.chosen)).toFixed(1)} notChosen=${(agg.gapNotSum / Math.max(1, not)).toFixed(1)}`);
  console.log(`  minFoeGap<60 share chosen=${(100 * agg.foeNearHoleChosen / Math.max(1, agg.chosen)).toFixed(1)}% notChosen=${(100 * agg.foeNearHoleNot / Math.max(1, not)).toFixed(1)}%`);
  for (const b of [0, 1, 2]) {
    const d = agg.danger[b];
    console.log(`  foeInDanger=${b === 2 ? '2+' : b}: turns=${d.n} chosen=${d.c} (${d.n ? (100 * d.c / d.n).toFixed(1) : '-'}%)`);
  }
} else {
  const pair = part === 'B' ? { green: improved, red: improved } : { green: baselineCpu, red: baselineCpu };
  const m = {
    games: 0, turns: 0, foeHoleTurns: 0, ownTurnHoleFalls: 0, trapFalls: 0,
    delayedOpp: 0, delayedCompleted: 0, delayedSufferedFalls: 0,
    narakuPlays: 0, holesCreated: 0, pendingSet: 0,
  };
  for (const cfg of CONFIGS) {
    const rs = runGames(pair, 4, cfg, N, SEED);
    m.games += rs.length;
    for (const res of rs) {
      const log = res.log;
      for (let t = 0; t < log.length; t++) {
        const r = log[t];
        const mover = r.mover, foe = other(mover);
        m.turns++;
        if (r.holesFoe > 0) m.foeHoleTurns++;
        if (r.narakuDelta) {
          m.ownTurnHoleFalls += (r.narakuDelta[foe] && r.narakuDelta[foe].holeFalls) || 0;
          m.trapFalls += (r.narakuDelta[mover] && r.narakuDelta[mover].holeFalls) || 0;
          m.delayedSufferedFalls += (r.narakuDelta[foe] && r.narakuDelta[foe].delayedHoleFalls) || 0;
          m.holesCreated += ((r.narakuDelta[mover] || {}).holesCreated || 0) + ((r.narakuDelta[foe] || {}).holesCreated || 0);
          m.pendingSet += ((r.narakuDelta[mover] || {}).pendingSet || 0) + ((r.narakuDelta[foe] || {}).pendingSet || 0);
        }
        if (r.moveType === 'naraku') m.narakuPlays++;
        const prev = log[t - 1];
        if (prev && prev.events && prev.events.some(e => e.kind === 'narakuPending' && e.owner === foe)) {
          m.delayedOpp++;
          if (r.narakuDelta && r.narakuDelta[foe] && r.narakuDelta[foe].delayedCreated > 0) m.delayedCompleted++;
        }
      }
    }
  }
  console.log(`${part}: ch4 ${part === 'B' ? 'improved' : 'baseline'} self, games=${m.games} turns=${m.turns}`);
  console.log(`  narakuPlays=${m.narakuPlays} holesCreated=${m.holesCreated} pendingSet=${m.pendingSet}`);
  console.log(`  foeHoleTurns=${m.foeHoleTurns} ownTurnHoleFalls=${m.ownTurnHoleFalls} trapFalls=${m.trapFalls}`);
  console.log(`  delayedOpp=${m.delayedOpp} delayedCompleted=${m.delayedCompleted} delayedSufferedFalls=${m.delayedSufferedFalls}`);
}

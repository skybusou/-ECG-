// 追補6 用の対決スクリプト: 《連打》の壁の形 (一方通行の罠 trap / 両方向 both / 壁なし none) の比較。
// 使い方: node eval6.js <pairing:trap-both|trap-none|both-none> <seedBase> <startIdx> <n> <outJson>
//   改善CPU (現行, K=6・上位5向き・band3=0.17/band4=0.10) 同士。両者とも同じCPUで、
//   色ごとに連打の壁の形だけが違う (engine.js の comboWallModeFor)。
//   focal = pairing の前者 (trap-both なら trap 側)。色と先手は eval4/eval5 と同じ鏡像
//   (全体index i に対して i%2 で focal の色、i%4<2 で先手が緑)。シードは seedBase + i。
//   集計は JSON で出し、チャンク分割して並列実行した分を後で合算する。
'use strict';
const fs = require('fs');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const pairing = process.argv[2] || 'trap-both';
const seedBase = parseInt(process.argv[3] || '700000', 10);
const startIdx = parseInt(process.argv[4] || '0', 10);
const n = parseInt(process.argv[5] || '25', 10);
const outPath = process.argv[6] || null;
const [focalMode, otherMode] = pairing.split('-');

const cpu = makeImprovedCpu({ K: 6, prunePerBall: 5, band3: 0.17, band4: 0.10 });

function emptyModeStats() {
  return {
    turns: 0, comboAliveTurns: 0, comboPlays: 0, comboEnhancedPlays: 0,
    // 連打選択率: 手番開始時に内円内にいた敵球数別 (連打の球が生きている手番のみ)
    selByInside: { 0: { turns: 0, chosen: 0 }, 1: { turns: 0, chosen: 0 }, 2: { turns: 0, chosen: 0 }, '3+': { turns: 0, chosen: 0 } },
    // 連打を打った手番の集計: 打った時点の内円内敵球数別。
    // 窓 = 打った出番 + 次の相手の出番 (相手手番冒頭の成長落下を含む)。
    timing: {
      0: emptyTiming(), 1: emptyTiming(), 2: emptyTiming(), '3+': emptyTiming(),
    },
    reflOwnTurn: 0, reflFoeTurn: 0,       // この形の壁で反射した回数 (打った出番 / 次の相手の出番)
    fallsStrict: 0, fallsActive: 0,       // この形の壁に帰属する落下 (厳密 / 緩い)。窓の2手番分
    fallenTotal: 0,                       // この形の側の球の落下総数
  };
}
function emptyTiming() {
  return {
    plays: 0, completeWindow: 0, endedOnOwnTurn: 0,
    foeFallsWindow: 0, ownFallsWindow: 0,
    foeFallsOwnTurn: 0, foeFallsNextTurn: 0, ownFallsOwnTurn: 0, ownFallsNextTurn: 0,
    reflOwnTurn: 0, reflFoeTurn: 0, fallsStrict: 0,
  };
}
function bucket(k) { return k >= 3 ? '3+' : String(k); }

const agg = {
  pairing, seedBase, startIdx, n,
  focalWins: 0, otherWins: 0, stuck: 0, turnsSum: 0,
  focalFirstWins: 0, focalFirstN: 0, focalSecondWins: 0, focalSecondN: 0,
  modes: { trap: emptyModeStats(), both: emptyModeStats(), none: emptyModeStats() },
};
const t0 = Date.now();
for (let j = 0; j < n; j++) {
  const i = startIdx + j;
  const focalColor = i % 2 ? 'red' : 'green';
  const otherColor = focalColor === 'green' ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const modeOf = { [focalColor]: focalMode, [otherColor]: otherMode };
  const res = playGame(
    { green: cpu, red: cpu },
    { seed: seedBase + i, ballTypes: 4, firstSide, record: true, comboWallModeFor: modeOf },
  );
  if (res.stuck || !res.winner) { agg.stuck++; continue; }
  agg.turnsSum += res.turns;
  const focalWon = res.winner === focalColor;
  if (focalWon) agg.focalWins++; else agg.otherWins++;
  if (firstSide === focalColor) { agg.focalFirstN++; if (focalWon) agg.focalFirstWins++; }
  else { agg.focalSecondN++; if (focalWon) agg.focalSecondWins++; }
  agg.modes[focalMode].fallenTotal += res.fallen[focalColor];
  agg.modes[otherMode].fallenTotal += res.fallen[otherColor];

  const log = res.log;
  for (let t = 0; t < log.length; t++) {
    const r = log[t];
    const mode = modeOf[r.mover];
    const ms = agg.modes[mode];
    ms.turns++;
    if (r.comboAliveMine) {
      ms.comboAliveTurns++;
      const b = bucket(r.foeInsideInner);
      ms.selByInside[b].turns++;
      if (r.moveType === 'combo') ms.selByInside[b].chosen++;
    }
    if (r.moveType !== 'combo') continue;
    ms.comboPlays++;
    if (r.comboEnhancedMine) ms.comboEnhancedPlays++;
    const tm = ms.timing[bucket(r.foeInsideInner)];
    tm.plays++;
    // 打った出番
    tm.foeFallsOwnTurn += r.foeFalls;
    tm.ownFallsOwnTurn += r.ownFalls;
    tm.reflOwnTurn += r.wallReflFoe || 0;
    ms.reflOwnTurn += r.wallReflFoe || 0;
    let strict = r.wallFallsStrictFoe || 0;
    let active = r.wallFallsActiveFoe || 0;
    // 相手手番冒頭の成長落下 (growthFallsNext はこの手番の記録に付く)
    const g = r.growthFallsNext || { green: 0, red: 0 };
    const foeColor = r.mover === 'green' ? 'red' : 'green';
    let foeNext = g[foeColor], ownNext = g[r.mover];
    const next = log[t + 1];
    if (next) {
      tm.completeWindow++;
      // 次の相手の出番: next.ownFalls = 相手(敵)の落下、next.foeFalls = 自軍の落下
      foeNext += next.ownFalls;
      ownNext += next.foeFalls;
      tm.reflFoeTurn += next.wallReflMover || 0;
      ms.reflFoeTurn += next.wallReflMover || 0;
      strict += next.wallFallsStrictMover || 0;
      active += next.wallFallsActiveMover || 0;
    } else {
      tm.endedOnOwnTurn++;
    }
    tm.foeFallsNextTurn += foeNext;
    tm.ownFallsNextTurn += ownNext;
    tm.foeFallsWindow += r.foeFalls + foeNext;
    tm.ownFallsWindow += r.ownFalls + ownNext;
    tm.fallsStrict += strict;
    ms.fallsStrict += strict;
    ms.fallsActive += active;
  }
}
agg.elapsedSec = Math.round((Date.now() - t0) / 1000);
const played = agg.focalWins + agg.otherWins;
console.log(`${pairing} seeds ${seedBase}+${startIdx}..${startIdx + n - 1}: focal(${focalMode}) ${agg.focalWins}/${played} = ${(agg.focalWins / Math.max(1, played) * 100).toFixed(1)}% stuck=${agg.stuck} ${agg.elapsedSec}s`);
if (outPath) fs.writeFileSync(outPath, JSON.stringify(agg, null, 1));

// 追補9 用の計測スクリプト: 新《転重》(第3章) と《奈落》(第4章) の初回計測。
// 使い方: node eval9.js <chapter:3|4> <mode:self|ablate> <swapReplace> <narakuReplace|-> <seedBase> <startIdx> <n> <outJson>
//   改善CPU (現行, K=6・上位5向き・band3=0.17/band4=0.10) 同士。
//   第3章: swapReplace が第2章4種のどれと替わるか (4構成)。
//   第4章: swapReplace + narakuReplace (転重を含む第3章構成から替わる)。
//   self   = 両側とも効果あり (選択率・発動頻度・平均ターンを見る)
//   ablate = focal 側だけ対象効果あり、相手側は球を発射しても効果なし
//            (第3章は noSwapFor、第4章は noNarakuFor。球・発射・強化は残る)
//   色と先手は従来と同じ鏡像 (i%2 で focal の色、i%4<2 で先手が緑)。
//   シードは seedBase + i。集計は JSON で出し、eval9-merge.js で合算する。
'use strict';
const fs = require('fs');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const chapter = parseInt(process.argv[2] || '3', 10);
const mode = process.argv[3] || 'self';
const swapReplace = process.argv[4] || 'combo';
const narakuReplace = (process.argv[5] && process.argv[5] !== '-') ? process.argv[5] : null;
const seedBase = parseInt(process.argv[6] || '20261313', 10);
const startIdx = parseInt(process.argv[7] || '0', 10);
const n = parseInt(process.argv[8] || '25', 10);
const outPath = process.argv[9] || null;

const cpu = makeImprovedCpu({ K: 6, prunePerBall: 5, band3: 0.17, band4: 0.10 });
const TYPES = ['strong', 'defense', 'claw', 'combo', 'swap', 'naraku'];
function typeCounts() { const o = {}; for (const t of TYPES) o[t] = 0; return o; }
function emptySide() {
  return {
    turns: 0, moveTypes: typeCounts(),
    swapAliveTurns: 0, swapPlays: 0, swapEnhancedPlays: 0,
    narakuAliveTurns: 0, narakuPlays: 0, narakuEnhancedPlays: 0,
    grow: {}, naraku: {},
    swapPlayOwnFalls: 0, swapPlayFoeFalls: 0,
    swapWindowOwnFalls: 0, swapWindowFoeFalls: 0, swapWindowComplete: 0,
    narakuPlayOwnFalls: 0, narakuPlayFoeFalls: 0,
    narakuWindowOwnFalls: 0, narakuWindowFoeFalls: 0, narakuWindowComplete: 0,
    fallenTotal: 0,
  };
}
function addDelta(dst, delta) {
  for (const k in delta) dst[k] = (dst[k] || 0) + delta[k];
}

const agg = {
  chapter, mode, swapReplace, narakuReplace, seedBase, startIdx, n,
  games: 0, stuck: 0, turnsSum: 0,
  focalWins: 0, otherWins: 0, greenWins: 0, redWins: 0, firstWins: 0,
  focalFirstWins: 0, focalFirstN: 0, focalSecondWins: 0, focalSecondN: 0,
  sides: { focal: emptySide(), other: emptySide() },
};
const t0 = Date.now();
for (let j = 0; j < n; j++) {
  const i = startIdx + j;
  const focalColor = i % 2 ? 'red' : 'green';
  const otherColor = focalColor === 'green' ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const opts = { seed: seedBase + i, ballTypes: 4, firstSide, record: true, swapReplace };
  if (narakuReplace) opts.narakuReplace = narakuReplace;
  if (mode === 'ablate') {
    if (chapter === 3) opts.noSwapFor = { [otherColor]: true };
    else opts.noNarakuFor = { [otherColor]: true };
  }
  const res = playGame({ green: cpu, red: cpu }, opts);
  if (res.stuck || !res.winner) { agg.stuck++; continue; }
  agg.games++;
  agg.turnsSum += res.turns;
  const focalWon = res.winner === focalColor;
  if (focalWon) agg.focalWins++; else agg.otherWins++;
  if (res.winner === 'green') agg.greenWins++; else agg.redWins++;
  if (res.winner === firstSide) agg.firstWins++;
  if (firstSide === focalColor) { agg.focalFirstN++; if (focalWon) agg.focalFirstWins++; }
  else { agg.focalSecondN++; if (focalWon) agg.focalSecondWins++; }
  agg.sides.focal.fallenTotal += res.fallen[focalColor];
  agg.sides.other.fallenTotal += res.fallen[otherColor];

  const log = res.log;
  for (let t = 0; t < log.length; t++) {
    const r = log[t];
    const sideKey = r.mover === focalColor ? 'focal' : 'other';
    const ss = agg.sides[sideKey];
    ss.turns++;
    if (ss.moveTypes[r.moveType] != null) ss.moveTypes[r.moveType]++;
    if (r.swapAliveMine) ss.swapAliveTurns++;
    if (r.narakuAliveMine) ss.narakuAliveTurns++;
    // カウンタ増分は帰属色 (拡大の発動者・穴の所有者) ごとに focal/other へ振る。
    // 強化転重の拡大中落下や穴による落下は相手の出番に起きるため、出番側では振らない。
    for (const col of ['green', 'red']) {
      const dst = agg.sides[col === focalColor ? 'focal' : 'other'];
      if (r.growDelta) addDelta(dst.grow, r.growDelta[col]);
      if (r.narakuDelta) addDelta(dst.naraku, r.narakuDelta[col]);
    }
    const foeOfMover = r.mover === 'green' ? 'red' : 'green';
    const windowFalls = () => {
      const g = r.growthFallsNext || { green: 0, red: 0 };
      let ownW = r.ownFalls + g[r.mover];
      let foeW = r.foeFalls + g[foeOfMover];
      const next = log[t + 1];
      if (next) { ownW += next.foeFalls; foeW += next.ownFalls; }
      return { ownW, foeW, complete: !!next };
    };
    if (r.moveType === 'swap') {
      ss.swapPlays++;
      if (r.swapEnhancedMine) ss.swapEnhancedPlays++;
      ss.swapPlayOwnFalls += r.ownFalls;
      ss.swapPlayFoeFalls += r.foeFalls;
      const w = windowFalls();
      if (w.complete) ss.swapWindowComplete++;
      ss.swapWindowOwnFalls += w.ownW;
      ss.swapWindowFoeFalls += w.foeW;
    }
    if (r.moveType === 'naraku') {
      ss.narakuPlays++;
      if (r.narakuEnhancedMine) ss.narakuEnhancedPlays++;
      ss.narakuPlayOwnFalls += r.ownFalls;
      ss.narakuPlayFoeFalls += r.foeFalls;
      const w = windowFalls();
      if (w.complete) ss.narakuWindowComplete++;
      ss.narakuWindowOwnFalls += w.ownW;
      ss.narakuWindowFoeFalls += w.foeW;
    }
  }
}
agg.elapsedSec = (Date.now() - t0) / 1000;
const txt = JSON.stringify(agg, null, 1);
if (outPath) fs.writeFileSync(outPath, txt);
console.log(`ch${chapter} ${mode} swap=${swapReplace} naraku=${narakuReplace || '-'} seeds=${seedBase}+${startIdx} n=${n} ` +
  `games=${agg.games} stuck=${agg.stuck} focalWins=${agg.focalWins} ` +
  `avgTurns=${(agg.turnsSum / Math.max(1, agg.games)).toFixed(2)} ${agg.elapsedSec.toFixed(1)}s`);

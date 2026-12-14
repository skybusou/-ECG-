// 追補8 用の計測スクリプト: 転重の当て手閾値 (500/750/1000 px/s) の同条件比較。
// 使い方: node eval8.js <mode:self|ablate> <replace:strong|defense|claw|combo> <seedBase> <startIdx> <n> <outJson> <limit>
//   手順・規模は eval7.js (追補7) と同一。違うのは (a) 閾値を第8引数で
//   engine.js の setSwapAttackerLimit に渡す点、(b) 方向乱数シードを
//   20261213 基点に固定する点 (A集合 = 20261213+i, B集合 = 20262213+i,
//   i = 0..99) の2つだけ。3条件とも同じシード・同じ手順で測る。
//   改善CPU (現行, K=6・上位5向き・band3=0.17/band4=0.10) 同士、第3章構成
//   (4種のうち replace が転重に置き換わる。両陣営とも)。
//   self   = 両側とも転重の効果あり (発動率・内訳・先手/色の偏りを見る)
//   ablate = focal 側だけ転重の効果あり、相手側は転重を発射しても効果なし
//            (engine.js の noSwapFor。球・発射・強化は残る。追補5 nowall と同型)
//   色と先手は eval4〜6 と同じ鏡像 (全体index i に対して i%2 で focal の色、
//   i%4<2 で先手が緑)。シードは seedBase + i。集計は JSON で出し、
//   チャンク分割して並列実行した分を eval7-merge.js で合算する。
'use strict';
const fs = require('fs');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');
const E = require('./engine.js');

const mode = process.argv[2] || 'self';
const replace = process.argv[3] || 'combo';
const seedBase = parseInt(process.argv[4] || '700000', 10);
const startIdx = parseInt(process.argv[5] || '0', 10);
const n = parseInt(process.argv[6] || '25', 10);
const outPath = process.argv[7] || null;
const limit = parseInt(process.argv[8] || '750', 10);
E.setSwapAttackerLimit(limit);

const cpu = makeImprovedCpu({ K: 6, prunePerBall: 5, band3: 0.17, band4: 0.10 });
const TYPES = ['strong', 'defense', 'claw', 'combo', 'swap'];
function typeCounts() { const o = {}; for (const t of TYPES) o[t] = 0; return o; }
function emptySide() {
  return {
    turns: 0, moveTypes: typeCounts(),
    swapAliveTurns: 0, swapPlays: 0, swapEnhancedPlays: 0,
    swapPlaysWithSwap: 0, swaps: 0, swapsPerPlayDist: { 0: 0, 1: 0, '2+': 0 },
    receiverTypes: typeCounts(), attackerTypes: typeCounts(),
    receiverEnhanced: 0, attackerEnhanced: 0, powerEnhancedSwaps: 0,
    preAttackerSpeedSum: 0, preReceiverSpeedSum: 0,
    receiverGapSum: 0, attackerGapSum: 0,
    // 交換した物理球が同じ手番の解決で落ちた数 (wasReceiver 別・落下時点の色が自軍か相手か)
    swappedFallsReceiverOwn: 0, swappedFallsReceiverFoe: 0,
    swappedFallsAttackerOwn: 0, swappedFallsAttackerFoe: 0,
    // 転重を選んだ出番の落下 (自落/敵落) と、次相手出番まで含めた窓
    swapPlayOwnFalls: 0, swapPlayFoeFalls: 0,
    swapWindowOwnFalls: 0, swapWindowFoeFalls: 0, swapWindowComplete: 0,
    swapPlayClawFired: 0, // 発射球が鉤爪に化けて引き寄せが起きた出番
    fallenTotal: 0,
  };
}

const agg = {
  mode, replace, seedBase, startIdx, n, limit,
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
  const opts = { seed: seedBase + i, ballTypes: 4, firstSide, record: true, swapReplace: replace };
  if (mode === 'ablate') opts.noSwapFor = { [otherColor]: true };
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
    if (r.moveType !== 'swap') continue;
    ss.swapPlays++;
    if (r.swapEnhancedMine) ss.swapEnhancedPlays++;
    const evs = r.swapEvents || [];
    ss.swaps += evs.length;
    if (evs.length) ss.swapPlaysWithSwap++;
    ss.swapsPerPlayDist[evs.length >= 2 ? '2+' : String(evs.length)]++;
    for (const ev of evs) {
      ss.receiverTypes[ev.receiverType]++;
      ss.attackerTypes[ev.attackerType]++;
      if (ev.receiverEnhanced) ss.receiverEnhanced++;
      if (ev.attackerEnhanced) ss.attackerEnhanced++;
      if (ev.powerEnhanced) ss.powerEnhancedSwaps++;
      ss.preAttackerSpeedSum += ev.preAttackerSpeed;
      ss.preReceiverSpeedSum += ev.preReceiverSpeed;
      ss.receiverGapSum += ev.receiverGap;
      ss.attackerGapSum += ev.attackerGap;
    }
    for (const f of r.swappedFalls || []) {
      const own = f.color === r.mover;
      if (f.wasReceiver) { if (own) ss.swappedFallsReceiverOwn++; else ss.swappedFallsReceiverFoe++; }
      else { if (own) ss.swappedFallsAttackerOwn++; else ss.swappedFallsAttackerFoe++; }
    }
    ss.swapPlayOwnFalls += r.ownFalls;
    ss.swapPlayFoeFalls += r.foeFalls;
    if (r.clawFired) ss.swapPlayClawFired++;
    // 窓: 打った出番 + 成長落下 + 次の相手の出番
    const g = r.growthFallsNext || { green: 0, red: 0 };
    let ownW = r.ownFalls + g[r.mover];
    let foeW = r.foeFalls + g[otherColorOf(r.mover)];
    const next = log[t + 1];
    if (next) {
      ss.swapWindowComplete++;
      ownW += next.foeFalls;
      foeW += next.ownFalls;
    }
    ss.swapWindowOwnFalls += ownW;
    ss.swapWindowFoeFalls += foeW;
  }
}
function otherColorOf(c) { return c === 'green' ? 'red' : 'green'; }
agg.elapsedSec = (Date.now() - t0) / 1000;
const txt = JSON.stringify(agg, null, 1);
if (outPath) fs.writeFileSync(outPath, txt);
console.log(`limit=${limit} ${mode} replace=${replace} seeds=${seedBase}+${startIdx} n=${n} games=${agg.games} stuck=${agg.stuck} ` +
  `focalWins=${agg.focalWins} avgTurns=${(agg.turnsSum / Math.max(1, agg.games)).toFixed(2)} ` +
  `swaps=${agg.sides.focal.swaps + agg.sides.other.swaps} swapPlays=${agg.sides.focal.swapPlays + agg.sides.other.swapPlays} ` +
  `${agg.elapsedSec.toFixed(1)}s`);

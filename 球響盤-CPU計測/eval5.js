// 追補5 用の対決スクリプト: 連打の壁の価値の測定。
// 使い方: node eval5.js <games> <ballTypes> <seedBase> <label> <mode:nocombo|nowall> [K] [prune] [band3] [band4]
//   mode=nocombo : 改善CPU (現行, K=6・上位5向き・band 0.17/0.10) vs 連打の球を一切選ばない変種
//                  (improved.js の excludeCombo。壁も強化連打の穴ブレーキ ×0.1 も失う)
//   mode=nowall  : 改善CPU vs 改善CPU だが、変種側の色だけ連打の壁が立たない
//                  (engine.js の noComboWallFor。連打は選ぶので発射と穴ブレーキは残り、壁だけが無い)
//   どちらの mode でも第1章 (3種) には連打の球が存在しないため、変種は現行と同一ポリシーに
//   なり、鏡像の偏りの対照 (control) になる。第2章 (4種) が本測定。
//   色と先手は eval4.js と同じ鏡像 (i%2 で色、i%4<2 で先手)。
'use strict';
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const n = parseInt(process.argv[2] || '150', 10);
const ballTypes = parseInt(process.argv[3] || '3', 10);
const seedBase = parseInt(process.argv[4] || '700000', 10);
const label = process.argv[5] || 'eval5';
const mode = process.argv[6] || 'nocombo';
const K = parseInt(process.argv[7] || '6', 10);
const prune = parseInt(process.argv[8] || '5', 10);
const band3 = process.argv[9] !== undefined ? parseFloat(process.argv[9]) : 0.17;
const band4 = process.argv[10] !== undefined ? parseFloat(process.argv[10]) : 0.10;

const full = makeImprovedCpu({ K, prunePerBall: prune, band3, band4 });
const variant = mode === 'nocombo'
  ? makeImprovedCpu({ K, prunePerBall: prune, band3, band4, excludeCombo: true })
  : makeImprovedCpu({ K, prunePerBall: prune, band3, band4 });

let vWins = 0, oWins = 0, stuck = 0, turnsSum = 0, vFirst = 0, vFirstN = 0, vSecond = 0;
// 集計 (変種側 = v, 現行側 = o。手番記録 log から)
let vTurns = 0, oTurns = 0, vCombo = 0, oCombo = 0;
let wallTurnsForV = 0, wallTurnsForO = 0;       // 手番開始時に壁が有効だった手番数
let comboPlaysV = 0, comboPlaysO = 0;           // 連打を打った手番数 (=壁を立てた回数)
let reflFoeTurn = 0, reflOwnTurn = 0;           // 反射の内訳 (下記定義)
let reflTotal = 0;
let fallsStrictV = 0, fallsStrictO = 0;         // 厳密帰属: 壁で反射した球がその手番に落ちた
let fallsActiveV = 0, fallsActiveO = 0;         // 緩い帰属: 壁が有効なまま落ちた
const t0 = Date.now();
for (let i = 0; i < n; i++) {
  const vColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  const policies = vColor === 'green' ? { green: variant, red: full } : { green: full, red: variant };
  const gameOpts = { seed: seedBase + i, ballTypes, firstSide, record: true };
  if (mode === 'nowall') gameOpts.noComboWallFor = { [vColor]: true };
  const res = playGame(policies, gameOpts);
  if (res.stuck || !res.winner) { stuck++; continue; }
  turnsSum += res.turns;
  const vWon = res.winner === vColor;
  if (vWon) vWins++; else oWins++;
  if (firstSide === vColor) { vFirstN++; if (vWon) vFirst++; }
  else if (vWon) vSecond++;
  reflTotal += res.wallStats.reflGreen + res.wallStats.reflRed;
  for (const r of res.log) {
    const isV = r.mover === vColor;
    if (isV) vTurns++; else oTurns++;
    if (r.moveType === 'combo') { if (isV) { vCombo++; comboPlaysV++; } else { oCombo++; comboPlaysO++; } }
    if (r.wallUpForMover) { if (isV) wallTurnsForV++; else wallTurnsForO++; }
    // 反射の内訳:
    //  相手の手番中の反射 = 手番開始時に壁が有効で、その手番の手番側の球が反射したもの
    //  自分の手番中の反射 = 手番側が連打を打った手番に、相手の球が反射したもの
    if (r.wallUpForMover) reflFoeTurn += r.wallReflMover || 0;
    if (r.moveType === 'combo') reflOwnTurn += r.wallReflFoe || 0;
    fallsStrictV += (isV ? r.wallFallsStrictMover : r.wallFallsStrictFoe) || 0;
    fallsStrictO += (isV ? r.wallFallsStrictFoe : r.wallFallsStrictMover) || 0;
    fallsActiveV += (isV ? r.wallFallsActiveMover : r.wallFallsActiveFoe) || 0;
    fallsActiveO += (isV ? r.wallFallsActiveFoe : r.wallFallsActiveMover) || 0;
  }
}
const played = vWins + oWins;
console.log(`${label}: n=${n} (決着${played}, stuck=${stuck}, seeds ${seedBase}〜${seedBase + n - 1}) 変種(${mode}) ${vWins}勝 / 現行 ${oWins}勝 → 変種勝率 ${(vWins / Math.max(1, played) * 100).toFixed(1)}%`);
console.log(`  変種が先手 ${vFirst}/${vFirstN}, 後手 ${vSecond}/${played - vFirstN}, 平均ターン ${(turnsSum / Math.max(1, played)).toFixed(1)}, 時間 ${((Date.now() - t0) / 1000).toFixed(0)}s`);
console.log(`  連打の選択率: 変種 ${vCombo}/${vTurns} = ${(vCombo / Math.max(1, vTurns) * 100).toFixed(1)}%, 現行 ${oCombo}/${oTurns} = ${(oCombo / Math.max(1, oTurns) * 100).toFixed(1)}%`);
console.log(`  壁が有効だった手番: 変種側 ${wallTurnsForV}手番 (連打を打った ${comboPlaysV}回), 現行側 ${wallTurnsForO}手番 (連打を打った ${comboPlaysO}回)`);
console.log(`  壁の反射: 合計 ${reflTotal}回 (相手の手番中 ${reflFoeTurn}回 / 自分の手番中 ${reflOwnTurn}回, 壁1回あたり ${((reflFoeTurn + reflOwnTurn) / Math.max(1, comboPlaysV + comboPlaysO)).toFixed(2)}回)`);
console.log(`  壁帰属の落下: 厳密 (反射した球がその手番に落ちた) 変種側の球 ${fallsStrictV}個 / 現行側の球 ${fallsStrictO}個, 緩い (壁が有効なまま落ちた) 変種側 ${fallsActiveV}個 / 現行側 ${fallsActiveO}個`);

// 追補12 用の計測スクリプト: 《連打》のブレーキ追加後 (txt ver.3.4 以降) の
// 初計測と、強化連打の計測。奈落 (追補11) と並べるための物差し作り。
// 使い方: node eval12.js <mode:self|ablate|enh> <seedBase> <startIdx> <n> <outJson>
//   改善CPU (現行, K=6・上位5向き・band3=0.17/band4=0.10) 同士。第2章構成 (4種)。
//   self   = 両側とも連打の効果あり (通常)。選択率・発動時の中身を見る。
//   ablate = focal 側だけ連打の効果あり、相手側は noComboFor (球・発射・
//            強化は残るが、内円の壁も深淵ブレーキ強化も発動しない)。
//   enh    = focal 側の連打の球が最初から強化済み (preEnhanceComboFor)、
//            相手側は通常の連打 (効果あり・強化なし)。強化は自然取得も
//            両側とも起こりうるが稀 (追補10で発動の1.5%程度)。
//   色と先手は従来と同じ鏡像 (i%2 で focal の色、i%4<2 で先手が緑)。
//   シードは seedBase + i。集計は JSON で出し、eval12-merge.js で合算する。
'use strict';
const fs = require('fs');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

const mode = process.argv[2] || 'self';
const seedBase = parseInt(process.argv[3] || '20261213', 10);
const startIdx = parseInt(process.argv[4] || '0', 10);
const n = parseInt(process.argv[5] || '25', 10);
const outPath = process.argv[6] || null;

const cpu = makeImprovedCpu({ K: 6, prunePerBall: 5, band3: 0.17, band4: 0.10 });
const TYPES = ['strong', 'defense', 'claw', 'combo'];
function typeCounts() { const o = {}; for (const t of TYPES) o[t] = 0; return o; }
function emptySide() {
  return {
    turns: 0, moveTypes: typeCounts(), fallenTotal: 0,
    comboAliveTurns: 0, comboPlays: 0, comboEnhancedPlays: 0,
    // 連打を選んだ出番 (自出番) の落下。第2章に奈落の穴は無いので
    // foeFalls は全て深淵落下。ブレーキ起因の代理数字として使う。
    comboPlayOwnFalls: 0, comboPlayFoeFalls: 0,
    // 窓 (選んだ出番 + 次の相手の出番。相手手番冒頭の成長落下を含む)
    comboWindowOwnFalls: 0, comboWindowFoeFalls: 0, comboWindowComplete: 0,
    // 罠の反射: 自出番中 (相手球が自軍の壁で反射) + 次の相手の出番中
    comboReflOwnTurn: 0, comboReflFoeTurn: 0,
    // 壁帰属の落下 (窓の2手番分)。strict=落下した球がその手番に壁へ
    // 当たっていた、active=落下時に壁が有効だった (runner/engine の定義)
    comboWallFallsStrict: 0, comboWallFallsActive: 0,
  };
}

const agg = {
  mode, seedBase, startIdx, n,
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
  const opts = { seed: seedBase + i, ballTypes: 4, firstSide, record: true };
  if (mode === 'ablate') opts.noComboFor = { [otherColor]: true };
  if (mode === 'enh') opts.preEnhanceComboFor = { [focalColor]: true };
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
    if (r.comboAliveMine) ss.comboAliveTurns++;
    if (r.moveType !== 'combo') continue;
    ss.comboPlays++;
    if (r.comboEnhancedMine) ss.comboEnhancedPlays++;
    ss.comboPlayOwnFalls += r.ownFalls;
    ss.comboPlayFoeFalls += r.foeFalls;
    // 罠の反射と壁帰属落下: 自出番は相手球の分 (自軍の壁によるもの)、
    // 次の相手の出番はその出番の mover (= 相手) の球の分 (壁はまだ有効)。
    // 集計の式は追補6 (eval6.js) と同じ。
    ss.comboReflOwnTurn += r.wallReflFoe || 0;
    let strict = r.wallFallsStrictFoe || 0;
    let active = r.wallFallsActiveFoe || 0;
    const foeOfMover = r.mover === 'green' ? 'red' : 'green';
    const g = r.growthFallsNext || { green: 0, red: 0 };
    let ownW = r.ownFalls + g[r.mover];
    let foeW = r.foeFalls + g[foeOfMover];
    const next = log[t + 1];
    if (next) {
      ss.comboWindowComplete++;
      ownW += next.foeFalls;
      foeW += next.ownFalls;
      ss.comboReflFoeTurn += next.wallReflMover || 0;
      strict += next.wallFallsStrictMover || 0;
      active += next.wallFallsActiveMover || 0;
    }
    ss.comboWindowOwnFalls += ownW;
    ss.comboWindowFoeFalls += foeW;
    ss.comboWallFallsStrict += strict;
    ss.comboWallFallsActive += active;
  }
}
agg.elapsedSec = (Date.now() - t0) / 1000;
const txt = JSON.stringify(agg, null, 1);
if (outPath) fs.writeFileSync(outPath, txt);
console.log(`ch2 ${mode} seeds=${seedBase}+${startIdx} n=${n} ` +
  `games=${agg.games} stuck=${agg.stuck} focalWins=${agg.focalWins} ` +
  `avgTurns=${(agg.turnsSum / Math.max(1, agg.games)).toFixed(2)} ${agg.elapsedSec.toFixed(1)}s`);

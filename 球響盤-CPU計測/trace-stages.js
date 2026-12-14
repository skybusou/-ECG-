// 追補4 トレース: 現行CPU (K=6・上位5向き) の辞書式フィルタの各段で、
// 候補 (種別ごと) がどう絞られるかを中盤局面サンプルで数える。
// 「候補に現れない手」と「どの段で落ちるか」を名指しするための診断。
'use strict';
const E = require('./engine.js');
const { aliveBalls } = E;
const { legalMoves, baselineCpu } = require('./policies.js');
const { rollout } = require('./improved.js');

// improved.js 内部の baselineScoreFor と同じ式 (候補絞り・タイブレーク用)
function baselineScoreFor(st, color, mv, strongBonus) {
  const b = mv.ball;
  const foes = aliveBalls(st, color === 'green' ? 'red' : 'green');
  const abyssDist = Math.hypot(b.x - E.CX, b.y - E.CY) - E.abyssR(st);
  let nearFoe = 1e9;
  for (const f of foes) nearFoe = Math.min(nearFoe, Math.hypot(b.x - f.x, b.y - f.y));
  let base = 0;
  if (abyssDist < 70) base -= (70 - abyssDist) * 0.6;
  base += Math.max(0, 150 - nearFoe) * 0.35;
  if (b.type === 'strong') base += (strongBonus != null ? strongBonus : 12);
  if (b.type === 'defense') base += 6;
  if (b.type === 'combo') {
    base += 4;
    for (const f of foes) if (Math.hypot(f.x - E.CX, f.y - E.CY) < E.innerR()) base += 9;
  }
  if (mv.dir < 0) return base;
  const eff = E.effectiveEdgesFor(st, b, mv.dir);
  let placeable = 0, shield = 0;
  for (const e of eff) {
    if (e.blocked) continue;
    placeable++;
    const mxp = (e.x1 + e.x2) / 2 - b.x, myp = (e.y1 + e.y2) / 2 - b.y;
    const ml = Math.hypot(mxp, myp) || 1;
    const tl = Math.hypot(E.CX - b.x, E.CY - b.y) || 1;
    shield += Math.max(0, (mxp / ml) * ((E.CX - b.x) / tl) + (myp / ml) * ((E.CY - b.y) / tl));
  }
  if (!placeable) return -Infinity;
  return base + placeable * 30 + shield * 18;
}

function traceSelect(st, color, rng, K) {
  const foe = color === 'green' ? 'red' : 'green';
  let cands = legalMoves(st, color);
  const stages = [];
  const countTypes = list => {
    const c = {};
    for (const mv of list) c[mv.ball.type] = (c[mv.ball.type] || 0) + 1;
    return c;
  };
  stages.push({ name: 'legal', n: cands.length, types: countTypes(cands) });
  // 候補絞り (球ごと上位5向き)
  const byBall = new Map();
  for (const mv of cands) {
    if (!byBall.has(mv.ball)) byBall.set(mv.ball, []);
    byBall.get(mv.ball).push(mv);
  }
  let prunedCount = 0;
  const kept = [];
  for (const list of byBall.values()) {
    if (list.length <= 5) { kept.push(...list); continue; }
    const scored = list.map(mv => ({ mv, s: baselineScoreFor(st, color, mv, 12) }));
    scored.sort((a, b) => b.s - a.s);
    kept.push(...scored.slice(0, 5).map(x => x.mv));
    prunedCount += list.length - 5;
  }
  cands = kept;
  stages.push({ name: 'pruned', n: cands.length, types: countTypes(cands), prunedAway: prunedCount });
  const stats = cands.map(mv => {
    let win = 0, lose = 0, ownF = 0, foeF = 0, exp = 0, foeExp = 0;
    for (let k = 0; k < K; k++) {
      const r = rollout(st, mv, color, rng);
      if (r.winner === color) win++;
      else if (r.winner === foe) lose++;
      ownF += r.ownFalls; foeF += r.foeFalls; exp += r.exposure; foeExp += r.foeExposure;
    }
    return { mv, pWin: win / K, pLose: lose / K, eOwn: ownF / K, eFoe: foeF / K, eExp: exp / K, eFoeExp: foeExp / K };
  });
  const EPS = 1e-9;
  const minLose = Math.min(...stats.map(s => s.pLose));
  let pool = stats.filter(s => s.pLose <= minLose + EPS);
  stages.push({ name: 'stage1(pLose)', n: pool.length, types: countTypes(pool.map(s => s.mv)) });
  const maxWin = Math.max(...pool.map(s => s.pWin));
  if (maxWin > 0) pool = pool.filter(s => s.pWin >= maxWin - EPS);
  stages.push({ name: 'stage2(pWin)', n: pool.length, types: countTypes(pool.map(s => s.mv)) });
  const key3 = s => s.eOwn - s.eFoe;
  const minK3 = Math.min(...pool.map(key3));
  pool = pool.filter(s => key3(s) <= minK3 + 0.05);
  stages.push({ name: 'stage3(fallDiff)', n: pool.length, types: countTypes(pool.map(s => s.mv)) });
  const key4 = s => s.eExp - 0.6 * s.eFoeExp;
  const minK4 = Math.min(...pool.map(key4));
  pool = pool.filter(s => key4(s) <= minK4 + 0.05);
  stages.push({ name: 'stage4(exposure)', n: pool.length, types: countTypes(pool.map(s => s.mv)) });
  let best = pool[0], bestBase = -Infinity;
  for (const s of pool) {
    const bs = baselineScoreFor(st, color, s.mv, 12);
    if (bs > bestBase) { bestBase = bs; best = s; }
  }
  return { stages, pickType: best.mv.ball.type, poolSizeFinal: pool.length };
}

// 中盤局面のサンプル: ヒューリスティック同士で進めた局面を集める
function midPositions(ballTypes, count, seedStart) {
  const states = [];
  const rng = E.mulberry32(31337);
  let seed = seedStart;
  while (states.length < count) {
    const st = E.newGame(ballTypes, 'green');
    const targetTurn = 4 + Math.floor(rng() * 7);
    let ok = true;
    while (!st.winner && st.turn < targetTurn) {
      const mv = baselineCpu(st, st.side, rng);
      if (!mv) { ok = false; break; }
      E.applyMove(st, mv, rng);
      E.runPlay(st);
      E.runResolution(st, false, null);
      if (st.winner) break;
      st.turn++;
      st.side = (st.turn % 2 === 1) ? st.firstSide : (st.firstSide === 'green' ? 'red' : 'green');
      st.launchedBall = null;
      E.growthCheck(st, null);
    }
    if (ok && !st.winner) states.push(st);
    seed++;
  }
  return states;
}

for (const bt of [3, 4]) {
  const states = midPositions(bt, 120, bt === 3 ? 800000 : 810000);
  const rng = E.mulberry32(271828);
  const stageAgg = {};
  let pickTypes = {}, tiebreakDecides = 0;
  for (const st of states) {
    const tr = traceSelect(st, st.side, rng, 6);
    for (const s of tr.stages) {
      const a = stageAgg[s.name] || (stageAgg[s.name] = { nSum: 0, types: {}, count: 0, prunedAway: 0 });
      a.nSum += s.n; a.count++;
      a.prunedAway += s.prunedAway || 0;
      for (const [t, c] of Object.entries(s.types)) a.types[t] = (a.types[t] || 0) + c;
    }
    pickTypes[tr.pickType] = (pickTypes[tr.pickType] || 0) + 1;
    if (tr.poolSizeFinal > 1) tiebreakDecides++;
  }
  console.log(`\n===== トレース ${bt === 3 ? '第1章' : '第2章'} (中盤局面 ${states.length} 件, K=6) =====`);
  for (const [name, a] of Object.entries(stageAgg)) {
    const avgTypes = {};
    for (const [t, c] of Object.entries(a.types)) avgTypes[t] = (c / a.count).toFixed(1);
    console.log(`  ${name}: 平均候補数 ${(a.nSum / a.count).toFixed(1)}, 種別平均 ${JSON.stringify(avgTypes)}${a.prunedAway ? `, 絞りで落ちた向き合計 ${a.prunedAway}` : ''}`);
  }
  console.log(`  最終選択の種別:`, pickTypes, ` / 4段目で複数候補が残りタイブレークが決めた局面: ${tiebreakDecides}/${states.length}`);
}

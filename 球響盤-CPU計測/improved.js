// 改善CPU: 合法手をモンテカルロで評価し、迷宮で効いた
// 「殺す→生き残る→被害最小化」の禁じ手フィルタで選ぶ。
// 判断は公開情報のみ (盤面の状態と物理の再演)。発射方向は実機同様に乱数。
'use strict';
const E = require('./engine.js');
const { aliveBalls, cloneState } = E;
const { legalMoves, baselineCpu } = require('./policies.js');
const { gapOf } = require('./runner.js');

// 1手のロールアウト: 状態を複製し、その手を打って解決まで進める。
// 戻り値: { winner, ownFalls, foeFalls, exposure, foeExposure }
function rollout(st, move, color, rng) {
  const foe = color === 'green' ? 'red' : 'green';
  const c = cloneState(st);
  const cMove = { ball: c.balls[st.balls.indexOf(move.ball)], dir: move.dir };
  E.applyMove(c, cMove, rng);
  E.runPlay(c);
  const res = E.runResolution(c, false, null);
  let exposure = 0, foeExposure = 0;
  for (const b of aliveBalls(c, color)) exposure += Math.max(0, 45 - gapOf(c, b)) / 45;
  for (const b of aliveBalls(c, foe)) foeExposure += Math.max(0, 45 - gapOf(c, b)) / 45;
  return {
    winner: c.winner,
    ownFalls: res.falls[color],
    foeFalls: res.falls[foe],
    exposure, foeExposure,
  };
}

// opts: { K: ロールアウト数, prunePerBall: 球ごとに baseline 順位で残す向きの数 (0=全候補) }
function makeImprovedCpu(opts) {
  const K = (opts && opts.K) || 8;
  const prunePerBall = (opts && opts.prunePerBall) || 0;
  return function improvedCpu(st, color, rng) {
    let cands = legalMoves(st, color);
    if (!cands.length) return null;
    if (prunePerBall > 0) {
      // 球ごとに上位の向きだけを残す (球の種類そのものは候補から落とさない)
      const byBall = new Map();
      for (const mv of cands) {
        if (!byBall.has(mv.ball)) byBall.set(mv.ball, []);
        byBall.get(mv.ball).push(mv);
      }
      cands = [];
      for (const list of byBall.values()) {
        if (list.length <= prunePerBall) { cands.push(...list); continue; }
        const scored = list.map(mv => ({ mv, s: baselineScoreFor(st, color, mv) }));
        scored.sort((a, b) => b.s - a.s);
        cands.push(...scored.slice(0, prunePerBall).map(x => x.mv));
      }
    }
    const foe = color === 'green' ? 'red' : 'green';
    const stats = cands.map(mv => {
      let win = 0, lose = 0, ownF = 0, foeF = 0, exp = 0, foeExp = 0;
      for (let k = 0; k < K; k++) {
        const r = rollout(st, mv, color, rng);
        if (r.winner === color) win++;
        else if (r.winner === foe) lose++;
        ownF += r.ownFalls; foeF += r.foeFalls;
        exp += r.exposure; foeExp += r.foeExposure;
      }
      return {
        mv, pWin: win / K, pLose: lose / K,
        eOwn: ownF / K, eFoe: foeF / K, eExp: exp / K, eFoeExp: foeExp / K,
      };
    });
    // 禁じ手フィルタ (辞書式):
    //  1. この手で負ける確率が最も低い群に絞る
    //  2. この手で勝てる確率が高いものを優先
    //  3. 期待値で (自落 - 敵落) が小さいもの
    //  4. 自軍の露出 (穴際の自球) が小さく、敵の露出が大きいもの
    //  5. 最後に現行ヒューリスティックでタイブレーク
    const EPS = 1e-9;
    const minLose = Math.min(...stats.map(s => s.pLose));
    let pool = stats.filter(s => s.pLose <= minLose + EPS);
    const maxWin = Math.max(...pool.map(s => s.pWin));
    if (maxWin > 0) pool = pool.filter(s => s.pWin >= maxWin - EPS);
    const key3 = s => s.eOwn - s.eFoe;
    const minK3 = Math.min(...pool.map(key3));
    pool = pool.filter(s => key3(s) <= minK3 + 0.05); // 期待落差 0.05 以内は同格
    const key4 = s => s.eExp - 0.6 * s.eFoeExp;
    const minK4 = Math.min(...pool.map(key4));
    pool = pool.filter(s => key4(s) <= minK4 + 0.05);
    let best = pool[0], bestBase = -Infinity;
    for (const s of pool) {
      const bs = baselineScoreFor(st, color, s.mv);
      if (bs > bestBase) { bestBase = bs; best = s; }
    }
    return { ball: best.mv.ball, dir: best.mv.dir, stats: best };
  };
}

// baseline ヒューリスティックにおける (ball, dir) のスコアを再現する
// (タイブレークと候補絞り用。cpuChoose の内部計算と同じ式)
function baselineScoreFor(st, color, mv) {
  const b = mv.ball;
  const mine = aliveBalls(st, color);
  const foes = aliveBalls(st, color === 'green' ? 'red' : 'green');
  const abyssDist = Math.hypot(b.x - E.CX, b.y - E.CY) - E.abyssR(st);
  let nearFoe = 1e9;
  for (const f of foes) nearFoe = Math.min(nearFoe, Math.hypot(b.x - f.x, b.y - f.y));
  let base = 0;
  if (abyssDist < 70) base -= (70 - abyssDist) * 0.6;
  base += Math.max(0, 150 - nearFoe) * 0.35;
  if (b.type === 'strong') base += 12;
  if (b.type === 'defense') base += 6;
  if (b.type === 'combo') {
    base += mine.length * 7;
    for (const m2 of mine) {
      const cd2 = Math.hypot(m2.x - E.CX, m2.y - E.CY) - E.abyssR(st);
      if (cd2 < 50) base -= (50 - cd2) * 0.5;
    }
  }
  if (mv.dir < 0) return base;
  const eff = E.effectiveEdgesFor(st, b, mv.dir);
  let placeable = 0, shield = 0;
  for (const e of eff) {
    if (e.blocked) continue;
    placeable++;
    const mxp = (e.x1 + e.x2) / 2 - b.x;
    const myp = (e.y1 + e.y2) / 2 - b.y;
    const ml = Math.hypot(mxp, myp) || 1;
    const tl = Math.hypot(E.CX - b.x, E.CY - b.y) || 1;
    const dot = (mxp / ml) * ((E.CX - b.x) / tl) + (myp / ml) * ((E.CY - b.y) / tl);
    shield += Math.max(0, dot);
  }
  if (!placeable) return -Infinity;
  return base + placeable * 30 + shield * 18;
}

module.exports = { makeImprovedCpu, rollout };

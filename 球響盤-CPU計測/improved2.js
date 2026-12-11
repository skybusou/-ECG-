// 改善CPU 2-ply 版 (実験): 自分の手番のロールアウトの後、相手 (現行CPU) の
// 手番まで回して評価する。強打の向き直し・防御のカバーなど「相手の手番で
// 効く力」の価値を 1-ply では測れないための拡張。
'use strict';
const E = require('./engine.js');
const { aliveBalls, cloneState } = E;
const { legalMoves, baselineCpu } = require('./policies.js');
const { gapOf } = require('./runner.js');

// improved.js の baselineScoreFor は export されていないので、ここで再計算する代わりに
// タイブレークは 1-ply 版の統計ではなく簡易スコア (placeable/shield) を使う。
function simpleScore(st, color, mv) {
  const b = mv.ball;
  let base = 0;
  const abyssDist = Math.hypot(b.x - E.CX, b.y - E.CY) - E.abyssR(st);
  if (abyssDist < 70) base -= (70 - abyssDist) * 0.6;
  if (b.type === 'strong') base += 12;
  if (b.type === 'defense') base += 6;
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

function rollout2(st, move, color, rng, foeK) {
  const foe = color === 'green' ? 'red' : 'green';
  const c = cloneState(st);
  const cMove = { ball: c.balls[st.balls.indexOf(move.ball)], dir: move.dir };
  E.applyMove(c, cMove, rng);
  E.runPlay(c);
  const res1 = E.runResolution(c, false, null);
  let ownF = res1.falls[color], foeF = res1.falls[foe];
  let winner = c.winner;
  if (!winner) {
    // 相手の手番 (現行CPUの選択 + ランダムな発射方向を foeK 回平均…ではなく
    // foeK 回のうち 1 回だけをこのロールアウトの続きとして使う)
    c.turn++;
    c.side = foe;
    c.launchedBall = null;
    E.growthCheck(c, null);
    winner = c.winner;
    if (!winner) {
      const foeMove = baselineCpu(c, foe, rng);
      if (foeMove) {
        // clone 側の対応する球を探す (色・種類・座標一致で同定)
        const idx = c.balls.findIndex(b => b.color === foeMove.ball.color && b.type === foeMove.ball.type && Math.abs(b.x - foeMove.ball.x) < 0.01 && Math.abs(b.y - foeMove.ball.y) < 0.01);
        if (idx >= 0) {
          E.applyMove(c, { ball: c.balls[idx], dir: foeMove.dir }, rng);
          E.runPlay(c);
          const res2 = E.runResolution(c, false, null);
          ownF += res2.falls[color];
          foeF += res2.falls[foe];
          winner = c.winner;
        }
      }
    } else {
      // 成長で決着した場合も落下は数える (fallen の差分で近似)
    }
  }
  let exposure = 0;
  for (const b of aliveBalls(c, color)) exposure += Math.max(0, 45 - gapOf(c, b)) / 45;
  return { winner, ownFalls: ownF, foeFalls: foeF, exposure };
}

function makeImprovedCpu2Ply(opts) {
  const K = (opts && opts.K) || 4;          // 自分の発射方向サンプル数
  const prunePerBall = (opts && opts.prunePerBall) || 5;
  return function improvedCpu2(st, color, rng) {
    let cands = legalMoves(st, color);
    if (!cands.length) return null;
    if (prunePerBall > 0) {
      const byBall = new Map();
      for (const mv of cands) {
        if (!byBall.has(mv.ball)) byBall.set(mv.ball, []);
        byBall.get(mv.ball).push(mv);
      }
      cands = [];
      for (const list of byBall.values()) {
        if (list.length <= prunePerBall) { cands.push(...list); continue; }
        const scored = list.map(mv => ({ mv, s: simpleScore(st, color, mv) }));
        scored.sort((a, b) => b.s - a.s);
        cands.push(...scored.slice(0, prunePerBall).map(x => x.mv));
      }
    }
    const foe = color === 'green' ? 'red' : 'green';
    const stats = cands.map(mv => {
      let win = 0, lose = 0, ownF = 0, foeF = 0, exp = 0;
      for (let k = 0; k < K; k++) {
        const r = rollout2(st, mv, color, rng, 1);
        if (r.winner === color) win++;
        else if (r.winner === foe) lose++;
        ownF += r.ownFalls; foeF += r.foeFalls; exp += r.exposure;
      }
      return { mv, pWin: win / K, pLose: lose / K, eOwn: ownF / K, eFoe: foeF / K, eExp: exp / K };
    });
    const EPS = 1e-9;
    const minLose = Math.min(...stats.map(s => s.pLose));
    let pool = stats.filter(s => s.pLose <= minLose + EPS);
    const maxWin = Math.max(...pool.map(s => s.pWin));
    if (maxWin > 0) pool = pool.filter(s => s.pWin >= maxWin - EPS);
    const key3 = s => s.eOwn - s.eFoe;
    const minK3 = Math.min(...pool.map(key3));
    pool = pool.filter(s => key3(s) <= minK3 + 0.05);
    const minK4 = Math.min(...pool.map(s => s.eExp));
    pool = pool.filter(s => s.eExp <= minK4 + 0.05);
    let best = pool[0], bestBase = -Infinity;
    for (const s of pool) {
      const bs = simpleScore(st, color, s.mv);
      if (bs > bestBase) { bestBase = bs; best = s; }
    }
    return { ball: best.mv.ball, dir: best.mv.dir };
  };
}

module.exports = { makeImprovedCpu2Ply };

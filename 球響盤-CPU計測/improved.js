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

// opts: { K: ロールアウト数, prunePerBall: 球ごとに baseline 順位で残す向きの数 (0=全候補),
//         strongBonus: ヒューリスティックの強打ボーナスの上書き (実験用。通常は現行スペースと同じ 12),
//         band3: 辞書式3段目 (期待落差) の同格幅 (既定 0.17 = 追補4で採用された現行スペースの値),
//         band4: 辞書式4段目 (露出) の同格幅 (既定 0.10 = 同上)
//         excludeCombo: 連打の球を候補から外す変種 (追補5 のアブレーション用) }
function makeImprovedCpu(opts) {
  const K = (opts && opts.K) || 8;
  const prunePerBall = (opts && opts.prunePerBall) || 0;
  const strongBonus = (opts && typeof opts.strongBonus === 'number') ? opts.strongBonus : 12;
  const band3 = (opts && typeof opts.band3 === 'number') ? opts.band3 : 0.17;
  const band4 = (opts && typeof opts.band4 === 'number') ? opts.band4 : 0.10;
  const loseTol = (opts && typeof opts.loseTol === 'number') ? opts.loseTol : 0;
  const mergeW = (opts && typeof opts.mergeW === 'number') ? opts.mergeW : null;
  const refineK = (opts && opts.refineK) || 0;
  const refineTop = (opts && opts.refineTop) || 4;
  const forbidComboEmpty = !!(opts && opts.forbidComboWhenNoFoeInside);
  const excludeCombo = !!(opts && opts.excludeCombo);
  return function improvedCpu(st, color, rng) {
    let cands = legalMoves(st, color);
    if (!cands.length) return null;
    if (excludeCombo) {
      // 追補5 用: 連打の球を一切選ばない変種 (壁も強化連打の穴ブレーキも失う)。
      // 他の球が残っている場合に限る (連打しか残っていない極端な局面では元に戻す)。
      const rest = cands.filter(mv => mv.ball.type !== 'combo');
      if (rest.length) cands = rest;
    }
    if (forbidComboEmpty) {
      // 実験用: 内円の中に敵球が1つもいない時は連打の候補を外す (他に候補があれば)
      const foes = aliveBalls(st, color === 'green' ? 'red' : 'green');
      const anyInside = foes.some(f => Math.hypot(f.x - E.CX, f.y - E.CY) < E.innerR());
      if (!anyInside) {
        const rest = cands.filter(mv => mv.ball.type !== 'combo');
        if (rest.length) cands = rest;
      }
    }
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
        const scored = list.map(mv => ({ mv, s: baselineScoreFor(st, color, mv, strongBonus) }));
        scored.sort((a, b) => b.s - a.s);
        cands.push(...scored.slice(0, prunePerBall).map(x => x.mv));
      }
    }
    const foe = color === 'green' ? 'red' : 'green';
    const sampleStats = (mv, k0, acc) => {
      const a = acc || { win: 0, lose: 0, ownF: 0, foeF: 0, exp: 0, foeExp: 0, n: 0 };
      for (let k = 0; k < k0; k++) {
        const r = rollout(st, mv, color, rng);
        if (r.winner === color) a.win++;
        else if (r.winner === foe) a.lose++;
        a.ownF += r.ownFalls; a.foeF += r.foeFalls;
        a.exp += r.exposure; a.foeExp += r.foeExposure; a.n++;
      }
      return a;
    };
    const toStats = (mv, a) => ({
      mv, pWin: a.win / a.n, pLose: a.lose / a.n,
      eOwn: a.ownF / a.n, eFoe: a.foeF / a.n, eExp: a.exp / a.n, eFoeExp: a.foeExp / a.n,
    });
    let stats = cands.map(mv => toStats(mv, sampleStats(mv, K)));
    if (refineK > 0 && stats.length > refineTop) {
      // 二段評価: 3段目のキーで上位 refineTop 件に絞り、追加サンプルで統計を作り直す
      const key3pre = s => s.eOwn - s.eFoe;
      const finalists = [...stats].sort((a, b) => key3pre(a) - key3pre(b)).slice(0, refineTop);
      stats = finalists.map(s => {
        const acc = sampleStats(s.mv, refineK);
        return toStats(s.mv, acc);
      });
    }
    // 禁じ手フィルタ (辞書式):
    //  1. この手で負ける確率が最も低い群に絞る
    //  2. この手で勝てる確率が高いものを優先
    //  3. 期待値で (自落 - 敵落) が小さいもの
    //  4. 自軍の露出 (穴際の自球) が小さく、敵の露出が大きいもの
    //  5. 最後に現行ヒューリスティックでタイブレーク
    const EPS = 1e-9;
    const minLose = Math.min(...stats.map(s => s.pLose));
    let pool = stats.filter(s => s.pLose <= minLose + Math.max(EPS, loseTol));
    const maxWin = Math.max(...pool.map(s => s.pWin));
    if (maxWin > 0) pool = pool.filter(s => s.pWin >= maxWin - EPS);
    if (mergeW !== null) {
      // 実験用: 3段目と4段目を1つのキーに統合する (落差 + mergeW × 露出差) して一括で絞る
      const keyM = s => (s.eOwn - s.eFoe) + mergeW * (s.eExp - 0.6 * s.eFoeExp);
      const minKM = Math.min(...pool.map(keyM));
      pool = pool.filter(s => keyM(s) <= minKM + band3);
    } else {
      const key3 = s => s.eOwn - s.eFoe;
      const minK3 = Math.min(...pool.map(key3));
      pool = pool.filter(s => key3(s) <= minK3 + band3); // 期待落差 band3 以内は同格
      const key4 = s => s.eExp - 0.6 * s.eFoeExp;
      const minK4 = Math.min(...pool.map(key4));
      pool = pool.filter(s => key4(s) <= minK4 + band4);
    }
    let best = pool[0], bestBase = -Infinity;
    for (const s of pool) {
      const bs = baselineScoreFor(st, color, s.mv, strongBonus);
      if (bs > bestBase) { bestBase = bs; best = s; }
    }
    return { ball: best.mv.ball, dir: best.mv.dir, stats: best };
  };
}

// baseline ヒューリスティックにおける (ball, dir) のスコアを再現する
// (タイブレークと候補絞り用。cpuChoose の内部計算と同じ式)
function baselineScoreFor(st, color, mv, strongBonus) {
  const b = mv.ball;
  const mine = aliveBalls(st, color);
  const foes = aliveBalls(st, color === 'green' ? 'red' : 'green');
  const abyssDist = Math.hypot(b.x - E.CX, b.y - E.CY) - E.abyssR(st);
  let nearFoe = 1e9;
  for (const f of foes) nearFoe = Math.min(nearFoe, Math.hypot(b.x - f.x, b.y - f.y));
  let base = 0;
  if (abyssDist < 70) base -= (70 - abyssDist) * 0.6;
  base += Math.max(0, 150 - nearFoe) * 0.35;
  if (b.type === 'strong') base += (typeof strongBonus === 'number' ? strongBonus : 12);
  if (b.type === 'defense') base += 6;
  if (b.type === 'swap') base += 8; // 旧転重時代のスペース cpuCandidates の値を継続 (追補9、新転重でも同値の仮定。奈落にはボーナス無し)。ロールアウトは転重の物理そのものを見る
  if (b.type === 'combo') {
    // 現行スペースのヒューリスティックに合わせる (policies.js と同じ式)
    base += 4;
    for (const f of foes) {
      if (Math.hypot(f.x - E.CX, f.y - E.CY) < E.innerR()) base += 9;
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

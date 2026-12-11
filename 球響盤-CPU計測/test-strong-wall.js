// 検証: 「強打を選んでいるのに、相手側に壁を建てる手は明確な悪手か」
// baseline 自己対戦から局面を集め、強打が打てる局面で強打の全合法手を
// 同一局面からロールアウト (K回) し、壁の向きの分類ごとに成績を比べる。
// 向きの分類: 壁の正面方向 theta=-90°+dir*45° と、強打球→敵球重心の方向の
// 内積が正なら「相手側 (foeSide)」、負なら「自陣側 (ownSide)」。
'use strict';
const E = require('./engine.js');
const { baselineCpu, legalMoves } = require('./policies.js');
const { rollout } = require('./improved.js');

const K = 24;

function collectPositions(ballTypes, want, seedBase) {
  const positions = [];
  const rng = E.mulberry32(seedBase);
  let seed = seedBase;
  while (positions.length < want) {
    const st = E.newGame(ballTypes, seed % 2 ? 'red' : 'green');
    while (!st.winner && st.turn <= E.MAX_TURNS) {
      const mover = st.side;
      const strong = st.balls.find(b => !b.dead && b.color === mover && b.type === 'strong');
      if (strong && st.wallLeft[mover] > 0 && E.anyPlaceable(st, strong)) {
        if (rng() < 0.5) positions.push(E.cloneState(st));
        if (positions.length >= want) break;
      }
      const mv = baselineCpu(st, mover, rng);
      if (!mv) break;
      E.applyMove(st, mv, rng);
      E.runPlay(st);
      E.runResolution(st, false, null);
      if (st.winner) break;
      st.turn++;
      st.side = (st.turn % 2 === 1) ? st.firstSide : (st.firstSide === 'green' ? 'red' : 'green');
      st.launchedBall = null;
      E.growthCheck(st, null);
    }
    seed++;
  }
  return positions;
}

function classify(st, ball, dir) {
  const foe = ball.color === 'green' ? 'red' : 'green';
  const foes = E.aliveBalls(st, foe);
  const cx = foes.reduce((s, b) => s + b.x, 0) / foes.length;
  const cy = foes.reduce((s, b) => s + b.y, 0) / foes.length;
  const theta = -Math.PI / 2 + dir * Math.PI / 4;
  const fx = Math.cos(theta), fy = Math.sin(theta);
  let dx = cx - ball.x, dy = cy - ball.y;
  const dl = Math.hypot(dx, dy) || 1;
  dx /= dl; dy /= dl;
  const dot = fx * dx + fy * dy;
  return { dot, cls: dot > 0 ? 'foeSide' : 'ownSide', direct: dot > Math.cos(Math.PI / 4) };
}

function run(ballTypes, nPos, seedBase, label) {
  const positions = collectPositions(ballTypes, nPos, seedBase);
  const rng = E.mulberry32(seedBase + 999);
  const agg = {};   // cls -> 累積
  const aggBumper = {}; // cls x bumperBucket
  let posUsed = 0;
  const paired = { positions: 0, foeWorseOwn: 0, foeWorseNet: 0, foeWorseLose: 0 };
  for (const st of positions) {
    const mover = st.side;
    const strong = st.balls.find(b => !b.dead && b.color === mover && b.type === 'strong');
    if (!strong) continue;
    const moves = legalMoves(st, mover).filter(m => m.ball === strong && m.dir >= 0);
    if (!moves.length) continue;
    posUsed++;
    const bumperBucket = st.bumpers.length === 0 ? 'b0' : st.bumpers.length <= 2 ? 'b1-2' : 'b3+';
    const perCls = {};
    for (const mv of moves) {
      const { cls, direct } = classify(st, strong, mv.dir);
      let own = 0, foe = 0, lose = 0, win = 0, exp = 0;
      for (let k = 0; k < K; k++) {
        const r = rollout(st, mv, mover, rng);
        own += r.ownFalls; foe += r.foeFalls;
        if (r.winner === mover) win++;
        else if (r.winner) lose++;
        exp += r.exposure;
      }
      const rec = { eOwn: own / K, eFoe: foe / K, pLose: lose / K, pWin: win / K, eExp: exp / K };
      for (const key of [cls, direct ? 'directFoe' : null]) {
        if (!key) continue;
        const a = agg[key] || (agg[key] = { n: 0, eOwn: 0, eFoe: 0, pLose: 0, pWin: 0, eExp: 0 });
        a.n++; a.eOwn += rec.eOwn; a.eFoe += rec.eFoe; a.pLose += rec.pLose; a.pWin += rec.pWin; a.eExp += rec.eExp;
        const bk = key + '|' + bumperBucket;
        const ab = aggBumper[bk] || (aggBumper[bk] = { n: 0, eOwn: 0, eFoe: 0, pLose: 0 });
        ab.n++; ab.eOwn += rec.eOwn; ab.eFoe += rec.eFoe; ab.pLose += rec.pLose;
      }
      const pc = perCls[cls] || (perCls[cls] = { eOwn: [], net: [], pLose: [] });
      pc.eOwn.push(rec.eOwn); pc.net.push(rec.eOwn - rec.eFoe); pc.pLose.push(rec.pLose);
    }
    if (perCls.foeSide && perCls.ownSide) {
      paired.positions++;
      const mean = a => a.reduce((s, x) => s + x, 0) / a.length;
      if (mean(perCls.foeSide.eOwn) > mean(perCls.ownSide.eOwn)) paired.foeWorseOwn++;
      if (mean(perCls.foeSide.net) > mean(perCls.ownSide.net)) paired.foeWorseNet++;
      if (mean(perCls.foeSide.pLose) > mean(perCls.ownSide.pLose)) paired.foeWorseLose++;
    }
  }
  console.log(`\n===== ${label}: 局面 ${posUsed} 件, 強打の合法手ロールアウト K=${K} =====`);
  for (const [key, a] of Object.entries(agg)) {
    console.log(`  ${key}: 手数=${a.n} E[自落]=${(a.eOwn / a.n).toFixed(3)} E[敵落]=${(a.eFoe / a.n).toFixed(3)} P(この手で負け)=${(a.pLose / a.n * 100).toFixed(1)}% P(この手で勝ち)=${(a.pWin / a.n * 100).toFixed(1)}% 露出=${(a.eExp / a.n).toFixed(2)}`);
  }
  console.log('  バンパー数別 (E[自落] / P(負け)):');
  for (const [key, a] of Object.entries(aggBumper)) {
    console.log(`    ${key}: 手数=${a.n} E[自落]=${(a.eOwn / a.n).toFixed(3)} P(負け)=${(a.pLose / a.n * 100).toFixed(1)}%`);
  }
  console.log(`  局面内ペア比較 (両分類の手が存在した ${paired.positions} 局面): 相手側の方が自落が多い ${paired.foeWorseOwn} 件, 純落差が悪い ${paired.foeWorseNet} 件, 負け率が高い ${paired.foeWorseLose} 件`);
}

const t0 = Date.now();
run(3, 220, 2000000, '第1章');
run(4, 220, 3000000, '第2章');
console.log(`\n計測時間: ${((Date.now() - t0) / 1000).toFixed(0)}s`);

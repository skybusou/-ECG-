// 検証その2: 「強打＋相手側の壁」の追加検証。
// Part 1: 分類を「相手のホーム側 (盤の半分)」に変えた同一局面ロールアウト比較。
// Part 2: 現行CPUが強打発射時に実際に相手側の壁をどれだけ選ぶか。
// Part 3: 通し対戦アブレーション — 強打発射時に相手側の壁を避ける現行CPU変種が、
//         現行CPUに勝てるか (壁が残る効果まで含めた総効果を見る)。
'use strict';
const E = require('./engine.js');
const { baselineCpu, legalMoves, } = require('./policies.js');
const { rollout } = require('./improved.js');
const { playGame } = require('./runner.js');

function classifyCentroid(st, ball, dir) {
  const foe = ball.color === 'green' ? 'red' : 'green';
  const foes = E.aliveBalls(st, foe);
  const cx = foes.reduce((s, b) => s + b.x, 0) / foes.length;
  const cy = foes.reduce((s, b) => s + b.y, 0) / foes.length;
  const theta = -Math.PI / 2 + dir * Math.PI / 4;
  let dx = cx - ball.x, dy = cy - ball.y;
  const dl = Math.hypot(dx, dy) || 1;
  return (Math.cos(theta) * dx / dl + Math.sin(theta) * dy / dl) > 0 ? 'foeSide' : 'ownSide';
}
function classifyHalf(ball, dir) {
  const theta = -Math.PI / 2 + dir * Math.PI / 4;
  const fx = Math.cos(theta);
  // 緑の相手は右半分 (+x)、赤の相手は左半分 (-x)
  return (ball.color === 'green' ? fx > 0 : fx < 0) ? 'foeSide' : 'ownSide';
}

// ---------- Part 1 ----------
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
function part1(ballTypes, label) {
  const K = 24;
  const positions = collectPositions(ballTypes, 200, 5000000 + ballTypes);
  const rng = E.mulberry32(6000000 + ballTypes);
  const agg = {};
  for (const st of positions) {
    const mover = st.side;
    const strong = st.balls.find(b => !b.dead && b.color === mover && b.type === 'strong');
    if (!strong) continue;
    for (const mv of legalMoves(st, mover).filter(m => m.ball === strong && m.dir >= 0)) {
      const cls = classifyHalf(strong, mv.dir);
      let own = 0, foe = 0;
      for (let k = 0; k < K; k++) {
        const r = rollout(st, mv, mover, rng);
        own += r.ownFalls; foe += r.foeFalls;
      }
      const a = agg[cls] || (agg[cls] = { n: 0, eOwn: 0, eFoe: 0 });
      a.n++; a.eOwn += own / K; a.eFoe += foe / K;
    }
  }
  console.log(`Part1 (ホーム半分で分類) ${label}:`);
  for (const [k, a] of Object.entries(agg)) {
    console.log(`  ${k}: 手数=${a.n} E[自落]=${(a.eOwn / a.n).toFixed(3)} E[敵落]=${(a.eFoe / a.n).toFixed(3)}`);
  }
}

// ---------- Part 2 ----------
function part2() {
  let strongTurns = 0, foeWall = 0, total = 0;
  const orig = { green: baselineCpu, red: baselineCpu };
  for (let i = 0; i < 120; i++) {
    // ログから数える代わりに、ポリシーをラップして数える
    const counting = (st, color, rng) => {
      const mv = baselineCpu(st, color, rng);
      if (mv && mv.ball.type === 'strong') {
        total++;
        if (mv.dir >= 0) {
          strongTurns++;
          if (classifyCentroid(st, mv.ball, mv.dir) === 'foeSide') foeWall++;
        }
      }
      return mv;
    };
    playGame({ green: counting, red: counting }, { seed: 8000000 + i, ballTypes: 3, firstSide: i % 2 ? 'red' : 'green' });
  }
  console.log(`Part2: 現行CPUの強打発射 ${total} 回中、壁を建てた ${strongTurns} 回、そのうち相手側 (重心分類) は ${foeWall} 回 (${(foeWall / Math.max(1, strongTurns) * 100).toFixed(1)}%)`);
}

// ---------- Part 3 ----------
// 現行CPUの変種: 強打発射で相手側の壁を選んだら、自陣側の最良の向きに差し替える
function baselineScoreFor(st, color, b, dir) {
  const foes = E.aliveBalls(st, color === 'green' ? 'red' : 'green');
  const abyssDist = Math.hypot(b.x - E.CX, b.y - E.CY) - E.abyssR(st);
  let nearFoe = 1e9;
  for (const f of foes) nearFoe = Math.min(nearFoe, Math.hypot(b.x - f.x, b.y - f.y));
  let base = 0;
  if (abyssDist < 70) base -= (70 - abyssDist) * 0.6;
  base += Math.max(0, 150 - nearFoe) * 0.35;
  if (b.type === 'strong') base += 12;
  if (dir < 0) return base;
  const eff = E.effectiveEdgesFor(st, b, dir);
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
function noFoeWallCpu(st, color, rng) {
  const mv = baselineCpu(st, color, rng);
  if (!mv || mv.ball.type !== 'strong' || mv.dir < 0) return mv;
  if (classifyCentroid(st, mv.ball, mv.dir) !== 'foeSide') return mv;
  let bestDir = -1, bestScore = -Infinity;
  for (let d = 0; d < 8; d++) {
    if (classifyCentroid(st, mv.ball, d) !== 'ownSide') continue;
    const s = baselineScoreFor(st, color, mv.ball, d);
    if (s > bestScore) { bestScore = s; bestDir = d; }
  }
  if (bestDir < 0) return mv;
  return { ball: mv.ball, dir: bestDir };
}
function part3(ballTypes, n, seedBase, label) {
  let modWins = 0, baseWins = 0;
  for (let i = 0; i < n; i++) {
    const modColor = i % 2 ? 'red' : 'green';
    const firstSide = (i % 4 < 2) ? 'green' : 'red';
    const policies = modColor === 'green' ? { green: noFoeWallCpu, red: baselineCpu } : { green: baselineCpu, red: noFoeWallCpu };
    const res = playGame(policies, { seed: seedBase + i, ballTypes, firstSide });
    if (res.stuck || !res.winner) continue;
    if (res.winner === modColor) modWins++; else baseWins++;
  }
  console.log(`Part3 ${label}: 相手側の壁を避ける変種 ${modWins}勝 / 現行 ${baseWins}勝 (n=${modWins + baseWins}) → 変種勝率 ${(modWins / Math.max(1, modWins + baseWins) * 100).toFixed(1)}%`);
}

const t0 = Date.now();
part1(3, '第1章');
part1(4, '第2章');
part2();
part3(3, 300, 9000000, '第1章');
part3(4, 200, 9500000, '第2章');
console.log(`計測時間: ${((Date.now() - t0) / 1000).toFixed(0)}s`);

// 改善CPUの1判断あたりの時間を、中盤の局面で測る。
const E = require('./engine.js');
const { baselineCpu } = require('./policies.js');
const { makeImprovedCpu } = require('./improved.js');
const { playGame } = require('./runner.js');

// 中盤局面をいくつか作る: baseline同士で数手進めた状態を集める
function midPositions(ballTypes, count) {
  const states = [];
  const rng = E.mulberry32(777);
  let seed = 5000;
  while (states.length < count) {
    const st = E.newGame(ballTypes, 'green');
    const targetTurn = 5 + Math.floor(rng() * 6);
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
  const states = midPositions(bt, 12);
  for (const [K, prune] of [[6, 5]]) {
    const cpu = makeImprovedCpu({ K, prunePerBall: prune });
    const rng = E.mulberry32(999);
    const t0 = Date.now();
    for (const st of states) cpu(st, st.side, rng);
    const per = (Date.now() - t0) / states.length;
    console.log(`ballTypes=${bt} K=${K} perBall=${prune}: ${per.toFixed(0)} ms/判断`);
  }
}

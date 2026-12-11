// 対戦ランナー: 2つのポリシーで1局を回し、結果と手番ごとの記録を返す。
'use strict';
const E = require('./engine.js');
const { aliveBalls, CX, CY } = E;

// 1局をプレイする。
// policies: { green: fn(st,color,rng)->move, red: fn }
// opts: { ballTypes, firstSide, seed, record: bool }
// 戻り値: { winner, turns, log: [turnRecord...], stuck }
function playGame(policies, opts) {
  const rng = E.mulberry32(opts.seed);
  const st = E.newGame(opts.ballTypes || 3, opts.firstSide || 'green');
  const log = [];
  let guard = 0;
  while (!st.winner && st.turn <= E.MAX_TURNS) {
    const mover = st.side;
    const foe = mover === 'green' ? 'red' : 'green';
    // 手番開始時の特徴量 (判断材料として記録)
    const rec = opts.record ? snapshot(st, mover) : null;
    const move = policies[mover](st, mover, rng);
    if (!move) return { winner: null, turns: st.turn, log, stuck: true };
    if (rec) {
      rec.moveType = move.ball.type;
      rec.moveDir = move.dir;
      rec.moveBallGap = gapOf(st, move.ball);
    }
    E.applyMove(st, move, rng);
    E.runPlay(st);
    const events = [];
    const res = E.runResolution(st, false, events);
    if (rec) {
      rec.ownFalls = res.falls[mover];
      rec.foeFalls = res.falls[foe];
      rec.clawFired = !!res.clawFired;
      // 落下の帰属: 1回目の解決 (発射) か、鉤爪引き寄せ後の2回目の解決か
      const resEvents = events.filter(e => e.kind === 'resolution');
      rec.fallsLaunch = resEvents.length ? resEvents[0].falls : { green: 0, red: 0 };
      rec.fallsAfterClaw = resEvents.length > 1 ? resEvents[1].falls : { green: 0, red: 0 };
      log.push(rec);
    }
    if (st.winner) break;
    // 手番交代
    st.turn++;
    st.side = (st.turn % 2 === 1) ? st.firstSide : (st.firstSide === 'green' ? 'red' : 'green');
    st.launchedBall = null;
    const fallenPreGrowth = { ...st.fallen };
    const g = E.growthCheck(st, null);
    if (g) {
      const gf = { green: st.fallen.green - fallenPreGrowth.green, red: st.fallen.red - fallenPreGrowth.red };
      if (log.length) log[log.length - 1].growthFallsNext = gf;
      if (st.winner && log.length) log[log.length - 1].growthDecided = true;
    }
    if (++guard > E.MAX_TURNS + 10) break;
  }
  return { winner: st.winner, turns: st.turn, log, stuck: false, fallen: { ...st.fallen } };
}

function gapOf(st, b) {
  // 球の縁から深淵の縁までの距離 (小さいほど危険)
  return Math.hypot(b.x - CX, b.y - CY) - b.r - E.abyssR(st);
}
function snapshot(st, mover) {
  const foe = mover === 'green' ? 'red' : 'green';
  const mine = aliveBalls(st, mover), foes = aliveBalls(st, foe);
  return {
    turn: st.turn, mover,
    fallenMine: st.fallen[mover], fallenFoe: st.fallen[foe],
    minOwnGap: Math.min(...mine.map(b => gapOf(st, b))),
    minFoeGap: Math.min(...foes.map(b => gapOf(st, b))),
    ownInDanger: mine.filter(b => gapOf(st, b) < 25).length,
    foeInDanger: foes.filter(b => gapOf(st, b) < 25).length,
    wallLeftMine: st.wallLeft[mover],
    abyssR: E.abyssR(st),
  };
}

module.exports = { playGame, gapOf };

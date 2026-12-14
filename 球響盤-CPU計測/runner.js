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
  const st = E.newGame(opts.ballTypes || 3, opts.firstSide || 'green', opts);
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
    const ws0 = st.wallStats ? { ...st.wallStats } : null;
    const grow0 = JSON.parse(JSON.stringify(st.growStats));
    const naraku0 = JSON.parse(JSON.stringify(st.narakuStats));
    E.applyMove(st, move, rng);
    E.runPlay(st);
    const events = [];
    const res = E.runResolution(st, false, events);
    if (rec) {
      rec.ownFalls = res.falls[mover];
      rec.foeFalls = res.falls[foe];
      rec.clawFired = !!res.clawFired;
      // 連打の壁の手番内訳 (追補5): この手番中の壁反射・壁帰属落下の増分
      if (ws0) {
        const capM = mover === 'green' ? 'Green' : 'Red';
        const capF = foe === 'green' ? 'Green' : 'Red';
        rec.wallReflMover = st.wallStats['refl' + capM] - ws0['refl' + capM];
        rec.wallReflFoe = st.wallStats['refl' + capF] - ws0['refl' + capF];
        rec.wallFallsStrictMover = st.wallStats['fallsStrict' + capM] - ws0['fallsStrict' + capM];
        rec.wallFallsStrictFoe = st.wallStats['fallsStrict' + capF] - ws0['fallsStrict' + capF];
        rec.wallFallsActiveMover = st.wallStats['fallsActive' + capM] - ws0['fallsActive' + capM];
        rec.wallFallsActiveFoe = st.wallStats['fallsActive' + capF] - ws0['fallsActive' + capF];
      }
      // 落下の帰属: 1回目の解決 (発射) か、鉤爪引き寄せ後の2回目の解決か
      const resEvents = events.filter(e => e.kind === 'resolution');
      rec.fallsLaunch = resEvents.length ? resEvents[0].falls : { green: 0, red: 0 };
      rec.fallsAfterClaw = resEvents.length > 1 ? resEvents[1].falls : { green: 0, red: 0 };
      // 新転重・奈落 (追補9): この手番のカウンタ増分 (色ごと) とイベント列
      rec.growDelta = statsDelta(grow0, st.growStats);
      rec.narakuDelta = statsDelta(naraku0, st.narakuStats);
      rec.events = events;
      rec.holesAfter = st.narakuHoles.map(h => ({ ...h }));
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
  return { winner: st.winner, turns: st.turn, log, stuck: false, fallen: { ...st.fallen }, wallStats: { ...st.wallStats },
           growStats: JSON.parse(JSON.stringify(st.growStats)),
           narakuStats: JSON.parse(JSON.stringify(st.narakuStats)) };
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
    // 追補3: 連打の壁の価値の分析用 (手番開始時点で内円の中にいる球の数)
    foeInsideInner: foes.filter(b => Math.hypot(b.x - CX, b.y - CY) < E.innerR()).length,
    ownInsideInner: mine.filter(b => Math.hypot(b.x - CX, b.y - CY) < E.innerR()).length,
    // 追補5: 手番開始時に相手の連打の壁が有効か (相手が前手番に連打を打った)
    wallUpForMover: (() => { const p = E.activePower(st, foe); return !!(p && p.type === 'combo'); })(),
    // 追補6: 連打の球が生きている手番だけを分母にするための記録
    comboAliveMine: mine.some(b => b.type === 'combo'),
    comboEnhancedMine: mine.some(b => b.type === 'combo' && b.enhanced),
    // 追補9: 転重・奈落の球が生きている手番だけを分母にするための記録
    swapAliveMine: mine.some(b => b.type === 'swap'),
    swapEnhancedMine: mine.some(b => b.type === 'swap' && b.enhanced),
    narakuAliveMine: mine.some(b => b.type === 'naraku'),
    narakuEnhancedMine: mine.some(b => b.type === 'naraku' && b.enhanced),
    enlargedMine: mine.filter(b => b.r >= E.GROWN_R).length,
    enlargedFoe: foes.filter(b => b.r >= E.GROWN_R).length,
    holesMine: st.narakuHoles.filter(h => h.owner === mover && h.untilTurn >= st.turn).length,
    holesFoe: st.narakuHoles.filter(h => h.owner === foe && h.untilTurn >= st.turn).length,
  };
}

function statsDelta(before, after) {
  const out = {};
  for (const col of ['green', 'red']) {
    out[col] = {};
    for (const k in after[col]) out[col][k] = after[col][k] - (before[col][k] || 0);
  }
  return out;
}

module.exports = { playGame, gapOf };

// 追補4 診断: 第1章で現行CPU (K=6・上位5向き) がヒューリスティックと互角に落ちた原因を探る。
// - 現行CPU vs ヒューリスティック 150局 (シード集合A: 700000〜700149)
// - CPUの手番ごとに: 選択した種別、ヒューリスティックなら何を選んだか (一致/不一致)、
//   辞書式の各段で候補がどう絞られたか (種別ごとの残存数)、両選択のMC統計の比較
// - CPUが負けた局の敗因 (決定的落下が起きた手番の相手の種別と局面)
'use strict';
const E = require('./engine.js');
const { aliveBalls, cloneState } = E;
const { legalMoves, baselineCpu } = require('./policies.js');
const { makeImprovedCpu, rollout } = require('./improved.js');
const { playGame, gapOf } = require('./runner.js');

const SEED_BASE = 700000;
const N = 150;
const cpu = makeImprovedCpu({ K: 6, prunePerBall: 5 });

// improved.js の選択過程を再現し、各段の残存種別を数える (検証用に選択結果も返す)
function tracedSelect(st, color, rng) {
  const strongBonus = 12;
  let cands = legalMoves(st, color);
  const byBall = new Map();
  for (const mv of cands) {
    if (!byBall.has(mv.ball)) byBall.set(mv.ball, []);
    byBall.get(mv.ball).push(mv);
  }
  const pruned = [];
  for (const list of byBall.values()) {
    if (list.length <= 5) { pruned.push(...list); continue; }
    // baselineScoreFor は export されていないため、policies の baselineCpu の式で代用できない。
    // ここでは improved 本体の選択と別に、候補数の推移だけを数える目的で
    // 「球ごとの向き数」を記録するに留める。
    pruned.push(...list.slice(0, 5));
  }
  return { totalCands: cands.length, balls: byBall.size };
}

const agg = {
  games: 0, cpuWins: 0, heurWins: 0, stuck: 0,
  cpuTurns: 0, heurTurns: 0,
  cpuTypeSel: {}, heurTypeSel: {},
  agree: 0, disagree: 0,
  // 不一致局面で、ヒューリスティック選択の方がMC統計 (K=6, 別rng) でどうだったか
  disHeurBetterKey3: 0, disCpuBetterKey3: 0, disSameKey3: 0,
  disHeurLowerLose: 0, disCpuLowerLose: 0,
  lossCauses: {},       // CPU敗北時: 決定的落下の帰属
  lossByFoeType: {},     // CPU敗北時: 決定的落下が起きた手番の相手の種別
  cpuLossOwnFallsFirst: 0, cpuLossGames: 0,
  turnsSum: 0,
};

function decisiveAttribution(g, loser) {
  // analyze-v3 と同じ帰属: 敗者の落下が決着数に達した瞬間の (mover, phase)
  const decisive = 2; // 第1章: 落下2個で決着
  const cum = { green: 0, red: 0 };
  for (let i = 0; i < g.log.length; i++) {
    const rec = g.log[i];
    const steps = [
      ['launch', rec.fallsLaunch], ['claw', rec.fallsAfterClaw],
    ];
    for (const [phase, falls] of steps) {
      for (const side of ['green', 'red']) {
        cum[side] += falls[side];
        if (side === loser && cum[side] >= decisive) {
          return { mover: rec.mover, phase, moveType: rec.moveType, turnIndex: i };
        }
      }
    }
    if (rec.growthFallsNext) {
      for (const side of ['green', 'red']) {
        cum[side] += rec.growthFallsNext[side];
        if (side === loser && cum[side] >= decisive) return { mover: null, phase: 'growth', moveType: null, turnIndex: i };
      }
    }
  }
  return { mover: null, phase: 'unknown', moveType: null, turnIndex: -1 };
}

const t0 = Date.now();
for (let i = 0; i < N; i++) {
  const cpuColor = i % 2 ? 'red' : 'green';
  const firstSide = (i % 4 < 2) ? 'green' : 'red';
  // CPU側の手番だけ追加記録するために、ラッパーポリシーで包む
  const turnNotes = [];
  const cpuWrapped = (st, color, rng) => {
    const mv = cpu(st, color, rng);
    const heur = baselineCpu(st, color, E.mulberry32(424242));
    const note = { chosenType: mv.ball.type, heurType: heur ? heur.ball.type : null, sameBall: heur ? (heur.ball === mv.ball) : false, chosenStats: mv.stats || null, heurMove: heur };
    turnNotes.push(note);
    return mv;
  };
  const policies = cpuColor === 'green' ? { green: cpuWrapped, red: baselineCpu } : { green: baselineCpu, red: cpuWrapped };
  const res = playGame(policies, { seed: SEED_BASE + i, ballTypes: 3, firstSide, record: true });
  if (res.stuck || !res.winner) { agg.stuck++; continue; }
  agg.games++;
  agg.turnsSum += res.turns;
  const cpuWon = res.winner === cpuColor;
  if (cpuWon) agg.cpuWins++; else agg.heurWins++;
  // 手番記録の集計 (log は両者の手番を含む。mover で振り分ける)
  let noteIdx = 0;
  for (const rec of res.log) {
    if (rec.mover === cpuColor) {
      agg.cpuTurns++;
      agg.cpuTypeSel[rec.moveType] = (agg.cpuTypeSel[rec.moveType] || 0) + 1;
      const note = turnNotes[noteIdx++];
      if (note) {
        if (note.sameBall) agg.agree++; else {
          agg.disagree++;
          // 不一致: ヒューリスティック選択のMC統計を別rngで測り、CPU選択と比較
          // (状態は既に進んでいるので、ここでは記録した chosenStats との比較はできない。
          //  代わりに「不一致率と種別の組み合わせ」だけを数える)
        }
      }
    } else {
      agg.heurTurns++;
      agg.heurTypeSel[rec.moveType] = (agg.heurTypeSel[rec.moveType] || 0) + 1;
    }
  }
  if (!cpuWon) {
    agg.cpuLossGames++;
    const loser = cpuColor;
    const attr = decisiveAttribution(res, loser);
    const key = attr.phase === 'growth' ? 'growth' : (attr.mover === loser ? `own-${attr.phase}` : `foe-${attr.phase}`);
    agg.lossCauses[key] = (agg.lossCauses[key] || 0) + 1;
    if (attr.mover && attr.mover !== loser) {
      agg.lossByFoeType[attr.moveType] = (agg.lossByFoeType[attr.moveType] || 0) + 1;
    }
    // 先に落としたのはどちらか
    let firstFall = null;
    for (const rec of res.log) {
      if (rec.fallsLaunch.green + rec.fallsAfterClaw.green > 0) { firstFall = 'green'; break; }
      if (rec.fallsLaunch.red + rec.fallsAfterClaw.red > 0) { firstFall = 'red'; break; }
    }
    if (firstFall === loser) agg.cpuLossOwnFallsFirst++;
  }
  if ((i + 1) % 50 === 0) console.log(`  ...${i + 1}/${N} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
}

console.log(`\n===== 診断 第1章 現行CPU vs ヒューリスティック (シード ${SEED_BASE}〜${SEED_BASE + N - 1}) =====`);
console.log(`決着 ${agg.games}局 (stuck ${agg.stuck}): 現行CPU ${agg.cpuWins}勝 / ヒューリスティック ${agg.heurWins}勝 → CPU勝率 ${(agg.cpuWins / agg.games * 100).toFixed(1)}%  平均ターン ${(agg.turnsSum / agg.games).toFixed(1)}`);
console.log(`CPU手番 ${agg.cpuTurns}, 選択種別:`, agg.cpuTypeSel);
console.log(`ヒューリスティック手番 ${agg.heurTurns}, 選択種別:`, agg.heurTypeSel);
console.log(`選択の一致 (同じ球): ${agg.agree} / 不一致: ${agg.disagree} (CPU手番の ${(agg.disagree / Math.max(1, agg.agree + agg.disagree) * 100).toFixed(1)}%)`);
console.log(`CPU敗北 ${agg.cpuLossGames}局の敗因帰属:`, agg.lossCauses);
console.log(`CPU敗北時、決定的落下を与えた相手の種別:`, agg.lossByFoeType);
console.log(`CPU敗北局のうち、先に球を落としたのがCPU側だった局: ${agg.cpuLossOwnFallsFirst}/${agg.cpuLossGames}`);
console.log(`計測時間: ${((Date.now() - t0) / 1000).toFixed(0)}s`);

// 追補3: 新しい能力セットの単体サニティテスト。
// 1. 強打 (強化前): 当たった相手の球は速さ 50%減 + 穴へまっ直ぐ飛ぶ
// 2. 強打 (強化後): 速さ 80%減 + 穴へまっ直ぐ飛ぶ
// 3. 連打の壁 (一方通行の罠): 相手の球は外→内は通過・内→外は反射 / 自軍の球は無干渉
// 4. 強化防御: 自軍の球に穴ブレーキが掛からない / 連打: 自分の出番の相手は ×0.25 / 強化連打: ×0.1
// 6. 新転重 (追補9): 配置・拡大と分離・持続・両陣営同時・縁基準の落下/ブレーキ・箱
// 7. 奈落 (追補9): 再発射・穴の生成条件/上限/持続・相手専用・遅れ生成の発動場面・clone
'use strict';
const E = require('./engine.js');
const { CX, CY } = E;
let fails = 0;
function check(name, cond, extra) {
  console.log(`${cond ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
  if (!cond) fails++;
}
function approx(a, b, eps) { return Math.abs(a - b) <= (eps || 1e-6); }

// --- 1&2: 強打の当たり ---
{
  const st = E.newGame(3, 'green');
  st.rng = E.mulberry32(42);
  const g = st.balls.find(b => b.color === 'green' && b.type === 'strong');
  const r = st.balls.find(b => b.color === 'red' && b.type === 'defense');
  // 赤を中心から右に 150px の位置に置き、右向き 1000px/s で動かして緑と正面衝突させる
  r.x = CX + 150; r.y = CY; r.vx = 0; r.vy = 0; r.stopped = true;
  g.x = r.x - 30; g.y = CY; g.vx = 1000; g.vy = 0; g.stopped = false;
  st.sidePower.green = { type: 'strong', enhanced: false, untilTurn: 99 };
  st.turn = 1;
  E.collidePair(st, g, r);
  const rs = E.ballSpeed(r);
  // 物理の交換では赤は 1000px/s を得るはず → 強打で 50%減の 500 になり、向きは穴方向 = -x
  check('強打(強化前) 速さが50%減', approx(rs, 500, 1), `speed=${rs.toFixed(1)}`);
  check('強打(強化前) 向きは穴方向', r.vx < 0 && approx(r.vy, 0, 1), `v=(${r.vx.toFixed(1)},${r.vy.toFixed(1)})`);

  // 強化後: 穴へまっ直ぐ = -x
  const st2 = E.newGame(3, 'green');
  st2.rng = E.mulberry32(42);
  const g2 = st2.balls.find(b => b.color === 'green' && b.type === 'strong');
  const r2 = st2.balls.find(b => b.color === 'red' && b.type === 'defense');
  r2.x = CX + 150; r2.y = CY; r2.vx = 0; r2.vy = 0; r2.stopped = true;
  g2.x = r2.x - 30; g2.y = CY; g2.vx = 1000; g2.vy = 0; g2.stopped = false;
  st2.sidePower.green = { type: 'strong', enhanced: true, untilTurn: 99 };
  st2.turn = 1;
  E.collidePair(st2, g2, r2);
  const rs2 = E.ballSpeed(r2);
  check('強打(強化後) 速さが80%減', approx(rs2, 200, 1), `speed=${rs2.toFixed(1)}`);
  check('強打(強化後) 向きは穴方向', r2.vx < 0 && approx(r2.vy, 0, 1), `v=(${r2.vx.toFixed(1)},${r2.vy.toFixed(1)})`);

  // 力が無い時は通常物理 (速さ 1000 のまま)
  const st3 = E.newGame(3, 'green');
  st3.rng = E.mulberry32(42);
  const g3 = st3.balls.find(b => b.color === 'green' && b.type === 'strong');
  const r3 = st3.balls.find(b => b.color === 'red' && b.type === 'defense');
  r3.x = CX + 150; r3.y = CY; r3.vx = 0; r3.vy = 0; r3.stopped = true;
  g3.x = r3.x - 30; g3.y = CY; g3.vx = 1000; g3.vy = 0; g3.stopped = false;
  st3.turn = 1;
  E.collidePair(st3, g3, r3);
  check('強打なしは通常物理', approx(E.ballSpeed(r3), 1000, 1), `speed=${E.ballSpeed(r3).toFixed(1)}`);
}

// --- 3: 連打の壁 ---
{
  const st = E.newGame(4, 'green');
  st.rng = E.mulberry32(7);
  st.turn = 1; st.side = 'green';
  st.sidePower.green = { type: 'combo', enhanced: false, untilTurn: 2 };
  const ir = E.innerR();
  // 赤球を内円の内側 (中心から ir-40) に置き、外向きに速く動かす → 壁で跳ね返り内側に留まる
  const r = st.balls.find(b => b.color === 'red' && b.type === 'defense');
  r.x = CX + (ir - 40); r.y = CY; r.vx = 1200; r.vy = 0; r.stopped = false;
  for (const b of st.balls) E.refreshInnerSide(st, b);
  let maxDist = 0;
  for (let i = 0; i < 120; i++) {
    E.stepBall(st, r, 1 / 60 / 8);
    const d = Math.hypot(r.x - CX, r.y - CY);
    if (!r.stopped) maxDist = Math.max(maxDist, d);
    if (r.stopped) break;
  }
  check('連打の壁: 相手の球は内円から出られない', maxDist <= ir + 0.01, `maxDist=${maxDist.toFixed(1)} innerR=${ir.toFixed(1)}`);

  // 緑球 (壁を立てる側) は無干渉で外へ出られる
  const g = st.balls.find(b => b.color === 'green' && b.type === 'defense');
  g.x = CX + (ir - 40); g.y = CY; g.vx = 1200; g.vy = 0; g.stopped = false;
  E.refreshInnerSide(st, g);
  let gMax = 0;
  for (let i = 0; i < 30; i++) {
    E.stepBall(st, g, 1 / 60 / 8);
    gMax = Math.max(gMax, Math.hypot(g.x - CX, g.y - CY));
    if (gMax > ir + 5) break;
  }
  check('連打の壁: 自軍の球は通り抜ける', gMax > ir + 5, `maxDist=${gMax.toFixed(1)}`);

  // 外側の相手の球は中へ入れる (一方通行の罠)
  const r2 = st.balls.find(b => b.color === 'red' && b.type === 'strong');
  r2.x = CX + (ir + 60); r2.y = CY; r2.vx = -1200; r2.vy = 0; r2.stopped = false;
  E.refreshInnerSide(st, r2);
  let minDist = Infinity;
  for (let i = 0; i < 120; i++) {
    E.stepBall(st, r2, 1 / 60 / 8);
    const d = Math.hypot(r2.x - CX, r2.y - CY);
    if (!r2.stopped) minDist = Math.min(minDist, d);
    if (r2.stopped) break;
  }
  check('連打の壁(罠): 外の相手の球は中へ入れる', minDist < ir - 5, `minDist=${minDist.toFixed(1)}`);

  // 旧形 'both' では外側の相手の球は中へ入れない
  const stb = E.newGame(4, 'green', { comboWallModeFor: { green: 'both' } });
  stb.turn = 1; stb.side = 'green';
  stb.sidePower.green = { type: 'combo', enhanced: false, untilTurn: 2 };
  const rb = stb.balls.find(b => b.color === 'red' && b.type === 'strong');
  rb.x = CX + (ir + 60); rb.y = CY; rb.vx = -1200; rb.vy = 0; rb.stopped = false;
  E.refreshInnerSide(stb, rb);
  let minDistB = Infinity;
  for (let i = 0; i < 120; i++) {
    E.stepBall(stb, rb, 1 / 60 / 8);
    const d = Math.hypot(rb.x - CX, rb.y - CY);
    if (!rb.stopped) minDistB = Math.min(minDistB, d);
    if (rb.stopped) break;
  }
  check('連打の壁(両方向・旧形): 外の相手の球は入れない', minDistB >= ir - 0.01, `minDist=${minDistB.toFixed(1)}`);

  // 'none' では内側の相手の球も外へ出られる
  const stn = E.newGame(4, 'green', { comboWallModeFor: { green: 'none' } });
  stn.turn = 1; stn.side = 'green';
  stn.sidePower.green = { type: 'combo', enhanced: false, untilTurn: 2 };
  const rn = stn.balls.find(b => b.color === 'red' && b.type === 'defense');
  rn.x = CX + (ir - 40); rn.y = CY; rn.vx = 1200; rn.vy = 0; rn.stopped = false;
  E.refreshInnerSide(stn, rn);
  let maxDistN = 0;
  for (let i = 0; i < 60; i++) {
    E.stepBall(stn, rn, 1 / 60 / 8);
    maxDistN = Math.max(maxDistN, Math.hypot(rn.x - CX, rn.y - CY));
    if (maxDistN > ir + 5) break;
  }
  check('連打の壁なし: 内の相手の球は外へ出られる', maxDistN > ir + 5, `maxDist=${maxDistN.toFixed(1)}`);
}

// --- 4: 穴ブレーキの係数 ---
{
  const st = E.newGame(3, 'green');
  st.turn = 1; st.side = 'green';
  const g = st.balls.find(b => b.color === 'green');
  const r = st.balls.find(b => b.color === 'red');
  check('通常: 自軍 0.8', E.abyssFactorFor(st, g) === 0.8);
  check('通常: 相手 0.4', E.abyssFactorFor(st, r) === 0.4);
  st.sidePower.green = { type: 'defense', enhanced: true, untilTurn: 2 };
  check('強化防御: 自軍は 1 (ブレーキ無し)', E.abyssFactorFor(st, g) === 1);
  check('強化防御: 相手は 0.4 のまま (旧 0.2 は廃止)', E.abyssFactorFor(st, r) === 0.4);
  st.sidePower.green = { type: 'combo', enhanced: true, untilTurn: 2 };
  check('強化連打: 自分の出番の相手は 0.1', E.abyssFactorFor(st, r) === 0.1);
  check('強化連打: 自軍は 0.8 のまま', E.abyssFactorFor(st, g) === 0.8);
  st.sidePower.green = { type: 'combo', enhanced: false, untilTurn: 2 };
  check('連打 (未強化): 自分の出番の相手は 0.25', E.abyssFactorFor(st, r) === 0.25);
  check('連打 (未強化): 自軍は 0.8 のまま', E.abyssFactorFor(st, g) === 0.8);
  st.side = 'red'; st.turn = 2;
  check('連打 (未強化): 相手の出番では効かず、相手から見た自軍の球は 0.4', E.abyssFactorFor(st, g) === 0.4);
}

// --- 5: 同時決着は出番側の負け ---
for (const side of ['green', 'red']) {
  const st = E.newGame(4, side);
  st.turn = 1; st.side = side;
  // 両軍とも残り1球にする (残す球は穴から遠くへ置く)
  const keep = { green: 0, red: 0 };
  for (const b of st.balls) {
    if (keep[b.color] === 0) { keep[b.color]++; b.x = CX + (b.color === 'green' ? -350 : 350); b.y = CY; }
    else b.dead = true;
    b.vx = 0; b.vy = 0; b.stopped = true;
  }
  E.runResolution(st, false, null);
  const expect = side === 'green' ? 'red' : 'green';
  check(`同時決着: ${side}の出番なら${side}の負け`, st.winner === expect, `winner=${st.winner}`);
}


// --- 6: 新《転重》 ---
function parkOthers(st, keep) {
  const slots = [[-350, -350], [-350, 350], [350, -350], [350, 350], [-350, 0], [350, 0], [0, -350], [0, 350]];
  let i = 0;
  for (const b of st.balls) {
    if (keep.includes(b)) continue;
    b.x = CX + slots[i][0]; b.y = CY + slots[i][1]; i++;
    b.vx = 0; b.vy = 0; b.stopped = true;
  }
}
function segDist(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1;
  const l2 = dx * dx + dy * dy;
  let t = l2 > 0 ? ((px - x1) * dx + (py - y1) * dy) / l2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + dx * t), py - (y1 + dy * t));
}
{
  // 初期配置: 第3章4構成とも両陣営の置換種の位置に転重が入り、箱は第1章の6地点に固定
  for (const rep of ['strong', 'defense', 'claw', 'combo']) {
    const st = E.newGame(4, 'green', { swapReplace: rep });
    const swaps = st.balls.filter(b => b.type === 'swap');
    const base = E.newGame(4, 'green');
    const angOk = swaps.every(b => base.balls.some(o => o.color === b.color && o.type === rep && Math.abs(o.homeAng - b.homeAng) < 1e-9));
    const boxSpots = Object.keys(st.squareGoneBySide.green).length;
    check(`転重配置(${rep}): 2球・位置継承・箱6点`,
      st.balls.length === 8 && swaps.length === 2 && angOk && boxSpots === 6 &&
      swaps.every(b => b.homeType === rep) && !st.balls.some(b => b.type === rep),
      `swaps=${swaps.length} boxSpots=${boxSpots}`);
  }
  check('転重なし: 第1章・第2章は従来通り',
    !E.newGame(3, 'green').balls.some(b => b.type === 'swap') &&
    !E.newGame(4, 'green').balls.some(b => b.type === 'swap'));

  // 拡大と分離: 相手全球が34、自軍は17。球同士・壁・バンパー・淵から2px以上の隙間
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo' });
    const sw = st.balls.find(b => b.color === 'green' && b.type === 'swap');
    const reds = st.balls.filter(b => b.color === 'red');
    sw.x = CX + 150; sw.y = CY;
    reds[0].x = CX + 195; reds[0].y = CY;          // 発射球と45px (拡大後51必要)
    reds[1].x = CX + 195; reds[1].y = CY + 50;     // 赤同士50px (拡大後68必要)
    reds[2].x = CX + 430; reds[2].y = CY;          // 盤の淵近く
    reds[3].x = CX - 200; reds[3].y = CY - 200;
    parkOthers(st, [sw, ...reds]);
    st.walls.push({ x1: CX + 195, y1: CY + 85, x2: CX + 240, y2: CY + 85, by: sw, seq: 99 });
    st.bumpers.push({ x: CX - 200, y: CY - 155, r: 17, cool: 0, src: sw });
    for (const b of st.balls) { b.vx = 0; b.vy = 0; b.stopped = true; }
    E.applyMove(st, { ball: sw, dir: -1 }, E.mulberry32(3));
    check('転重: 相手全球が半径34・自軍は17',
      reds.every(b => b.r === 34) && st.balls.filter(b => b.color === 'green').every(b => b.r === 17));
    let minBallGap = Infinity;
    const alive = st.balls.filter(b => !b.dead);
    for (let i = 0; i < alive.length; i++) for (let j = i + 1; j < alive.length; j++) {
      const A = alive[i], B = alive[j];
      minBallGap = Math.min(minBallGap, Math.hypot(A.x - B.x, A.y - B.y) - A.r - B.r);
    }
    const wallGap = Math.min(...alive.map(b => segDist(b.x, b.y, CX + 195, CY + 85, CX + 240, CY + 85) - b.r - 3.5));
    const bumperGap = Math.min(...alive.map(b => Math.hypot(b.x - (CX - 200), b.y - (CY - 155)) - b.r - 17));
    check('転重: 成長直後の分離で球同士・壁・バンパーから2px以上の隙間',
      minBallGap >= 2 - 1e-6 && wallGap >= 2 - 1e-6 && bumperGap >= 2 - 1e-6,
      `ball=${minBallGap.toFixed(2)} wall=${wallGap.toFixed(2)} bumper=${bumperGap.toFixed(2)}`);
    check('転重: 発射速度は通常通り3000', approx(E.ballSpeed(sw), 3000, 1));
    check('転重: 未強化の力は発射した出番だけ',
      st.sidePower.green.untilTurn === st.turn && st.growStats.green.activations === 1);
    // 次の相手の出番の開始で縮小する
    st.turn = 2; st.side = 'red';
    E.growthCheck(st, null);
    check('転重(未強化): 次の相手の出番で17に戻る', reds.every(b => b.r === 17));
  }
  // 強化は2ターン (次の相手の出番まで拡大、自分の次の出番で戻る)
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo' });
    const sw = st.balls.find(b => b.color === 'green' && b.type === 'swap');
    sw.enhanced = true;
    E.applyMove(st, { ball: sw, dir: -1 }, E.mulberry32(3));
    const reds = st.balls.filter(b => b.color === 'red');
    st.turn = 2; st.side = 'red'; E.growthCheck(st, null);
    const duringFoe = reds.every(b => b.r === 34);
    st.turn = 3; st.side = 'green'; E.growthCheck(st, null);
    check('転重(強化): 相手の出番まで34、自分の次の出番で17',
      duringFoe && reds.every(b => b.r === 17) && st.growStats.green.enhancedActivations === 1);
  }
  // 両陣営同時拡大と重ね掛けなし
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo' });
    const gsw = st.balls.find(b => b.color === 'green' && b.type === 'swap');
    const rsw = st.balls.find(b => b.color === 'red' && b.type === 'swap');
    gsw.enhanced = true;
    E.applyMove(st, { ball: gsw, dir: -1 }, E.mulberry32(3));
    st.turn = 2; st.side = 'red'; E.growthCheck(st, null);
    E.applyMove(st, { ball: rsw, dir: -1 }, E.mulberry32(4));
    check('転重: 両陣営の球が同時に34になり得る',
      st.balls.every(b => b.r === 34));
    // 既に34の球を再び転重の対象にしても68にはならない
    st.turn = 3; st.side = 'green'; E.growthCheck(st, null);
    E.applyMove(st, { ball: gsw, dir: -1 }, E.mulberry32(5));
    check('転重: 重ね掛けで4倍にはならない',
      st.balls.filter(b => b.color === 'red').every(b => b.r === 34));
  }
  // アブレーション: 効果なし側は拡大しない
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo', noSwapFor: { green: true } });
    const sw = st.balls.find(b => b.color === 'green' && b.type === 'swap');
    E.applyMove(st, { ball: sw, dir: -1 }, E.mulberry32(3));
    check('転重: noSwapFor の側は拡大しない (対照用)',
      st.balls.every(b => b.r === 17) && st.growStats.green.activations === 0);
  }
  // 落下判定は現在の半径による縁基準。拡大中の落下として数える
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo' });
    st.turn = 1; st.side = 'green';
    st.sidePower.green = { type: 'swap', enhanced: false, untilTurn: 1 };
    E.refreshRadii(st, false);
    const reds = st.balls.filter(b => b.color === 'red');
    reds[0].x = CX + E.abyssR(st) + 34; reds[0].y = CY;       // 縁が接する → 落ちる
    reds[1].x = CX - (E.abyssR(st) + 34 + 9); reds[1].y = CY; // 隙間9px → 落ちない・押されない
    parkOthers(st, [reds[0], reds[1]]);
    st.launchedBall = st.balls.find(b => b.color === 'green' && b.type === 'strong');
    E.runResolution(st, false, null);
    check('転重: 拡大球は縁基準で落ち、隙間9pxの拡大球は残る',
      reds[0].dead && !reds[1].dead && st.growStats.green.enlargedFalls === 1 &&
      st.growStats.green.enlargedAbyssFalls === 1);
  }
  // 穴ブレーキも現在の半径で入る (中心が穴の外でも縁が入れば減速)
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo' });
    st.turn = 1; st.side = 'green';
    st.sidePower.green = { type: 'swap', enhanced: false, untilTurn: 1 };
    E.refreshRadii(st, false);
    const r = st.balls.find(b => b.color === 'red');
    r.x = CX + E.abyssR(st) + 30; r.y = CY; r.vx = 1000; r.vy = 0; r.stopped = false; r.abyssSlowIn = false;
    E.updateAbyssSlow(st, r);
    check('転重: 拡大球は縁が深淵に入った時点でブレーキ (相手×0.4)',
      approx(E.ballSpeed(r), 400, 1), `speed=${E.ballSpeed(r).toFixed(1)}`);
  }
  // 箱は第1章の6地点に固定: 配置が8球になっても地点は動かず、連打の位置には無い
  {
    const st = E.newGame(4, 'green', { swapReplace: 'defense' });
    const claimer = st.balls.find(b => b.color === 'green' && b.type === 'strong');
    const sp = E.squareSpotPos('green', 'defense');
    claimer.x = sp.x; claimer.y = sp.y;
    E.checkEnhance(st);
    check('転重: 鈍重の地点の箱は第1章の位置のまま強化できる', claimer.enhanced === true);
    const st2 = E.newGame(4, 'green', { swapReplace: 'combo' });
    const owner2 = st2.balls.find(b => b.type === 'swap' && b.color === 'green');
    const claimer2 = st2.balls.find(b => b.color === 'green' && b.type === 'strong');
    const sp2 = E.squarePosFor(owner2);
    claimer2.x = sp2.x; claimer2.y = sp2.y;
    E.checkEnhance(st2);
    check('転重: 連打の位置には箱が無い', claimer2.enhanced === false);
  }
}

// --- 7: 《奈落》 ---
function narakuSetup(opts) {
  const o = opts || {};
  const st = E.newGame(4, 'green', {
    swapReplace: o.swapReplace || 'combo',
    narakuReplace: o.narakuReplace || 'swap',
    noNarakuFor: o.noNarakuFor,
  });
  st.turn = o.turn || 1; st.side = o.side || 'green';
  st.rng = E.mulberry32(o.seed == null ? 11 : o.seed);
  const ball = st.balls.find(b => b.color === 'green' && b.type === 'naraku');
  if (o.enhanced) ball.enhanced = true;
  ball.x = CX + 200; ball.y = CY; ball.vx = 0; ball.vy = 0; ball.stopped = true;
  parkOthers(st, [ball]);
  return { st, ball };
}
function launchNarakuManually(st, ball, legStart) {
  // applyMove を経ずに「発射して止まった」状態を作る (脚の開始位置を制御するため)
  st.launchedBall = ball;
  st.narakuTurn = {
    owner: 'green', ball, enhanced: ball.enhanced,
    legStart, legIndex: 0, holesCreated: 0, relaunches: 0,
  };
  st.narakuStats.green.plays++;
}
{
  // 第4章の配置: 奈落が転重を置き換える構成と、他の種を置き換える構成
  {
    const a = E.newGame(4, 'green', { swapReplace: 'combo', narakuReplace: 'swap' });
    check('奈落配置(転重と置換): 奈落2球・転重なし・箱6点',
      a.balls.filter(b => b.type === 'naraku').length === 2 &&
      !a.balls.some(b => b.type === 'swap') &&
      Object.keys(a.squareGoneBySide.green).length === 6);
    const b = E.newGame(4, 'green', { swapReplace: 'defense', narakuReplace: 'claw' });
    check('奈落配置(鉤爪と置換): 奈落2球・転重2球・鉤爪なし',
      b.balls.filter(x => x.type === 'naraku').length === 2 &&
      b.balls.filter(x => x.type === 'swap').length === 2 &&
      !b.balls.some(x => x.type === 'claw'));
  }
  // 完全移動 (ちょうど34) で穴+再発射。壁・バンパーは増えない。遅れ生成の待機は置かれない
  {
    const { st, ball } = narakuSetup({});
    st.walls.push({ x1: CX - 300, y1: CY - 300, x2: CX - 260, y2: CY - 300, by: ball, seq: 1 });
    launchNarakuManually(st, ball, { x: ball.x - 34, y: ball.y });
    const walls0 = st.walls.length, bumpers0 = st.bumpers.length + st.pendingBumpers.length;
    E.runResolution(st, false, null);
    const ns = st.narakuStats.green;
    check('奈落: 完全移動34pxで停止位置に穴ができ再発射される',
      ns.holesCreated === 1 && ns.relaunches === 1 && st.narakuHoles.length === 1 &&
      st.narakuHoles[0].x === CX + 200 && st.narakuHoles[0].y === CY &&
      st.narakuHoles[0].r === 17 && st.narakuHoles[0].owner === 'green' &&
      st.narakuHoles[0].untilTurn === 2,
      `holes=${ns.holesCreated} relaunches=${ns.relaunches}`);
    check('奈落: 再発射で壁・バンパーは増えず、遅れ生成の待機も置かれない',
      st.walls.length === walls0 && st.bumpers.length + st.pendingBumpers.length === bumpers0 &&
      st.narakuPending.green === null);
    // 穴は次の相手の出番まで残り、自分の次の出番で消える
    st.turn = 2; st.side = 'red'; E.growthCheck(st, null);
    const aliveNext = st.narakuHoles.length === 1;
    st.turn = 3; st.side = 'green'; E.growthCheck(st, null);
    check('奈落: 穴は作成出番+次の相手出番まで残り、自分の次の出番で消える',
      aliveNext && st.narakuHoles.length === 0);
  }
  // 移動不足 (33.9) では穴は出来ないが再発射はされ、遅れ生成の待機が置かれる
  {
    const { st, ball } = narakuSetup({});
    launchNarakuManually(st, ball, { x: ball.x - 33.9, y: ball.y });
    E.runResolution(st, false, null);
    const ns = st.narakuStats.green;
    check('奈落: 移動不足では穴なし・再発射あり・遅れ生成の待機あり',
      ns.holesCreated === 0 && ns.relaunches === 1 && ns.incompleteLegs === 1 &&
      st.narakuPending.green !== null && st.narakuPending.green.deadlineTurn === 2);
  }
  // 1回目の発射で落ちたら再発射も穴も待機も無い
  {
    const { st, ball } = narakuSetup({});
    ball.x = CX + 20; ball.y = CY;
    launchNarakuManually(st, ball, { x: CX + 200, y: CY });
    E.runResolution(st, false, null);
    const ns = st.narakuStats.green;
    check('奈落: 1回目で落ちたら再発射も穴も無い',
      ball.dead && ns.relaunches === 0 && ns.holesCreated === 0 &&
      ns.narakuFellFirstLeg === 1 && st.narakuPending.green === null);
  }
  // 強化は再発射2回・穴最大2つ
  {
    const { st, ball } = narakuSetup({ enhanced: true, seed: 11 });
    launchNarakuManually(st, ball, { x: ball.x - 100, y: ball.y });
    E.runResolution(st, false, null);
    const ns = st.narakuStats.green;
    check('奈落(強化): 再発射2回・穴2つまで',
      ns.relaunches === 2 && ns.holesCreated === 2 && st.narakuHoles.length === 2 &&
      st.narakuPending.green === null,
      `relaunches=${ns.relaunches} holes=${ns.holesCreated}`);
  }
  // 穴に落ちるのは相手だけ (自軍は穴の上でも落ちない)
  {
    const { st, ball } = narakuSetup({ turn: 2, side: 'red' });
    E.createNarakuHole(st, 'green', CX + 200, CY, { untilTurn: 2, cap: 1 });
    const greenOther = st.balls.find(b => b.color === 'green' && b.type === 'strong');
    const redBall = st.balls.find(b => b.color === 'red' && b.type === 'strong');
    greenOther.x = CX + 200; greenOther.y = CY;
    redBall.x = CX + 230; redBall.y = CY;
    ball.x = CX - 350; ball.y = CY - 350;
    parkOthers(st, [ball, greenOther, redBall]);
    st.launchedBall = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    E.runResolution(st, false, null);
    check('奈落: 穴に落ちるのは相手だけ',
      redBall.dead && !greenOther.dead && st.narakuStats.green.holeFalls === 1);
  }
  // 穴のブレーキ: 相手の球だけ、入った瞬間に1回 ×0.2。出ると再び有効になる。
  // 深淵側の力が有効な局面でも、穴のブレーキは自身の定義通り ×0.2 で独立に計算される
  {
    const { st } = narakuSetup({});
    E.createNarakuHole(st, 'green', CX + 200, CY, { untilTurn: 99, cap: 1 });
    const foe = st.balls.find(b => b.color === 'red' && b.type === 'strong');
    foe.x = CX + 200; foe.y = CY; foe.vx = 1000; foe.vy = 0;
    E.updateNarakuSlow(st, foe);
    const once = approx(E.ballSpeed(foe), 200, 1);
    E.updateNarakuSlow(st, foe); // 穴の中にいる間は再発しない
    const notTwice = approx(E.ballSpeed(foe), 200, 1);
    foe.x = CX - 300; foe.y = CY - 300; E.updateNarakuSlow(st, foe); // 穴の外に出る
    foe.x = CX + 200; foe.y = CY; E.updateNarakuSlow(st, foe);       // 再び入る
    const again = approx(E.ballSpeed(foe), 40, 1);
    const own = st.balls.find(b => b.color === 'green' && b.type === 'strong');
    own.x = CX + 200; own.y = CY; own.vx = 1000; own.vy = 0;
    E.updateNarakuSlow(st, own);
    const ownFree = approx(E.ballSpeed(own), 1000, 1);
    st.sidePower.green = { type: 'combo', enhanced: true, untilTurn: 99 };
    st.sidePower.red = { type: 'defense', enhanced: true, untilTurn: 99 };
    const foe2 = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    foe2.x = CX + 200; foe2.y = CY; foe2.vx = 1000; foe2.vy = 0;
    E.updateNarakuSlow(st, foe2);
    const unaffected = approx(E.ballSpeed(foe2), 200, 1);
    check('奈落: 穴のブレーキは相手だけに×0.2・入った瞬間に1回・再入で再び・深淵側の力と独立',
      once && notTwice && again && ownFree && unaffected,
      `once=${once} notTwice=${notTwice} again=${again} own=${ownFree} unaff=${unaffected}`);
  }
  // 上限: 未強化で新しい穴ができると古い穴は消える。強化では同箇所に2つ重なる
  {
    const { st } = narakuSetup({});
    E.createNarakuHole(st, 'green', CX + 100, CY, { untilTurn: 2, cap: 1 });
    E.createNarakuHole(st, 'green', CX + 200, CY, { untilTurn: 2, cap: 1 });
    const replaced = st.narakuHoles.length === 1 && st.narakuHoles[0].x === CX + 200;
    E.createNarakuHole(st, 'green', CX + 200, CY, { untilTurn: 2, cap: 2 });
    check('奈落: 未強化は新しい穴で古い穴が消え、強化は同箇所に重なる',
      replaced && st.narakuHoles.length === 2 &&
      st.narakuHoles.every(h => h.x === CX + 200));
  }
  // 遅れ生成の発動場面: 次の相手の出番に弾かれて完全移動したら元の位置に穴ができ、
  // その停止判定で元の位置に止まっていた相手球が落ちる。穴はその出番限り
  {
    const { st, ball } = narakuSetup({ turn: 2, side: 'red' });
    const origin = { x: CX + 200, y: CY };
    st.narakuPending.green = { ball, origin, deadlineTurn: 2, enhanced: false };
    ball.x = CX + 300; ball.y = CY; // 弾かれて100px移動して止まった
    const redBall = st.balls.find(b => b.color === 'red' && b.type === 'strong');
    redBall.x = origin.x; redBall.y = origin.y; // 元の位置に止まっている相手球
    parkOthers(st, [ball, redBall]);
    st.launchedBall = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    const events = [];
    E.runResolution(st, false, events);
    const ns = st.narakuStats.green;
    check('奈落・遅れ生成: 元の位置に穴ができ、その判定で相手球が落ちる',
      ns.delayedCreated === 1 && ns.delayedHoleFalls === 1 && redBall.dead && !ball.dead &&
      st.narakuHoles.length === 1 && st.narakuHoles[0].x === origin.x &&
      st.narakuHoles[0].untilTurn === 2 && st.narakuPending.green === null &&
      events.some(e => e.kind === 'narakuDelayedHole'));
    st.turn = 3; st.side = 'green'; E.growthCheck(st, null);
    check('奈落・遅れ生成: 穴はその出番限りで、自分の出番には消えている',
      st.narakuHoles.length === 0);
  }
  // 遅れ生成: 移動不足なら穴は出来ず、待機も終わる
  {
    const { st, ball } = narakuSetup({ turn: 2, side: 'red' });
    const origin = { x: CX + 200, y: CY };
    st.narakuPending.green = { ball, origin, deadlineTurn: 2, enhanced: false };
    ball.x = CX + 220; ball.y = CY; // 20pxだけ移動
    const redBall = st.balls.find(b => b.color === 'red' && b.type === 'strong');
    redBall.x = origin.x; redBall.y = origin.y;
    parkOthers(st, [ball, redBall]);
    st.launchedBall = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    E.runResolution(st, false, null);
    check('奈落・遅れ生成: 移動不足では穴は出来ない',
      st.narakuStats.green.delayedCreated === 0 && st.narakuHoles.length === 0 &&
      !redBall.dead && st.narakuPending.green === null);
  }
  // 遅れ生成: 奈落の球自身が落ちていたら穴は出来ない
  {
    const { st, ball } = narakuSetup({ turn: 2, side: 'red' });
    st.narakuPending.green = { ball, origin: { x: CX + 200, y: CY }, deadlineTurn: 2, enhanced: false };
    ball.x = CX + 300; ball.y = CY; ball.dead = true;
    parkOthers(st, [ball]);
    st.launchedBall = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    E.runResolution(st, false, null);
    check('奈落・遅れ生成: 奈落の球が落ちていたら穴は出来ない',
      st.narakuStats.green.delayedCreated === 0 && st.narakuHoles.length === 0);
  }
  // 遅れ生成: 奈落の球自身が同じ停止判定で落ちる場合は穴を作らない
  {
    const { st, ball } = narakuSetup({ turn: 2, side: 'red' });
    const origin = { x: CX + 200, y: CY };
    st.narakuPending.green = { ball, origin, deadlineTurn: 2, enhanced: false };
    ball.x = CX + 30; ball.y = CY; // 完全移動したが深淵の縁に接して止まった
    const redBall = st.balls.find(b => b.color === 'red' && b.type === 'strong');
    redBall.x = origin.x; redBall.y = origin.y;
    parkOthers(st, [ball, redBall]);
    st.launchedBall = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    E.runResolution(st, false, null);
    check('奈落・遅れ生成: 自身が同じ判定で落ちる場合は穴を作らない',
      ball.dead && st.narakuStats.green.delayedCreated === 0 &&
      st.narakuHoles.length === 0 && !redBall.dead);
  }
  // 遅れ生成: 鉤爪の引き寄せで完全移動した場合も、最後の停止判定で穴が出来る
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo', narakuReplace: 'strong' });
    st.turn = 2; st.side = 'red'; st.rng = E.mulberry32(1);
    const D = Math.PI / 180;
    const ball = st.balls.find(b => b.color === 'green' && b.type === 'naraku');
    const origin = { x: CX + 200 * Math.cos(-60 * D), y: CY + 200 * Math.sin(-60 * D) };
    ball.x = origin.x; ball.y = origin.y; ball.vx = 0; ball.vy = 0; ball.stopped = true;
    st.narakuPending.green = { ball, origin: { ...origin }, deadlineTurn: 2, enhanced: false };
    const claw = st.balls.find(b => b.color === 'red' && b.type === 'claw');
    const redOther = st.balls.find(b => b.color === 'red' && b.type === 'defense');
    const greenOther = st.balls.find(b => b.color === 'green' && b.type === 'defense');
    for (const b of st.balls) {
      if (![ball, claw, redOther, greenOther].includes(b)) b.dead = true;
      b.vx = 0; b.vy = 0; b.stopped = true;
    }
    claw.x = CX + 220 * Math.cos(130 * D); claw.y = CY + 220 * Math.sin(130 * D);
    redOther.x = CX + 220 * Math.cos(170 * D); redOther.y = CY + 220 * Math.sin(170 * D);
    greenOther.x = CX; greenOther.y = CY + 300;
    st.launchedBall = claw;
    const events = [];
    const res = E.runResolution(st, false, events);
    check('奈落・遅れ生成: 鉤爪の引き寄せで完全移動しても穴が出来る',
      res.clawFired && st.narakuStats.green.delayedCreated === 1 && !ball.dead &&
      st.narakuHoles.length === 1 &&
      approx(st.narakuHoles[0].x, origin.x, 0.01) && approx(st.narakuHoles[0].y, origin.y, 0.01),
      `moved=${Math.hypot(ball.x - origin.x, ball.y - origin.y).toFixed(1)}`);
  }
  // 遅れ生成: 相手が奈落を発射した出番でも、最後の停止判定に遅れ生成の穴が含まれる
  // (追補10で発見したエンジンの欠落の回帰テスト。赤の奈落は1脚目で落ちて終わる)
  {
    const st = E.newGame(4, 'green', { swapReplace: 'combo', narakuReplace: 'swap' });
    st.turn = 2; st.side = 'red'; st.rng = E.mulberry32(11);
    const gBall = st.balls.find(b => b.color === 'green' && b.type === 'naraku');
    const origin = { x: CX + 200, y: CY };
    gBall.x = CX + 300; gBall.y = CY; gBall.vx = 0; gBall.vy = 0; gBall.stopped = true;
    st.narakuPending.green = { ball: gBall, origin, deadlineTurn: 2, enhanced: false };
    const rStrong = st.balls.find(b => b.color === 'red' && b.type === 'strong');
    rStrong.x = origin.x; rStrong.y = origin.y; rStrong.vx = 0; rStrong.vy = 0; rStrong.stopped = true;
    const rBall = st.balls.find(b => b.color === 'red' && b.type === 'naraku');
    rBall.x = CX + 20; rBall.y = CY; rBall.vx = 0; rBall.vy = 0; rBall.stopped = true;
    parkOthers(st, [gBall, rStrong, rBall]);
    st.launchedBall = rBall;
    st.narakuTurn = {
      owner: 'red', ball: rBall, enhanced: false,
      legStart: { x: CX - 200, y: CY }, legIndex: 0, holesCreated: 0, relaunches: 0,
    };
    E.runResolution(st, false, null);
    check('奈落・遅れ生成: 相手が奈落を発射した出番でも最後の判定に穴が含まれる',
      rBall.dead && st.narakuStats.green.delayedCreated === 1 &&
      st.narakuStats.green.delayedHoleFalls === 1 && rStrong.dead && !gBall.dead &&
      st.narakuHoles.length === 1 && st.narakuHoles[0].x === origin.x &&
      st.narakuHoles[0].untilTurn === 2 && st.narakuPending.green === null,
      `delayed=${st.narakuStats.green.delayedCreated} falls=${st.narakuStats.green.delayedHoleFalls}`);
  }
  // アブレーション: 効果なし側は再発射も穴も待機も無い
  {
    const { st, ball } = narakuSetup({ noNarakuFor: { green: true } });
    E.applyMove(st, { ball, dir: -1 }, E.mulberry32(3));
    ball.vx = 0; ball.vy = 0; ball.stopped = true;
    E.runResolution(st, false, null);
    check('奈落: noNarakuFor の側は再発射も穴も無い (対照用)',
      st.narakuStats.green.relaunches === 0 && st.narakuHoles.length === 0 &&
      st.narakuPending.green === null);
  }
  // clone: 穴・待機・半径・力が鏡写しされ、カウンタは実局を汚染しない
  {
    const { st, ball } = narakuSetup({ swapReplace: 'defense', narakuReplace: 'claw' });
    E.createNarakuHole(st, 'green', CX + 200, CY, { untilTurn: 2, cap: 1 });
    st.narakuPending.red = {
      ball: st.balls.find(b => b.color === 'red' && b.type === 'naraku'),
      origin: { x: CX - 200, y: CY }, deadlineTurn: 2, enhanced: false,
    };
    st.sidePower.green = { type: 'swap', enhanced: true, untilTurn: 2 };
    E.refreshRadii(st, false);
    const c = E.cloneState(st);
    const cBall = c.balls[st.balls.indexOf(ball)];
    check('clone: 穴・待機・拡大半径・力が鏡写しされる',
      c.narakuHoles.length === 1 && c.narakuHoles[0] !== st.narakuHoles[0] &&
      c.narakuPending.red.ball === c.balls[st.balls.indexOf(st.narakuPending.red.ball)] &&
      c.balls.filter(b => b.color === 'red').every(b => b.r === 34) &&
      c.sidePower.green.type === 'swap' && cBall.type === 'naraku');
    c.narakuStats.green.holesCreated++;
    c.growStats.green.activations++;
    check('clone: カウンタは実局の集計を汚染しない',
      st.narakuStats.green.holesCreated === 0 && st.growStats.green.activations === 0);
  }
}

// --- 8: 連打のアブレーションと事前強化 (追補12) ---
{
  // noComboFor: 力が登録されず、壁もブレーキ強化も消える (球と発射は残る)
  const st = E.newGame(4, 'green', { noComboFor: { green: true } });
  const cb = st.balls.find(b => b.color === 'green' && b.type === 'combo');
  const rb = st.balls.find(b => b.color === 'red' && b.type === 'strong');
  E.applyMove(st, { ball: cb, dir: -1 }, E.mulberry32(7));
  check('連打: noComboFor の側は力が登録されない',
    E.activePower(st, 'green') === null && cb.stopped === false);
  check('連打: noComboFor では相手球の深淵ブレーキが通常の ×0.4',
    E.abyssFactorFor(st, rb) === 0.4, `factor=${E.abyssFactorFor(st, rb)}`);
  check('連打: noComboFor では内円の壁も立たない',
    E.comboWallColorFor(st, rb) === null);
  // 対照: 効果ありなら力が登録され、ブレーキは ×0.25、壁が立つ
  const st2 = E.newGame(4, 'green');
  const cb2 = st2.balls.find(b => b.color === 'green' && b.type === 'combo');
  const rb2 = st2.balls.find(b => b.color === 'red' && b.type === 'strong');
  E.applyMove(st2, { ball: cb2, dir: -1 }, E.mulberry32(7));
  const p2 = E.activePower(st2, 'green');
  check('連打: 効果ありでは力が登録されブレーキ ×0.25・壁が立つ (対照)',
    !!p2 && p2.type === 'combo' && p2.enhanced === false &&
    E.abyssFactorFor(st2, rb2) === 0.25 && E.comboWallColorFor(st2, rb2) === 'green');
  // preEnhanceComboFor: 連打の球が最初から強化済みで、その色の強化は使い切り
  const st3 = E.newGame(4, 'green', { preEnhanceComboFor: { green: true } });
  const cb3 = st3.balls.find(b => b.color === 'green' && b.type === 'combo');
  const cr3 = st3.balls.find(b => b.color === 'red' && b.type === 'combo');
  const rb3 = st3.balls.find(b => b.color === 'red' && b.type === 'strong');
  check('連打: preEnhanceComboFor で連打の球が強化済み・強化は使い切り',
    cb3.enhanced === true && cb3.enhanceLevel === 1 && st3.sideClaimed.green === true &&
    cr3.enhanced === false && st3.sideClaimed.red === false);
  E.applyMove(st3, { ball: cb3, dir: -1 }, E.mulberry32(7));
  const p3 = E.activePower(st3, 'green');
  check('連打: 事前強化の力は強化扱いでブレーキ ×0.1',
    !!p3 && p3.type === 'combo' && p3.enhanced === true && E.abyssFactorFor(st3, rb3) === 0.1,
    `factor=${E.abyssFactorFor(st3, rb3)}`);
  // clone: 新オプションが鏡写しされる
  const c3 = E.cloneState(st3);
  check('clone: noComboFor / preEnhanceComboFor が鏡写しされる',
    c3.noComboFor.green === false && c3.preEnhanceComboFor.green === true &&
    c3.balls.find(b => b.color === 'green' && b.type === 'combo').enhanced === true);
}

console.log(fails === 0 ? '\nALL PASS' : `\n${fails} FAILURES`);
process.exit(fails ? 1 : 0);

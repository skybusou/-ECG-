// 『球響盤』現行実装 (ver.3.1系, 能力作り替え後のスペース現行版) の物理・ルールを再現した計測エンジン。
// ソース: ~/workspace/ts-spaces/ba-jiao-borushi-zuo/index.html の該当関数を忠実に移植。
// 追補3 (2026-12-12) で能力まわりを現行仕様に更新: 強打=向きは穴へまっ直ぐ+
// 速さ減 (強化前 ×0.5 / 強化後 ×0.2)、連打=内円の壁 (一斉発射と外向き補正は廃止)、
// 防御の強化=自軍の穴ブレーキ無し、強化連打=相手の穴ブレーキ 0.1 倍。
// 追補6 (2026-12-12夜): 連打の壁を一方通行の罠 (外→内は通過、内→外だけ反射) に更新し、
// 同時決着を「出番側の負け」に修正。壁は色ごとに trap/both/none を切り替え可能 (既定 trap)。
// 仕様変更 (2026-12-13): 未強化の連打を選んだ出番の間だけ、相手の球への穴ブレーキが
// 75%減速 (×0.25) になる。強化連打は 90%減速 (×0.1) のまま。壁の仕様は変更なし。
// 追補7・8 (2026-12-13): 旧《転重》(名前と色の交換) の移植と閾値計測。
// 旧転重は本人キャンセル済みで、計測記録は results-cpu.md 追補7・8 に残る。
// 追補9 (2026-12-13): 現行正本 txt ver.3.11 の15・16・19節に追随し、
// 新《転重》(第3章: 発射前に相手全球が半径17→34、未強化1ターン/強化2ターン、
// 成長直後に2px以上の隙間の分離、質量不変、重ね掛けなし) と
// 《奈落》(第4章: 発射した出番だけ全球停止→落下判定→再発射
// (未強化1回/強化2回、壁・バンパーなし)、完全移動 (中心間34px以上) の
// 停止位置に相手専用穴 (半径17、相手球だけにブレーキ×0.4、陣営ごと未強化1/強化2、
// 同箇所重複可、作成出番+次の相手出番)、遅れ生成 (発射出番に穴0個の時だけ、
// 次の相手出番に完全移動したら元の位置にその出番限りの穴)) を実装した。
// 旧交換コードは削除した。箱は第1章の初期配置の6地点に固定され、
// 色×種 (green/red × defense/strong/claw) の6キーで管理する (全章共通)。
// txt に明記が無い順序の仮定: 転重の成長+分離は壁設置より先に行い、
// 壁・バンパーは分離後の発射球位置に付く。縮小と穴の失効は出番開始時
// (growthCheck の冒頭) に行い、その出番の深淵成長判定より先に効く。
// 簡略化した点 (手の良し悪しに影響しない範囲):
//   - 描画・音・ヒットストップ/スローモーション等の演出は省略 (物理の軌跡は変わらない)
//   - フレーム dt は 1/60 固定 (実機は rAF の実経過時間, 上限 0.033)
//   - 落下・押し出しアニメーションは即時適用 (アニメ中は他球が全て停止しているため相互作用なし)
//   - バンパーのクールタイムは「その発射の再生経過秒」で計算 (実機は performance.now 基準)
// 追補13 (2026-12-14): 本人裁定で奈落の穴のブレーキを ×0.4 (-60%) から
// ×0.2 (-80%) へ変更 (txt ver.3.13)。仕組みは変更なし。
// 仕様変更 (2026-12-14): 発射タイマーを 180秒 → 80秒 に変更し、バンパーの
// クールタイムを 80秒タイマーの残りに対する階段 (77以上=なし、74以上=0.6、
// 70以上=1.0、それ未満は 1.4 + 0.4 * ceil((60 - remain) / 10)、20未満=停止)
// に変更。奈落の再発射はタイマーを 80 に戻さず、残り60秒 (経過20秒) から
// 数え直す (txt ver.3.14)。
// 盤サイズ: 本人の実プレイ画面に合わせ innerR ≒ 309px になる W=H=1014 を既定とする。
'use strict';

// ---------- RNG (seeded, mulberry32) ----------
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------- constants (現行 index.html と同じ値) ----------
const BOARD = 1014;                 // min(W,H)
const CX = BOARD / 2, CY = BOARD / 2;
const R = BOARD * 0.44 * 1.2;
const BALL_R = 17;
const FRICTION = 0.55, RESTITUTION = 0.86, STOP_SPEED = 175;
const LAUNCH_SPEED = 3000;
const DEFENSE_REBOUND = 0.1;
const CLAW_SPEED = 250;
const CLAW_ANGLE = 110, CLAW_ANGLE_ENHANCED = 150;
const ABYSS_SLOW_OWN = 0.8, ABYSS_SLOW_FOE = 0.4, ABYSS_SLOW_FOE_DEEP = 0.1, ABYSS_SLOW_FOE_COMBO = 0.25;
const STRONG_REBOUND = 0.5, STRONG_REBOUND_ENHANCED = 0.2;
const BUMPER_R = BALL_R, BUMPER_BOOST = 1750;
// 新《転重》(txt 15節): 相手球の半径 17 → 34。質量は変えない。
const GROWN_R = 34;
// 《奈落》(txt 16節): 穴の半径は球と同じ17。完全移動は中心間34px以上。
const NARAKU_HOLE_R = 17, COMPLETE_MOVE_DIST = 34;
const WALL_R = 30, ARENA_CLEAR = 14, BUMPER_CLEAR = 7, WALL_CLEAR = 10;
const ABYSS_BASE = 17, ABYSS_GAP = 8;
const STOP_GAP = 2, OUTLINE = 1, WALL_OUT = 3.5, ARENA_OUT = 1.5;
const DT = 1 / 60;
const MAX_TURNS = 400;

const VERTS = [];
for (let i = 0; i < 8; i++) {
  const a = Math.PI / 8 + i * Math.PI / 4;
  VERTS.push({ x: CX + R * Math.cos(a), y: CY + R * Math.sin(a) });
}
function innerR() { return (R + R * Math.cos(Math.PI / 8)) / 4 * 1.2; }

// ---------- geometry helpers (index.html と同一) ----------
function pointSegDist(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1;
  const l2 = dx * dx + dy * dy;
  let t = l2 > 0 ? ((px - x1) * dx + (py - y1) * dy) / l2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + dx * t), py - (y1 + dy * t));
}
function segsCross(ax, ay, bx, by, cx, cy, dx, dy) {
  function s(px, py, qx, qy, rx, ry) { return (qx - px) * (ry - py) - (qy - py) * (rx - px); }
  const d1 = s(cx, cy, dx, dy, ax, ay), d2 = s(cx, cy, dx, dy, bx, by);
  const d3 = s(ax, ay, bx, by, cx, cy), d4 = s(ax, ay, bx, by, dx, dy);
  return ((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) &&
         ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0));
}
function segSegDist(x1, y1, x2, y2, x3, y3, x4, y4) {
  if (segsCross(x1, y1, x2, y2, x3, y3, x4, y4)) return 0;
  return Math.min(
    pointSegDist(x1, y1, x3, y3, x4, y4),
    pointSegDist(x2, y2, x3, y3, x4, y4),
    pointSegDist(x3, y3, x1, y1, x2, y2),
    pointSegDist(x4, y4, x1, y1, x2, y2)
  );
}
function angDiff(a, b) {
  let d = a - b;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  return d;
}
function rayBoundaryDist(ang) {
  const ux = Math.cos(ang), uy = Math.sin(ang);
  let best = Infinity;
  for (let i = 0; i < 8; i++) {
    const a = VERTS[i], c = VERTS[(i + 1) % 8];
    const ex = c.x - a.x, ey = c.y - a.y;
    const len = Math.hypot(ex, ey);
    let nx = -ey / len, ny = ex / len;
    const mx = (a.x + c.x) / 2, my = (a.y + c.y) / 2;
    if ((CX - mx) * nx + (CY - my) * ny < 0) { nx = -nx; ny = -ny; }
    const denom = ux * nx + uy * ny;
    if (denom > -0.0001) continue;
    const t = ((a.x - CX) * nx + (a.y - CY) * ny) / denom;
    if (t > 0 && t < best) best = t;
  }
  return best === Infinity ? R * Math.cos(Math.PI / 8) : best;
}

// ---------- state ----------
function squareKey(color, type) { return color + '-' + type; }
function otherColor(c) { return c === 'green' ? 'red' : 'green'; }
function emptyGrowStats() {
  return { activations: 0, enhancedActivations: 0, enlargedFalls: 0, enlargedAbyssFalls: 0, enlargedHoleFalls: 0 };
}
function emptyNarakuStats() {
  return {
    plays: 0, enhancedPlays: 0, relaunches: 0, holesCreated: 0,
    delayedCreated: 0, pendingSet: 0, holeFalls: 0, delayedHoleFalls: 0,
    relaunchLegOwnFalls: 0, relaunchLegFoeFalls: 0,
    narakuFellFirstLeg: 0, narakuFellRelaunchLeg: 0,
    completeLegs: 0, incompleteLegs: 0,
  };
}

function makeBall(x, y, color, type, homeAng, homeColor, homeType) {
  return {
    x, y, vx: 0, vy: 0, r: BALL_R,
    color, type, homeAng,
    // 初期位置の色/球種 (その球の故郷)。箱は第1章の6地点に固定され、
    // この色/球種とは独立に、地点の色×種のキーで管理する。
    homeColor: homeColor || color, homeType: homeType || type,
    builds: 0, enhanced: false, enhanceLevel: 0,
    abyssSlowIn: false,
    holeSlowIn: {}, // 奈落の穴ごとのブレーキ発動状態 (穴id -> true)。入った瞬間に1回だけ効く
    wallHit: false, // この手番の play 中に連打の壁で反射したか (壁帰属の集計用)
    innerSide: 0,   // 内円のどちら側にいるか (連打の壁の判定用): 1=外, -1=内, 0=円周上/未確定
    stopped: true, dead: false,
  };
}

function newGame(ballTypes, firstSide, opts) {
  const st = {
    balls: [], walls: [], bumpers: [], pendingBumpers: [],
    wallLeft: { green: 3, red: 3 },
    fallen: { green: 0, red: 0 },
    turn: 1, side: firstSide, firstSide,
    sidePower: { green: null, red: null },
    launchedBall: null, clawFired: false,
    squareGoneBySide: { green: {}, red: {} },
    sideClaimed: { green: false, red: false },
    sideClaimCount: { green: 0, red: 0 },
    ballTypes, winner: null, playElapsed: 0,
    wallSeq: 0, rng: null,
    // 連打の壁の計測用カウンタ (追補5)。ロールアウト用の clone では 0 に初期化し直す。
    wallStats: { reflGreen: 0, reflRed: 0, fallsStrictGreen: 0, fallsStrictRed: 0, fallsActiveGreen: 0, fallsActiveRed: 0 },
    // 壁だけを無効化するアブレーション用 (追補5)。色ごとに連打の壁を立てない。
    noComboWallFor: { green: false, red: false },
    // 連打の壁の形 (追補6)。既定は現行仕様の一方通行の罠。
    // 'trap'=外→内は通過・内→外だけ反射 / 'both'=両方向の壁 (旧形) / 'none'=壁なし。
    comboWallModeFor: { green: 'trap', red: 'trap' },
    // 第3章: 第2章の4種のうち転重に置き換わる種 (null なら転重なし。第1・2章は null)
    swapReplace: null,
    // 第4章: 第3章構成の4種 (転重を含む) のうち奈落に置き換わる種。
    // 'swap' なら転重そのものが奈落に置き換わり、転重の球は無くなる。
    narakuReplace: null,
    // 転重/奈落の効果だけを色ごとに無効化するアブレーション用 (追補9)。
    // 球・発射・強化は残り、効果だけが起きない (追補5 nowall と同型)。
    noSwapFor: { green: false, red: false },
    noNarakuFor: { green: false, red: false },
    // 連打の効果全体 (内円の壁 + 深淵ブレーキ強化) を色ごとに無効化する
    // アブレーション用 (追補12)。noComboWallFor は壁だけを消すが、
    // こちらは力そのものを登録しないため両方の効果が消える。
    // 球・発射・強化は残る。
    noComboFor: { green: false, red: false },
    // 連打の球が最初から強化済みの設定 (追補12)。その色の強化は
    // 使い切り扱いになり (sideClaimed・箱は claimBox の完了時と同じ状態)、
    // 他の球はその対局では強化を得ない。
    preEnhanceComboFor: { green: false, red: false },
    // 奈落の穴: { id, x, y, r, owner, createdTurn, untilTurn, delayed }
    // 落ちるのは owner の相手だけ。untilTurn の出番まで有効。
    // ブレーキも owner の相手だけに掛かる (入った瞬間に1回 ×0.2)。
    narakuHoles: [],
    narakuHoleSeq: 0,
    // 遅れ生成の待機: 色ごとに null か { ball, origin, deadlineTurn, enhanced }。
    // origin は次の相手の出番の開始位置 (growthCheck/applyMove で捕捉)。
    narakuPending: { green: null, red: null },
    // 奈落を発射した出番の進行状態 (再発射の残り・穴の生成数・脚の開始位置)
    narakuTurn: null,
    collideTick: 0,
    // 計測用カウンタ (色ごと)。clone では 0 に初期化し直す
    // (ロールアウトの発動が実局の集計を汚染しないため)。
    growStats: { green: emptyGrowStats(), red: emptyGrowStats() },
    narakuStats: { green: emptyNarakuStats(), red: emptyNarakuStats() },
  };
  if (opts && opts.noComboWallFor) st.noComboWallFor = { ...st.noComboWallFor, ...opts.noComboWallFor };
  if (opts && opts.comboWallModeFor) st.comboWallModeFor = { ...st.comboWallModeFor, ...opts.comboWallModeFor };
  if (opts && opts.swapReplace) st.swapReplace = opts.swapReplace;
  if (opts && opts.narakuReplace) st.narakuReplace = opts.narakuReplace;
  if (opts && opts.noSwapFor) st.noSwapFor = { ...st.noSwapFor, ...opts.noSwapFor };
  if (opts && opts.noNarakuFor) st.noNarakuFor = { ...st.noNarakuFor, ...opts.noNarakuFor };
  if (opts && opts.noComboFor) st.noComboFor = { ...st.noComboFor, ...opts.noComboFor };
  if (opts && opts.preEnhanceComboFor) st.preEnhanceComboFor = { ...st.preEnhanceComboFor, ...opts.preEnhanceComboFor };
  for (const c of ['green', 'red']) if (st.noComboWallFor[c]) st.comboWallModeFor[c] = 'none';
  for (const s of ['green', 'red']) for (const c of ['green', 'red']) for (const t of ['defense', 'strong', 'claw']) {
    st.squareGoneBySide[s][squareKey(c, t)] = false;
  }
  const ir = innerR();
  let positions;
  if (ballTypes >= 4) {
    const D = Math.PI / 180;
    positions = [
      { ang: -112.5 * D, color: 'green', type: 'defense' },
      { ang: -67.5 * D,  color: 'red',   type: 'defense' },
      { ang: -157.5 * D, color: 'green', type: 'strong' },
      { ang: -22.5 * D,  color: 'red',   type: 'strong' },
      { ang: 157.5 * D,  color: 'green', type: 'combo' },
      { ang: 22.5 * D,   color: 'red',   type: 'combo' },
      { ang: 112.5 * D,  color: 'green', type: 'claw' },
      { ang: 67.5 * D,   color: 'red',   type: 'claw' },
    ];
  } else {
    positions = [
      { ang: -2 * Math.PI / 3, color: 'green', type: 'defense' },
      { ang: -Math.PI / 3,     color: 'red',   type: 'defense' },
      { ang: Math.PI,          color: 'green', type: 'strong' },
      { ang: 0,                color: 'red',   type: 'strong' },
      { ang: 2 * Math.PI / 3,  color: 'green', type: 'claw' },
      { ang: Math.PI / 3,      color: 'red',   type: 'claw' },
    ];
  }
  // 第3章: 選んだ1種の初期位置 (両陣営) に転重が入る。位置は置き換えた
  // 種のものを継ぎ、箱の紐づけ (homeColor/homeType) もその位置のまま。
  // 第4章: 第3章構成の4種のうち選んだ1種の位置に奈落が入る。
  // narakuReplace='swap' なら転重の位置 (homeType は第3章で置き換えた種)。
  const swapType = ballTypes >= 4 ? st.swapReplace : null;
  const narakuType = ballTypes >= 4 ? st.narakuReplace : null;
  for (const p of positions) {
    let type = p.type;
    if (swapType && p.type === swapType) type = 'swap';
    if (narakuType && type === narakuType) type = 'naraku';
    st.balls.push(makeBall(CX + ir * Math.cos(p.ang), CY + ir * Math.sin(p.ang), p.color, type, p.ang, p.color, p.type));
  }
  // 追補12: 連打の球を最初から強化済みにする設定。その色の強化は
  // 使い切り扱い (claimBox が完了時に作る状態と同じ)。
  for (const c of ['green', 'red']) {
    if (!st.preEnhanceComboFor[c]) continue;
    const cb = st.balls.find(b => b.type === 'combo' && b.color === c);
    if (!cb) continue;
    cb.enhanced = true;
    cb.enhanceLevel = 1;
    st.sideClaimCount[c] = 1;
    st.sideClaimed[c] = true;
    for (const k in st.squareGoneBySide[c]) st.squareGoneBySide[c][k] = true;
  }
  return st;
}

function cloneState(st) {
  const c = {
    balls: st.balls.map(b => ({ ...b })),
    walls: st.walls.map(w => ({ ...w })),
    bumpers: st.bumpers.map(b => ({ ...b })),
    pendingBumpers: st.pendingBumpers.map(p => ({ ...p })),
    wallLeft: { ...st.wallLeft },
    fallen: { ...st.fallen },
    turn: st.turn, side: st.side, firstSide: st.firstSide,
    sidePower: { green: st.sidePower.green ? { ...st.sidePower.green } : null, red: st.sidePower.red ? { ...st.sidePower.red } : null },
    launchedBall: null, clawFired: st.clawFired,
    squareGoneBySide: { green: { ...st.squareGoneBySide.green }, red: { ...st.squareGoneBySide.red } },
    sideClaimed: { ...st.sideClaimed },
    sideClaimCount: { ...st.sideClaimCount },
    ballTypes: st.ballTypes, winner: st.winner, playElapsed: st.playElapsed,
    wallSeq: st.wallSeq, rng: st.rng,
    // 壁カウンタは clone ごとに 0 から (ロールアウトの反射が実局の集計を汚染しないため)
    wallStats: { reflGreen: 0, reflRed: 0, fallsStrictGreen: 0, fallsStrictRed: 0, fallsActiveGreen: 0, fallsActiveRed: 0 },
    noComboWallFor: { ...st.noComboWallFor },
    comboWallModeFor: { ...st.comboWallModeFor },
    swapReplace: st.swapReplace,
    narakuReplace: st.narakuReplace,
    noSwapFor: { ...st.noSwapFor },
    noNarakuFor: { ...st.noNarakuFor },
    noComboFor: { ...st.noComboFor },
    preEnhanceComboFor: { ...st.preEnhanceComboFor },
    // 奈落の穴・遅れ生成の待機・進行状態はロールアウトにも鏡写しする
    // (穴による落下、再発射、遅れ生成、拡大した半径は clone でも再現される)。
    narakuHoles: st.narakuHoles.map(h => ({ ...h })),
    narakuHoleSeq: st.narakuHoleSeq || 0,
    narakuPending: { green: null, red: null },
    narakuTurn: null,
    collideTick: st.collideTick,
    growStats: { green: emptyGrowStats(), red: emptyGrowStats() },
    narakuStats: { green: emptyNarakuStats(), red: emptyNarakuStats() },
  };
  // relink object references: launchedBall, pendingBumpers.src, walls.by,
  // narakuPending.ball, narakuTurn.ball
  if (st.launchedBall) c.launchedBall = c.balls[st.balls.indexOf(st.launchedBall)];
  c.balls.forEach((b, i) => { b.holeSlowIn = { ...(st.balls[i].holeSlowIn || {}) }; });
  c.pendingBumpers.forEach((p, i) => { p.src = c.balls[st.balls.indexOf(st.pendingBumpers[i].src)]; });
  c.walls.forEach((w, i) => { if (st.walls[i].by) w.by = c.balls[st.balls.indexOf(st.walls[i].by)]; });
  for (const col of ['green', 'red']) {
    const p = st.narakuPending[col];
    if (p) {
      c.narakuPending[col] = {
        ball: c.balls[st.balls.indexOf(p.ball)],
        origin: p.origin ? { ...p.origin } : null,
        deadlineTurn: p.deadlineTurn, enhanced: p.enhanced,
      };
    }
  }
  if (st.narakuTurn) {
    c.narakuTurn = {
      ...st.narakuTurn,
      ball: c.balls[st.balls.indexOf(st.narakuTurn.ball)],
      legStart: { ...st.narakuTurn.legStart },
    };
  }
  return c;
}

function ballSpeed(b) { return Math.hypot(b.vx, b.vy); }
function aliveBalls(st, color) { return st.balls.filter(b => !b.dead && b.color === color); }
function activePower(st, color) {
  const p = st.sidePower[color];
  return (p && st.turn <= p.untilTurn) ? p : null;
}
function squarePosFor(b) {
  const dist = (innerR() + BALL_R + rayBoundaryDist(b.homeAng)) / 2;
  return { x: CX + dist * Math.cos(b.homeAng), y: CY + dist * Math.sin(b.homeAng) };
}
// 箱の6地点は第1章の初期配置で固定され、章や種数が変わっても動かない。
// 位置は第1章の各球と同じ角度・同じ放射方向オフセットで決まる。
const SQUARE_SPOTS = [
  { color: 'green', type: 'defense', ang: -2 * Math.PI / 3 },
  { color: 'red',   type: 'defense', ang: -Math.PI / 3 },
  { color: 'green', type: 'strong',  ang: Math.PI },
  { color: 'red',   type: 'strong',  ang: 0 },
  { color: 'green', type: 'claw',    ang: 2 * Math.PI / 3 },
  { color: 'red',   type: 'claw',    ang: Math.PI / 3 },
];
function squarePosAt(ang) {
  const dist = (innerR() + BALL_R + rayBoundaryDist(ang)) / 2;
  return { x: CX + dist * Math.cos(ang), y: CY + dist * Math.sin(ang) };
}
function squareSpotPos(color, type) {
  const spot = SQUARE_SPOTS.find(s => s.color === color && s.type === type);
  return spot ? squarePosAt(spot.ang) : null;
}
function isSquareGoneFor(st, sideColor, key) { return !!st.squareGoneBySide[sideColor][key]; }
function claimBox(st, b, key) {
  b.enhanced = true;
  st.sideClaimCount[b.color]++;
  b.enhanceLevel = st.sideClaimCount[b.color];
  st.squareGoneBySide[b.color][key] = true;
  if (st.sideClaimCount[b.color] >= 1) {   // enhanceKindCount() = 1 in both chapters
    st.sideClaimed[b.color] = true;
    for (const k in st.squareGoneBySide[b.color]) st.squareGoneBySide[b.color][k] = true;
  }
}

// ---------- arena ----------
function clampInside(b) {
  for (let i = 0; i < 8; i++) {
    const a = VERTS[i], c = VERTS[(i + 1) % 8];
    const ex = c.x - a.x, ey = c.y - a.y;
    const len = Math.hypot(ex, ey);
    let nx = -ey / len, ny = ex / len;
    const mx = (a.x + c.x) / 2, my = (a.y + c.y) / 2;
    if ((CX - mx) * nx + (CY - my) * ny < 0) { nx = -nx; ny = -ny; }
    const d = (b.x - a.x) * nx + (b.y - a.y) * ny;
    if (d < b.r) { b.x += nx * (b.r - d); b.y += ny * (b.r - d); }
  }
}

// ---------- abyss ----------
function abyssR(st) { return ABYSS_BASE * Math.pow(1.2, Math.max(0, st.turn - 7)); }
function abyssOnStop(st, b) {
  const dist = Math.hypot(b.x - CX, b.y - CY);
  const gap = dist - b.r - abyssR(st);
  if (gap <= 0) return 'fall';
  if (gap < ABYSS_GAP) return 'push';
  return null;
}
function pushTarget(st, b) {
  const dx = b.x - CX, dy = b.y - CY;
  const dist = Math.hypot(dx, dy) || 1;
  const target = abyssR(st) + b.r + ABYSS_GAP;
  const tgt = { x: CX + dx / dist * target, y: CY + dy / dist * target, r: b.r };
  clampInside(tgt);
  return tgt;
}
// 現行仕様: 自軍が強化防御の力を持つ間は自軍の球にブレーキが掛からない (×1)。
// 手番側が連打の力を持つ間、その相手の球は未強化 ×0.25 / 強化 ×0.1 (2026-12-13 変更)。
// それ以外は自軍 ×0.8 / 相手 ×0.4。
function abyssFactorFor(st, b) {
  const ownPower = activePower(st, b.color);
  if (ownPower && ownPower.type === 'defense' && ownPower.enhanced) return 1;
  if (b.color !== st.side) {
    const turnPower = activePower(st, st.side);
    if (turnPower && turnPower.type === 'combo') return turnPower.enhanced ? ABYSS_SLOW_FOE_DEEP : ABYSS_SLOW_FOE_COMBO;
  }
  return b.color === st.side ? ABYSS_SLOW_OWN : ABYSS_SLOW_FOE;
}
// 連打の内円の壁: 相手側が連打の力を持つ間だけ、その球にとって内円が壁になる。
// 壁を立てる側自身の球は無干渉。戻り値は壁を立てる側の色、なければ null。
// 壁の形は comboWallModeFor[壁を立てる側の色] で決まる (追補6):
// 'trap' (現行仕様) は内→外だけ反射、'both' (旧形) は両方向、'none' は壁なし。
function comboWallColorFor(st, b) {
  const foe = b.color === 'green' ? 'red' : 'green';
  if (st.comboWallModeFor && st.comboWallModeFor[foe] === 'none') return null;
  if (st.noComboWallFor && st.noComboWallFor[foe]) return null;
  const p = activePower(st, foe);
  return (p && p.type === 'combo') ? foe : null;
}
// 球の現在位置から内円の内外を再判定する (発射のたびに全球へ呼ぶ)
function refreshInnerSide(st, b) {
  const d = Math.hypot(b.x - CX, b.y - CY);
  const ir = innerR();
  b.innerSide = d > ir ? 1 : d < ir ? -1 : 0;
}
function updateAbyssSlow(st, b) {
  if (b.dead) { b.abyssSlowIn = false; return; }
  const dist = Math.hypot(b.x - CX, b.y - CY);
  const inside = dist - b.r - abyssR(st) <= 0;
  if (inside && !b.abyssSlowIn) {
    b.abyssSlowIn = true;
    if (ballSpeed(b) > 0) {
      const f = abyssFactorFor(st, b);
      b.vx *= f; b.vy *= f;
    }
  } else if (!inside) b.abyssSlowIn = false;
}
// 奈落の穴のブレーキ: 穴自身の性質として独立に定義される。
// 穴を作った陣営から見た相手の球だけが対象で、穴の円に入った
// 瞬間に1回だけ ×0.2、外に出ると再び有効になる。
const NARAKU_SLOW = 0.2;
function updateNarakuSlow(st, b) {
  if (b.dead) { b.holeSlowIn = {}; return; }
  if (!b.holeSlowIn) b.holeSlowIn = {};
  for (const h of st.narakuHoles) {
    if (h.owner === b.color) continue;
    if (h.untilTurn < st.turn) continue;
    const inside = Math.hypot(b.x - h.x, b.y - h.y) - b.r - h.r <= 0;
    if (inside && !b.holeSlowIn[h.id]) {
      b.holeSlowIn[h.id] = true;
      if (ballSpeed(b) > 0) { b.vx *= NARAKU_SLOW; b.vy *= NARAKU_SLOW; }
    } else if (!inside && b.holeSlowIn[h.id]) {
      delete b.holeSlowIn[h.id];
    }
  }
}

// ---------- separation (beginResolution / finishResolution の分離パス) ----------
function separateTouchingBalls(st) {
  const ordered = st.balls.filter(b => !b.dead)
    .sort((p, q) => (p.y !== q.y ? p.y - q.y : p.x - q.x));
  for (let pass = 0; pass < 24; pass++) {
    let moved = false;
    for (let i2 = 0; i2 < ordered.length; i2++) {
      for (let j2 = i2 + 1; j2 < ordered.length; j2++) {
        const A = ordered[i2], B = ordered[j2];
        const dx = B.x - A.x, dy = B.y - A.y;
        const dist = Math.hypot(dx, dy);
        const target = A.r + B.r + OUTLINE * 2 + STOP_GAP;
        if (dist >= target) continue;
        let nx, ny;
        if (dist > 0.001) { nx = dx / dist; ny = dy / dist; } else { nx = 1; ny = 0; }
        const half = (target - dist) / 2;
        A.x -= nx * half; A.y -= ny * half;
        B.x += nx * half; B.y += ny * half;
        clampInside(A); clampInside(B);
        moved = true;
      }
    }
    for (const wb of ordered) {
      for (const wl2 of st.walls) {
        const ex2 = wl2.x2 - wl2.x1, ey2 = wl2.y2 - wl2.y1;
        const el2 = ex2 * ex2 + ey2 * ey2;
        let et = el2 > 0 ? ((wb.x - wl2.x1) * ex2 + (wb.y - wl2.y1) * ey2) / el2 : 0;
        et = Math.max(0, Math.min(1, et));
        const ecx = wl2.x1 + ex2 * et, ecy = wl2.y1 + ey2 * et;
        const eox = wb.x - ecx, eoy = wb.y - ecy;
        const eod = Math.hypot(eox, eoy);
        const wTarget = wb.r + OUTLINE + WALL_OUT + STOP_GAP;
        if (eod >= wTarget) continue;
        let enx, eny;
        if (eod > 0.001) { enx = eox / eod; eny = eoy / eod; }
        else {
          const elen = Math.sqrt(el2) || 1;
          enx = -ey2 / elen; eny = ex2 / elen;
          if ((CX - wb.x) * enx + (CY - wb.y) * eny < 0) { enx = -enx; eny = -eny; }
        }
        wb.x += enx * (wTarget - eod);
        wb.y += eny * (wTarget - eod);
        clampInside(wb);
        moved = true;
      }
    }
    for (const bb of ordered) {
      for (const bp2 of st.bumpers) {
        const box = bb.x - bp2.x, boy = bb.y - bp2.y;
        const bod = Math.hypot(box, boy);
        const bTarget = bb.r + bp2.r + OUTLINE * 2 + STOP_GAP;
        if (bod >= bTarget) continue;
        let bnx2, bny2;
        if (bod > 0.001) { bnx2 = box / bod; bny2 = boy / bod; }
        else {
          const tox = CX - bb.x, toy = CY - bb.y;
          const tod = Math.hypot(tox, toy);
          if (tod > 0.001) { bnx2 = tox / tod; bny2 = toy / tod; } else { bnx2 = 1; bny2 = 0; }
        }
        bb.x += bnx2 * (bTarget - bod);
        bb.y += bny2 * (bTarget - bod);
        clampInside(bb);
        moved = true;
      }
    }
    for (const ab2 of ordered) {
      for (let ei3 = 0; ei3 < 8; ei3++) {
        const va = VERTS[ei3], vc = VERTS[(ei3 + 1) % 8];
        const vex = vc.x - va.x, vey = vc.y - va.y;
        const vlen = Math.hypot(vex, vey);
        let vnx = -vey / vlen, vny = vex / vlen;
        const vmx = (va.x + vc.x) / 2, vmy = (va.y + vc.y) / 2;
        if ((CX - vmx) * vnx + (CY - vmy) * vny < 0) { vnx = -vnx; vny = -vny; }
        const vd = (ab2.x - va.x) * vnx + (ab2.y - va.y) * vny;
        const aTarget = ab2.r + OUTLINE + ARENA_OUT + STOP_GAP;
        if (vd >= aTarget) continue;
        ab2.x += vnx * (aTarget - vd);
        ab2.y += vny * (aTarget - vd);
        moved = true;
      }
    }
    if (!moved) break;
  }
}

// ---------- 新《転重》の拡大と《奈落》の穴 (txt 15・16節) ----------
// 球の半径は「相手側に転重の力が効いている間だけ34、それ以外は17」。
// 両陣営の力が重なれば両陣営とも34になり得る。既に34の球はそれ以上大きくならない。
function desiredRadius(st, b) {
  const foe = otherColor(b.color);
  if (st.noSwapFor && st.noSwapFor[foe]) return BALL_R;
  const p = activePower(st, foe);
  return (p && p.type === 'swap') ? GROWN_R : BALL_R;
}
// 半径を現在の力に合わせる。separate=true で、変わった場合に分離パスを走らせ、
// 球同士・壁・バンパー・盤の淵から2px以上の隙間を確保する (txt 15節)。
// 既存の分離パスの目標隙間はそれより大きい (球同士4px、壁3px、淵約3.5px)。
function refreshRadii(st, separate) {
  let changed = false;
  for (const b of st.balls) {
    const r = desiredRadius(st, b);
    if (b.r !== r) { b.r = r; changed = true; }
  }
  if (changed && separate) separateTouchingBalls(st);
  return changed;
}
// 奈落の穴を作る。陣営ごとの上限 (未強化1/強化2) を超えたら古い穴が消える。
// 同じ箇所の重複はそのまま重なって存在する (まとめない)。
function createNarakuHole(st, owner, x, y, opts) {
  const o = opts || {};
  const cap = o.cap || 1;
  let mine = st.narakuHoles.filter(h => h.owner === owner);
  while (mine.length >= cap) {
    const oldest = mine[0];
    st.narakuHoles.splice(st.narakuHoles.indexOf(oldest), 1);
    mine = st.narakuHoles.filter(h => h.owner === owner);
  }
  const hole = {
    id: (st.narakuHoleSeq = (st.narakuHoleSeq || 0) + 1),
    x, y, r: NARAKU_HOLE_R, owner,
    createdTurn: st.turn,
    untilTurn: o.untilTurn != null ? o.untilTurn : st.turn + 1,
    delayed: !!o.delayed,
  };
  st.narakuHoles.push(hole);
  return hole;
}
// この球が落ちる奈落の穴 (相手の穴に縁が接している) があれば返す。
// ブレーキは updateNarakuSlow が別に担う。
function narakuHoleFor(st, b) {
  for (const h of st.narakuHoles) {
    if (h.owner === b.color) continue;
    if (h.untilTurn < st.turn) continue;
    if (Math.hypot(b.x - h.x, b.y - h.y) - b.r - h.r <= 0) return h;
  }
  return null;
}
// 出番開始時の失効処理: 期限切れの穴と遅れ生成の待機を消し、
// 転重の拡大が終わった球を17へ戻す (縮小に分離は要らない)。
function syncTurnStart(st) {
  st.narakuHoles = st.narakuHoles.filter(h => h.untilTurn >= st.turn);
  for (const col of ['green', 'red']) {
    const p = st.narakuPending[col];
    if (p && p.deadlineTurn < st.turn) st.narakuPending[col] = null;
  }
  refreshRadii(st, false);
}
// 遅れ生成の元の位置 = 相手の出番の開始時点で奈落の球が静止していた位置。
function capturePendingOrigins(st) {
  for (const col of ['green', 'red']) {
    const p = st.narakuPending[col];
    if (p && p.deadlineTurn === st.turn && !p.origin && p.ball && !p.ball.dead) {
      p.origin = { x: p.ball.x, y: p.ball.y };
    }
  }
}
// 遅れ生成の判定 (txt 16節): 発射出番に穴が0個だった奈落について、
// 次の相手の出番の全球停止時に、奈落の球が元の位置から完全に移動
// (中心間34px以上) していて生きていれば、元の位置にその出番限りの穴を作る。
// 呼び出しは落下判定の直前で、この穴もその停止時の判定に含まれる。
function maybeCreateDelayedHoles(st, events) {
  for (const owner of ['green', 'red']) {
    const p = st.narakuPending[owner];
    if (!p || p.deadlineTurn !== st.turn || owner === st.side) continue;
    st.narakuPending[owner] = null; // この出番で判定は終わる (移動不足でも再判定しない)
    const ball = p.ball;
    if (!ball || ball.dead || !p.origin) continue;
    // 奈落の球自身がこの停止判定で落ちる場合は穴を作らない (txt 16節:
    // 「奈落の球自身が落ちていない場合に、その停止時の落下の判定にこの穴も含まれる」)
    if (abyssOnStop(st, ball) === 'fall' || narakuHoleFor(st, ball)) continue;
    const moved = Math.hypot(ball.x - p.origin.x, ball.y - p.origin.y);
    if (moved < COMPLETE_MOVE_DIST) continue;
    const hole = createNarakuHole(st, owner, p.origin.x, p.origin.y, {
      untilTurn: st.turn, delayed: true, cap: p.enhanced ? 2 : 1,
    });
    st.narakuStats[owner].delayedCreated++;
    if (events) events.push({ kind: 'narakuDelayedHole', owner, x: hole.x, y: hole.y, moved });
  }
}

// ---------- bumpers ----------
function bumperCooldownNow(st) {
  const remainSec = 80 - st.playElapsed;
  if (remainSec >= 77) return 0;
  if (remainSec < 20) return Infinity;
  if (remainSec >= 74) return 0.6;
  if (remainSec >= 70) return 1.0;
  const cd = 1.4 + 0.4 * Math.ceil((60 - remainSec) / 10);
  return Math.round(cd * 10) / 10;
}
function addBumper(st, x, y, src) {
  const bp = { x, y, r: BUMPER_R, cool: 0, src };
  clampInside(bp);
  st.pendingBumpers.push(bp);
}
function updatePendingBumpers(st) {
  for (let i = st.pendingBumpers.length - 1; i >= 0; i--) {
    const p = st.pendingBumpers[i];
    if (Math.hypot(p.src.x - p.x, p.src.y - p.y) >= p.src.r + p.r) {
      st.pendingBumpers.splice(i, 1);
      st.bumpers.push(p);
    }
  }
}

// ---------- walls ----------
function smallVerts(b) {
  const vs = [];
  for (let i = 0; i < 8; i++) {
    const a = Math.PI / 8 + i * Math.PI / 4;
    vs.push({ x: b.x + WALL_R * Math.cos(a), y: b.y + WALL_R * Math.sin(a) });
  }
  return vs;
}
function edgeBlocked(st, x1, y1, x2, y2) {
  for (let i = 0; i < 8; i++) {
    const a = VERTS[i], c = VERTS[(i + 1) % 8];
    if (segSegDist(x1, y1, x2, y2, a.x, a.y, c.x, c.y) < ARENA_CLEAR) return true;
  }
  if (pointSegDist(CX, CY, x1, y1, x2, y2) < abyssR(st) + ABYSS_GAP) return true;
  for (const bp of st.bumpers) {
    if (pointSegDist(bp.x, bp.y, x1, y1, x2, y2) < bp.r + BUMPER_CLEAR) return true;
  }
  for (const eb of st.balls) {
    if (eb.dead) continue;
    if (pointSegDist(eb.x, eb.y, x1, y1, x2, y2) < eb.r + BUMPER_CLEAR) return true;
  }
  for (const wl of st.walls) {
    if (segSegDist(x1, y1, x2, y2, wl.x1, wl.y1, wl.x2, wl.y2) < WALL_CLEAR) return true;
  }
  return false;
}
function candidateEdgesFor(st, b, dir) {
  const vs = smallVerts(b);
  const theta = -Math.PI / 2 + dir * Math.PI / 4;
  const out = [];
  for (let i = 0; i < 8; i++) {
    const midA = Math.PI / 8 + i * Math.PI / 4 + Math.PI / 8;
    if (Math.abs(angDiff(midA, theta)) < Math.PI / 4 + 0.01) {
      const p1 = vs[i], p2 = vs[(i + 1) % 8];
      out.push({
        x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y,
        blocked: edgeBlocked(st, p1.x, p1.y, p2.x, p2.y),
        middle: Math.abs(angDiff(midA, theta)) < 0.01,
      });
    }
  }
  return out;
}
function allDirsFull(st, b) {
  for (let d = 0; d < 8; d++) {
    const cands = candidateEdgesFor(st, b, d);
    for (const c of cands) if (c.blocked) return false;
  }
  return true;
}
function effectiveEdgesFor(st, b, dir) {
  const cands = candidateEdgesFor(st, b, dir);
  if (allDirsFull(st, b)) return cands;
  for (const c of cands) if (c.middle) return [c];
  return cands;
}
function anyPlaceable(st, b) {
  for (let d = 0; d < 8; d++) {
    const cands = candidateEdgesFor(st, b, d);
    for (const c of cands) if (!c.blocked) return true;
  }
  return false;
}
function placeWallsFor(st, b, dir) {
  const cands = effectiveEdgesFor(st, b, dir);
  const seq = ++st.wallSeq;
  let placed = 0;
  for (const c of cands) {
    if (!c.blocked) {
      st.walls.push({ x1: c.x1, y1: c.y1, x2: c.x2, y2: c.y2, by: b, seq });
      placed++;
    }
  }
  return placed;
}
function pruneWallsToAbyss(st) {
  for (let i = st.walls.length - 1; i >= 0; i--) {
    const w = st.walls[i];
    if (pointSegDist(CX, CY, w.x1, w.y1, w.x2, w.y2) < abyssR(st) + ABYSS_GAP) st.walls.splice(i, 1);
  }
}

// ---------- physics ----------
function stopBall(st, b) {
  b.vx = 0; b.vy = 0;
  b.stopped = true;
  clampInside(b);
}
function stepBall(st, b, dt) {
  if (b.dead || b.stopped) return;
  const f = Math.exp(-FRICTION * dt);
  b.vx *= f; b.vy *= f;
  if (ballSpeed(b) < STOP_SPEED) { stopBall(st, b); return; }
  b.x += b.vx * dt;
  b.y += b.vy * dt;
  // arena edges
  for (let i = 0; i < 8; i++) {
    const a = VERTS[i], c = VERTS[(i + 1) % 8];
    const ex = c.x - a.x, ey = c.y - a.y;
    const len = Math.hypot(ex, ey);
    let nx = -ey / len, ny = ex / len;
    const mx = (a.x + c.x) / 2, my = (a.y + c.y) / 2;
    if ((CX - mx) * nx + (CY - my) * ny < 0) { nx = -nx; ny = -ny; }
    const d = (b.x - a.x) * nx + (b.y - a.y) * ny;
    if (d < b.r) {
      b.x += nx * (b.r - d);
      b.y += ny * (b.r - d);
      const vn = b.vx * nx + b.vy * ny;
      if (vn < 0) {
        b.vx -= (1 + RESTITUTION) * vn * nx;
        b.vy -= (1 + RESTITUTION) * vn * ny;
        if (ballSpeed(b) < STOP_SPEED) { stopBall(st, b); return; }
      }
    }
  }
  // 連打の内円の壁 (現行 stepBall と同じ): 相手側が連打の力を持つ間、
  // この球にとって内円が一方通行の罠になる。外→内はそのまま通過し、
  // 内→外へ出ようとする時だけ、中心を円周の反対側へ鏡映しし、
  // 動径方向の速度を通常の反発で反射する (旧形 'both' は両方向で反射)。
  const irW = innerR();
  const wdx0 = b.x - CX, wdy0 = b.y - CY;
  const wd0 = Math.hypot(wdx0, wdy0);
  const wside = wd0 > irW ? 1 : wd0 < irW ? -1 : 0;
  if (wside !== 0) {
    const wallCol = comboWallColorFor(st, b);
    const wallMode = wallCol && st.comboWallModeFor ? st.comboWallModeFor[wallCol] : 'trap';
    const crossingBlocked = wallMode === 'both'
      ? (b.innerSide !== 0 && wside !== b.innerSide)
      : (b.innerSide === -1 && wside === 1);
    if (wallCol && crossingBlocked && wd0 > 0.001) {
      const wnx0 = wdx0 / wd0, wny0 = wdy0 / wd0;
      const nd0 = 2 * irW - wd0;
      b.x = CX + wnx0 * nd0;
      b.y = CY + wny0 * nd0;
      const wvn0 = b.vx * wnx0 + b.vy * wny0;
      b.vx -= (1 + RESTITUTION) * wvn0 * wnx0;
      b.vy -= (1 + RESTITUTION) * wvn0 * wny0;
      // 壁の計測 (追補5): 反射した球の色で数え、この手番の play 中に反射した印を付ける
      if (st.wallStats) st.wallStats[b.color === 'green' ? 'reflGreen' : 'reflRed']++;
      b.wallHit = true;
      if (ballSpeed(b) < STOP_SPEED) { stopBall(st, b); return; }
    } else {
      b.innerSide = wside;
    }
  }
  // placed walls
  for (const wl of st.walls) {
    const wdx = wl.x2 - wl.x1, wdy = wl.y2 - wl.y1;
    const wlen2 = wdx * wdx + wdy * wdy;
    let wt = wlen2 > 0 ? ((b.x - wl.x1) * wdx + (b.y - wl.y1) * wdy) / wlen2 : 0;
    wt = Math.max(0, Math.min(1, wt));
    const wcx = wl.x1 + wdx * wt, wcy = wl.y1 + wdy * wt;
    const wox = b.x - wcx, woy = b.y - wcy;
    const wod = Math.hypot(wox, woy);
    if (wod < b.r) {
      let wnx, wny;
      if (wod > 0.001) { wnx = wox / wod; wny = woy / wod; }
      else {
        const wlen = Math.sqrt(wlen2) || 1;
        wnx = -wdy / wlen; wny = wdx / wlen;
        if (b.vx * wnx + b.vy * wny > 0) { wnx = -wnx; wny = -wny; }
      }
      b.x = wcx + wnx * b.r;
      b.y = wcy + wny * b.r;
      const wvn = b.vx * wnx + b.vy * wny;
      if (wvn < 0) {
        b.vx -= (1 + RESTITUTION) * wvn * wnx;
        b.vy -= (1 + RESTITUTION) * wvn * wny;
        if (ballSpeed(b) < STOP_SPEED) { stopBall(st, b); return; }
      }
    }
  }
  // bumpers
  for (const bp of st.bumpers) {
    const bdx = b.x - bp.x, bdy = b.y - bp.y;
    const bd = Math.hypot(bdx, bdy);
    const minD = b.r + bp.r;
    if (bd < minD) {
      let bnx, bny;
      if (bd > 0.001) { bnx = bdx / bd; bny = bdy / bd; }
      else { const ba = Math.atan2(b.vy, b.vx); bnx = Math.cos(ba); bny = Math.sin(ba); }
      b.x = bp.x + bnx * minD;
      b.y = bp.y + bny * minD;
      const bvn = b.vx * bnx + b.vy * bny;
      if (bvn < 0) {
        b.vx -= 2 * bvn * bnx;
        b.vy -= 2 * bvn * bny;
        if (bp.cool <= 0) {
          const cs = ballSpeed(b);
          if (cs > 0) {
            const ns = cs + BUMPER_BOOST;
            b.vx *= ns / cs;
            b.vy *= ns / cs;
          }
          bp.cool = bumperCooldownNow(st);
        }
      }
    }
  }
}
function isDefenseRebound(st, receiver, other) {
  if (receiver.color === other.color) return false;
  const p = activePower(st, receiver.color);
  return !!p && p.type === 'defense';
}
// 強打の当たり (現行仕様・2026-12-12 再変更): 強化前後とも、相手の球の
// 進む向きは穴へまっ直ぐに変わる。違いは速さの下げ幅だけ:
// 強化前は移動速度が 50% 下がり (×0.5)、強化後は 80% 下がる (×0.2)。
// 球がちょうど中心にある場合は向きが定まらないので速さを下げるだけ。
function applyStrongHit(b, factor) {
  const s = ballSpeed(b) * factor;
  const dx = CX - b.x, dy = CY - b.y;
  const dl = Math.hypot(dx, dy);
  if (dl < 0.001 || s <= 0) {
    b.vx *= factor;
    b.vy *= factor;
    return;
  }
  b.vx = dx / dl * s;
  b.vy = dy / dl * s;
}
// `other` の側が強打の力を持つ間、`other` に触られた球が受ける強打の当たりの速さ係数。
// 強化なら 0.2、通常なら 0.5、力が無ければ null。
function strongModeFrom(st, other) {
  const p = activePower(st, other.color);
  if (!p || p.type !== 'strong') return null;
  return p.enhanced ? STRONG_REBOUND_ENHANCED : STRONG_REBOUND;
}
function settleAfterHit(b) {
  if (ballSpeed(b) >= STOP_SPEED) b.stopped = false;
  else if (b.stopped) { b.vx = 0; b.vy = 0; }
}
function collidePair(st, A, B) {
  if (A.dead || B.dead) return;
  const dx = B.x - A.x, dy = B.y - A.y;
  const dist = Math.hypot(dx, dy);
  const minD = A.r + B.r;
  if (dist >= minD) return;
  let nx, ny;
  if (dist > 0.001) { nx = dx / dist; ny = dy / dist; } else { nx = 1; ny = 0; }
  const overlap = (minD - dist) / 2;
  A.x -= nx * overlap; A.y -= ny * overlap;
  B.x += nx * overlap; B.y += ny * overlap;
  clampInside(A); clampInside(B);
  const rvn = (B.vx - A.vx) * nx + (B.vy - A.vy) * ny;
  if (rvn >= -1) return;
  const van = A.vx * nx + A.vy * ny;
  const vbn = B.vx * nx + B.vy * ny;
  A.vx += (vbn - van) * nx; A.vy += (vbn - van) * ny;
  B.vx += (van - vbn) * nx; B.vy += (van - vbn) * ny;
  if (isDefenseRebound(st, A, B)) { A.vx *= DEFENSE_REBOUND; A.vy *= DEFENSE_REBOUND; }
  if (isDefenseRebound(st, B, A)) { B.vx *= DEFENSE_REBOUND; B.vy *= DEFENSE_REBOUND; }
  if (A.color !== B.color) {
    // 防御の 10% が先に適用された後の速さに対して、強打の当たりが
    // 反動半分+向き差し替えを行う (実機 collidePair と同じ順序)
    const strongA = strongModeFrom(st, B);
    const strongB = strongModeFrom(st, A);
    if (strongA) applyStrongHit(A, strongA);
    if (strongB) applyStrongHit(B, strongB);
  }
  // 同色同士の接触は通常の物理のみ (連打の外向き補正・強打の向き直しは廃止済み)
  settleAfterHit(A);
  settleAfterHit(B);
}
function collideBalls(st) {
  st.collideTick++;
  for (let i = 0; i < st.balls.length; i++) {
    for (let j = i + 1; j < st.balls.length; j++) collidePair(st, st.balls[i], st.balls[j]);
  }
}
function allStopped(st) {
  for (const b of st.balls) {
    if (b.dead) continue;
    if (!b.stopped) return false;
  }
  return true;
}
// play フェーズを全停止まで進める (80秒で強制停止。startElapsed は
// その脚の開始時点の経過秒で、奈落の再発射は残り60秒 = 経過20秒から始まる)
function runPlay(st, startElapsed = 0) {
  st.playElapsed = startElapsed;
  let guard = 0;
  while (!allStopped(st)) {
    if (st.playElapsed >= 80) {
      for (const b of st.balls) if (!b.dead) stopBall(st, b);
      break;
    }
    let maxS = 0;
    for (const b of st.balls) if (!b.dead) maxS = Math.max(maxS, ballSpeed(b));
    const sub = Math.max(1, Math.min(48, Math.ceil(maxS * DT / (BALL_R * 0.6))));
    const sdt = DT / sub;
    for (let si = 0; si < sub; si++) {
      for (const b of st.balls) stepBall(st, b, sdt);
      collideBalls(st);
      for (const b of st.balls) updateAbyssSlow(st, b);
      for (const b of st.balls) updateNarakuSlow(st, b);
    }
    updatePendingBumpers(st);
    for (const bp of st.bumpers) if (bp.cool > 0 && bp.cool !== Infinity) bp.cool = Math.max(0, bp.cool - DT);
    st.playElapsed += DT;
    if (++guard > 60 * 200) break; // 安全弁 (200秒分)
  }
}

// ---------- resolution ----------
function clawAngleDeg(from, to) {
  const ax = from.x - CX, ay = from.y - CY;
  const bx = to.x - CX, by = to.y - CY;
  const la = Math.hypot(ax, ay), lb = Math.hypot(bx, by);
  if (la < 0.001 || lb < 0.001) return 0;
  let cos = (ax * bx + ay * by) / (la * lb);
  cos = Math.max(-1, Math.min(1, cos));
  return Math.acos(cos) * 180 / Math.PI;
}
function clawPullPairs(st) {
  const pairs = [];
  if (!st.launchedBall || st.launchedBall.type !== 'claw') return pairs;
  const mine = aliveBalls(st, st.side);
  const foes = aliveBalls(st, st.side === 'green' ? 'red' : 'green');
  const minAngle = st.launchedBall.enhanced ? CLAW_ANGLE_ENHANCED : CLAW_ANGLE;
  for (const m of mine) for (const f of foes) {
    pairs.push({ from: m, to: f, target: clawAngleDeg(m, f) >= minAngle });
  }
  return pairs;
}
// 1回の停止時判定フェーズ: 分離→(遅れ生成)→落下判定 (深淵+奈落の穴、
// どちらも縁基準・現在の半径)→深淵際の押し出し→仕上げ分離→勝敗。
// 落下の帰属 (拡大中の落下・穴による落下・再発射脚の落下) もここで数える。
// 深淵と穴の両方に接していた球は深淵への落下として数える (1個として数える)。
function resolutionPhase(st, growthOnly, events, includeDelayed) {
  separateTouchingBalls(st);
  if (!growthOnly && includeDelayed) maybeCreateDelayedHoles(st, events);
  const resFall = { green: 0, red: 0 };
  const pushes = [];
  for (const b of st.balls) {
    if (b.dead) continue;
    const act = abyssOnStop(st, b);
    const hole = act === 'fall' ? null : narakuHoleFor(st, b);
    if (act === 'fall' || hole) {
      resFall[b.color]++; b.dead = true; b.vx = 0; b.vy = 0; b.stopped = true;
      if (!growthOnly && st.wallStats) {
        const cap = b.color === 'green' ? 'Green' : 'Red';
        if (b.wallHit) st.wallStats['fallsStrict' + cap]++;
        if (comboWallColorFor(st, b)) st.wallStats['fallsActive' + cap]++;
      }
      if (b.r >= GROWN_R) {
        const gs = st.growStats[otherColor(b.color)];
        gs.enlargedFalls++;
        if (hole) gs.enlargedHoleFalls++; else gs.enlargedAbyssFalls++;
      }
      if (hole) {
        const ns = st.narakuStats[hole.owner];
        ns.holeFalls++;
        if (hole.delayed) ns.delayedHoleFalls++;
      }
      const nt = st.narakuTurn;
      if (!growthOnly && nt) {
        const ns = st.narakuStats[nt.owner];
        if (nt.legIndex >= 1) {
          if (b.color === nt.owner) ns.relaunchLegOwnFalls++; else ns.relaunchLegFoeFalls++;
        }
        if (b === nt.ball) {
          if (nt.legIndex >= 1) ns.narakuFellRelaunchLeg++; else ns.narakuFellFirstLeg++;
        }
      }
    }
    else if (act === 'push') pushes.push(b);
  }
  for (const b of pushes) {
    const t = pushTarget(st, b);
    b.x = t.x; b.y = t.y;
  }
  separateTouchingBalls(st);
  st.fallen.green += resFall.green;
  st.fallen.red += resFall.red;
  if (events) events.push({ kind: 'resolution', growthOnly: !!growthOnly, falls: { ...resFall } });
  // 勝敗の正しい決まり (2026-12-12 本人訂正): 「相手を2つ落とせば勝ち」ではなく
  // 「自軍の球が残り1〜0球になったら負け」。同時決着は出番側の負け。
  // 第1章 (3球) では落下2個と一致するが、第2章 (4球) では落下3個が必要。
  const greenAlive = aliveBalls(st, 'green').length;
  const redAlive = aliveBalls(st, 'red').length;
  if (greenAlive <= 1 && redAlive <= 1) st.winner = otherColor(st.side);
  else if (redAlive <= 1) st.winner = 'green';
  else if (greenAlive <= 1) st.winner = 'red';
  return resFall;
}
function addFalls(a, b) { return { green: a.green + b.green, red: a.red + b.red }; }

// 出番の解決全体。戻り値: { falls: {green, red}, clawFired: bool }
// - 鉤爪を発射した出番: 判定→引き寄せ→再び動いて判定 (遅れ生成は最後の判定で)
// - 奈落を発射した出番: 判定→(生存していれば) 穴の生成+再発射→判定…を
//   未強化1回/強化2回の再発射まで繰り返す。穴が0個で終われば遅れ生成の待機を置く
// - それ以外: 判定1回 (遅れ生成を含む)
function runResolution(st, growthOnly, events) {
  if (growthOnly) {
    const falls = resolutionPhase(st, true, events, false);
    if (!st.winner) checkEnhance(st);
    return { falls, clawFired: false };
  }
  const launched = st.launchedBall;
  if (launched && launched.type === 'claw' && !st.clawFired) {
    let falls = resolutionPhase(st, false, events, false);
    if (st.winner) return { falls, clawFired: false };
    const pairs = clawPullPairs(st);
    if (pairs.length) {
      st.clawFired = true;
      let anyTarget = false;
      for (const p of pairs) {
        if (!p.target) continue;
        const to = p.to, from = p.from;
        if (to.dead) continue;
        const dx = from.x - to.x, dy = from.y - to.y;
        const dl = Math.hypot(dx, dy) || 1;
        to.vx += dx / dl * CLAW_SPEED;
        to.vy += dy / dl * CLAW_SPEED;
        to.stopped = false;
        anyTarget = true;
      }
      if (events) events.push({ kind: 'claw', targets: pairs.filter(p => p.target).length });
      if (anyTarget) runPlay(st);
      falls = addFalls(falls, resolutionPhase(st, false, events, true));
      if (!st.winner) checkEnhance(st);
      return { falls, clawFired: true };
    }
    // 引き寄せの組が無い極端な局面でも遅れ生成の判定は行う
    falls = addFalls(falls, resolutionPhase(st, false, events, true));
    if (!st.winner) checkEnhance(st);
    return { falls, clawFired: false };
  }
  const nt = st.narakuTurn;
  if (nt && launched && launched.type === 'naraku' && nt.ball === launched) {
    const allowed = nt.enhanced ? 2 : 1;
    let falls = { green: 0, red: 0 };
    for (let leg = 0; ; leg++) {
      nt.legIndex = leg;
      falls = addFalls(falls, resolutionPhase(st, false, events, false));
      if (st.winner || nt.ball.dead || leg >= allowed) break;
      // 再発射の直前: 直前の脚が完全移動なら、停止位置 (=再発射の出発位置) に穴
      const moved = Math.hypot(nt.ball.x - nt.legStart.x, nt.ball.y - nt.legStart.y);
      const ns = st.narakuStats[nt.owner];
      if (moved >= COMPLETE_MOVE_DIST) {
        ns.completeLegs++;
        const hole = createNarakuHole(st, nt.owner, nt.ball.x, nt.ball.y, {
          untilTurn: st.turn + 1, delayed: false, cap: nt.enhanced ? 2 : 1,
        });
        nt.holesCreated++;
        ns.holesCreated++;
        if (events) events.push({ kind: 'narakuHole', owner: nt.owner, x: hole.x, y: hole.y, moved });
      } else {
        ns.incompleteLegs++;
      }
      nt.relaunches++;
      ns.relaunches++;
      nt.legStart = { x: nt.ball.x, y: nt.ball.y };
      for (const rb of st.balls) refreshInnerSide(st, rb);
      const a = st.rng() * Math.PI * 2;
      nt.ball.vx = Math.cos(a) * LAUNCH_SPEED;
      nt.ball.vy = Math.sin(a) * LAUNCH_SPEED;
      nt.ball.stopped = false;
      if (events) events.push({ kind: 'narakuRelaunch', owner: nt.owner, leg: leg + 1 });
      runPlay(st, 20); // 再発射はタイマーを残り60秒 (経過20秒) から数え直す
    }
    // 遅れ生成の判定は「次の相手の出番」の最後の停止判定に含める (txt 16節)。
    // この出番の手番側ではなく相手側に待機が残っている場合、奈落の再発射の
    // 解決が終わった後にもう一度だけ判定を回し、遅れ生成の穴を含める
    // (上のループ内の各停止判定では含めない。追補10で発見・修正)。
    if (!st.winner) {
      const pend = st.narakuPending[otherColor(nt.owner)];
      if (pend && pend.deadlineTurn === st.turn) {
        falls = addFalls(falls, resolutionPhase(st, false, events, true));
      }
    }
    if (!st.winner && !nt.ball.dead && nt.holesCreated === 0) {
      st.narakuPending[nt.owner] = {
        ball: nt.ball, origin: null, deadlineTurn: st.turn + 1, enhanced: nt.enhanced,
      };
      st.narakuStats[nt.owner].pendingSet++;
      if (events) events.push({ kind: 'narakuPending', owner: nt.owner });
    }
    if (!st.winner) checkEnhance(st);
    st.narakuTurn = null;
    return { falls, clawFired: false };
  }
  const falls = resolutionPhase(st, false, events, true);
  if (!st.winner) checkEnhance(st);
  return { falls, clawFired: false };
}
function checkEnhance(st) {
  for (const b of st.balls) {
    if (b.dead || b.enhanced || st.sideClaimed[b.color]) continue;
    // 箱は第1章の6地点に固定。現在の配置の球の home 情報からは決めない。
    for (const spot of SQUARE_SPOTS) {
      const key = squareKey(spot.color, spot.type);
      if (isSquareGoneFor(st, b.color, key)) continue;
      const sp = squarePosAt(spot.ang);
      if (Math.hypot(b.x - sp.x, b.y - sp.y) <= b.r) {
        claimBox(st, b, key);
        break;
      }
    }
  }
}

// ---------- turn flow ----------
// move: { ball, dir } dir=-1 は壁なし。doConfirm 相当。
// 順序: 遅れ生成の元位置の捕捉 → 力の設定 (転重なら相手全球の拡大+分離)
// → 壁設置 → バンパー → 発射。拡大+分離を壁より先に行うのは txt に
// 明記が無い点の仮定で、壁・バンパーは分離後の発射球位置に付く。
function applyMove(st, move, rng) {
  st.rng = rng;
  const b = move.ball;
  capturePendingOrigins(st);
  st.launchedBall = b;
  st.clawFired = false;
  st.narakuTurn = null;
  for (const rb of st.balls) rb.wallHit = false;
  if (b.type === 'defense' || b.type === 'strong' ||
      (b.type === 'combo' && !(st.noComboFor && st.noComboFor[st.side]))) {
    st.sidePower[st.side] = { type: b.type, enhanced: b.enhanced, untilTurn: st.turn + 1 };
  } else if (b.type === 'swap' && !(st.noSwapFor && st.noSwapFor[st.side])) {
    // 新《転重》: 未強化は発射した出番だけ、強化は次の相手の出番まで相手全球が34
    st.sidePower[st.side] = { type: 'swap', enhanced: b.enhanced, untilTurn: st.turn + (b.enhanced ? 1 : 0) };
    st.growStats[st.side].activations++;
    if (b.enhanced) st.growStats[st.side].enhancedActivations++;
  } else {
    st.sidePower[st.side] = null;
  }
  // 半径を力に合わせる。転重の成長直後は分離して2px以上の隙間を確保してから発射する。
  // 相手の強化転重で自軍が拡大中の場合はそのまま (半径は出番開始時に同期済み)。
  refreshRadii(st, b.type === 'swap');
  let placed = 0;
  if (move.dir >= 0 && st.wallLeft[st.side] > 0 && anyPlaceable(st, b)) {
    placed = placeWallsFor(st, b, move.dir);
  }
  if (placed > 0) {
    st.wallLeft[st.side]--;
    b.builds++;
    addBumper(st, b.x, b.y, b);
  }
  // 発射のたびに全球の内円の内外を再判定する (連打の壁の追跡の初期化)
  for (const rb of st.balls) refreshInnerSide(st, rb);
  if (b.type === 'naraku' && !(st.noNarakuFor && st.noNarakuFor[st.side])) {
    st.narakuTurn = {
      owner: st.side, ball: b, enhanced: b.enhanced,
      legStart: { x: b.x, y: b.y }, legIndex: 0, holesCreated: 0, relaunches: 0,
    };
    st.narakuStats[st.side].plays++;
    if (b.enhanced) st.narakuStats[st.side].enhancedPlays++;
  }
  const a = rng() * Math.PI * 2;
  b.vx = Math.cos(a) * LAUNCH_SPEED;
  b.vy = Math.sin(a) * LAUNCH_SPEED;
  b.stopped = false;
}
// 手番開始処理 (advanceTurn 相当): 失効 (穴・遅れ生成の待機・転重の縮小) →
// 深淵成長チェック → 遅れ生成の元位置の捕捉。true を返したら成長解決が起きた。
function growthCheck(st, events) {
  syncTurnStart(st);
  let grew = false;
  if (st.turn >= 8) {
    pruneWallsToAbyss(st);
    let anyFall = false;
    for (const b of st.balls) {
      if (!b.dead && abyssOnStop(st, b) === 'fall') { anyFall = true; break; }
    }
    if (anyFall) {
      runResolution(st, true, events);
      grew = true;
    }
  }
  capturePendingOrigins(st);
  return grew;
}

module.exports = {
  mulberry32, newGame, cloneState, aliveBalls, activePower, abyssR, abyssOnStop,
  anyPlaceable, effectiveEdgesFor, candidateEdgesFor, applyMove, runPlay,
  runResolution, growthCheck, clawPullPairs, ballSpeed, CX, CY, BALL_R,
  GROWN_R, NARAKU_HOLE_R, COMPLETE_MOVE_DIST, innerR, MAX_TURNS,
  // 単体テスト用
  applyStrongHit, strongModeFrom, comboWallColorFor, abyssFactorFor,
  collidePair, stepBall, refreshInnerSide, updateAbyssSlow, updateNarakuSlow,
  checkEnhance, squarePosFor, squareSpotPos, separateTouchingBalls,
  desiredRadius, refreshRadii, createNarakuHole, narakuHoleFor,
  syncTurnStart, capturePendingOrigins, maybeCreateDelayedHoles,
};

// 『球響盤』現行実装 (ver.3.1系, スペース v91 時点) の物理・ルールを再現した計測エンジン。
// ソース: ~/workspace/ts-spaces/ba-jiao-borushi-zuo/index.html の該当関数を忠実に移植。
// 簡略化した点 (手の良し悪しに影響しない範囲):
//   - 描画・音・ヒットストップ/スローモーション等の演出は省略 (物理の軌跡は変わらない)
//   - フレーム dt は 1/60 固定 (実機は rAF の実経過時間, 上限 0.033)
//   - 落下・押し出しアニメーションは即時適用 (アニメ中は他球が全て停止しているため相互作用なし)
//   - バンパーのクールタイムは「その発射の再生経過秒」で計算 (実機は performance.now 基準)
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
const ABYSS_SLOW_OWN = 0.8, ABYSS_SLOW_FOE = 0.4, ABYSS_SLOW_FOE_STRONG = 0.2;
const BUMPER_R = BALL_R, BUMPER_BOOST = 1750;
const WALL_R = 30, ARENA_CLEAR = 14, BUMPER_CLEAR = 7, WALL_CLEAR = 10;
const ABYSS_BASE = 17, ABYSS_GAP = 8;
const STOP_GAP = 2, OUTLINE = 1, WALL_OUT = 3.5, ARENA_OUT = 1.5;
const COMBO_TURN = 30, COMBO_TURN_ENHANCED = 45;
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

function makeBall(x, y, color, type, homeAng) {
  return {
    x, y, vx: 0, vy: 0, r: BALL_R,
    color, type, homeAng,
    builds: 0, enhanced: false, enhanceLevel: 0,
    abyssSlowIn: false,
    stopped: true, dead: false,
  };
}

function newGame(ballTypes, firstSide) {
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
  };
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
  for (const p of positions) {
    st.balls.push(makeBall(CX + ir * Math.cos(p.ang), CY + ir * Math.sin(p.ang), p.color, p.type, p.ang));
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
  };
  // relink object references: launchedBall, pendingBumpers.src, walls.by
  if (st.launchedBall) c.launchedBall = c.balls[st.balls.indexOf(st.launchedBall)];
  c.pendingBumpers.forEach((p, i) => { p.src = c.balls[st.balls.indexOf(st.pendingBumpers[i].src)]; });
  c.walls.forEach((w, i) => { if (st.walls[i].by) w.by = c.balls[st.balls.indexOf(st.walls[i].by)]; });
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
function abyssFactorFor(st, b) {
  const foePower = activePower(st, b.color === 'green' ? 'red' : 'green');
  if (foePower && foePower.type === 'defense' && foePower.enhanced) return ABYSS_SLOW_FOE_STRONG;
  return b.color === st.side ? ABYSS_SLOW_OWN : ABYSS_SLOW_FOE;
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

// ---------- bumpers ----------
function bumperCooldownNow(st) {
  const remainSec = 180 - st.playElapsed;
  if (remainSec >= 175) return 0;
  if (remainSec < 10) return Infinity;
  if (remainSec >= 170) return 0.6;
  const cd = 0.6 + 0.2 * Math.ceil((170 - remainSec) / 10);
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
// 強打の第2能力 (v94〜): 自軍に強打の力が続く間、その側の球が相手の球以外のもの
// (自軍の球・バンパー・壁・盤の外周) に反射するたび、その場で相手の生きている
// 球からランダムに1つを選び、速さを保ったまま真っ直ぐ向き直る。
function aimAtTarget(st, b) {
  const p = activePower(st, b.color);
  if (!p || p.type !== 'strong') return false;
  const s = ballSpeed(b);
  if (s <= 0) return false;
  const foes = st.balls.filter(fb => fb.color !== b.color && !fb.dead);
  if (!foes.length) return false;
  const t = foes[Math.floor(st.rng() * foes.length)];
  const dx = t.x - b.x, dy = t.y - b.y;
  const dl = Math.hypot(dx, dy);
  if (dl < 0.001) return false;
  b.vx = dx / dl * s;
  b.vy = dy / dl * s;
  return true;
}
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
        aimAtTarget(st, b);
        if (ballSpeed(b) < STOP_SPEED) { stopBall(st, b); return; }
      }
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
        aimAtTarget(st, b);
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
        aimAtTarget(st, b);
      }
    }
  }
}
function bendTowardHole(b, full) {
  const s = ballSpeed(b);
  if (s <= 0) return;
  const hx = CX - b.x, hy = CY - b.y;
  const hl = Math.hypot(hx, hy);
  if (hl < 0.001) return;
  if (full) { b.vx = hx / hl * s; b.vy = hy / hl * s; return; }
  const av = Math.atan2(b.vy, b.vx);
  const na = av + angDiff(Math.atan2(hy, hx), av) / 2;
  b.vx = Math.cos(na) * s;
  b.vy = Math.sin(na) * s;
}
function correctOutward(b, maxDeg) {
  const s = ballSpeed(b);
  if (s <= 0) return;
  const ox = b.x - CX, oy = b.y - CY;
  const ol = Math.hypot(ox, oy);
  if (ol < 0.001) return;
  const dev = angDiff(Math.atan2(b.vy, b.vx), Math.atan2(oy, ox));
  const maxRad = maxDeg * Math.PI / 180;
  const cut = Math.min(Math.abs(dev), maxRad);
  if (cut <= 0) return;
  const na = Math.atan2(b.vy, b.vx) - Math.sign(dev) * cut;
  b.vx = Math.cos(na) * s;
  b.vy = Math.sin(na) * s;
}
function isDefenseRebound(st, receiver, other) {
  if (receiver.color === other.color) return false;
  const p = activePower(st, receiver.color);
  return !!p && p.type === 'defense';
}
function bendModeFrom(st, other) {
  const p = activePower(st, other.color);
  if (!p || p.type !== 'strong') return null;
  return p.enhanced ? 'full' : 'half';
}
function comboCapFrom(st, color) {
  const p = activePower(st, color);
  if (!p || p.type !== 'combo') return null;
  return p.enhanced ? COMBO_TURN_ENHANCED : COMBO_TURN;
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
    const bendA = bendModeFrom(st, B);
    const bendB = bendModeFrom(st, A);
    if (bendA) bendTowardHole(A, bendA === 'full');
    if (bendB) bendTowardHole(B, bendB === 'full');
  }
  if (A.color === B.color) {
    const cap = comboCapFrom(st, A.color);
    if (cap) { correctOutward(A, cap); correctOutward(B, cap); }
    // 強打の第2能力: 同色同士の接触も「相手の球以外への反射」なので、
    // 連打の補正の後に両球とも向き直る (実機 collidePair と同じ順序)
    aimAtTarget(st, A);
    aimAtTarget(st, B);
  }
  settleAfterHit(A);
  settleAfterHit(B);
}
function collideBalls(st) {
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
// play フェーズを全停止まで進める (180秒で強制停止)
function runPlay(st) {
  st.playElapsed = 0;
  let guard = 0;
  while (!allStopped(st)) {
    if (st.playElapsed >= 180) {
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
// 1回の解決 (分離→落下/押し出し→仕上げ分離→勝敗→鉤爪→強化) を実行。
// 戻り値: { falls: {green, red}, clawFired: bool }
function runResolution(st, growthOnly, events) {
  separateTouchingBalls(st);
  const resFall = { green: 0, red: 0 };
  const pushes = [];
  for (const b of st.balls) {
    if (b.dead) continue;
    const act = abyssOnStop(st, b);
    if (act === 'fall') { resFall[b.color]++; b.dead = true; b.vx = 0; b.vy = 0; b.stopped = true; }
    else if (act === 'push') pushes.push(b);
  }
  for (const b of pushes) {
    const t = pushTarget(st, b);
    b.x = t.x; b.y = t.y;
  }
  // finishResolution
  separateTouchingBalls(st);
  st.fallen.green += resFall.green;
  st.fallen.red += resFall.red;
  if (events) events.push({ kind: 'resolution', growthOnly: !!growthOnly, falls: { ...resFall } });
  // 勝敗の正しい決まり (2026-12-12 本人訂正): 「相手を2つ落とせば勝ち」ではなく
  // 「自軍の球が残り1〜0球になったら負け」。同時の場合は緑の負け。
  // 第1章 (3球) では落下2個と一致するが、第2章 (4球) では落下3個が必要。
  const greenAlive = aliveBalls(st, 'green').length;
  const redAlive = aliveBalls(st, 'red').length;
  if (greenAlive <= 1 && redAlive <= 1) { st.winner = 'red'; return { falls: resFall, clawFired: false }; }
  if (redAlive <= 1) { st.winner = 'green'; return { falls: resFall, clawFired: false }; }
  if (greenAlive <= 1) { st.winner = 'red'; return { falls: resFall, clawFired: false }; }
  let fired = false;
  if (!growthOnly && !st.clawFired) {
    const pairs = clawPullPairs(st);
    if (pairs.length) {
      // 実機: 紐が伸びきると対象ペアの引きが発動し、ボールが再び動き出す。
      // 対象が無くても全停止→2回目の解決 (分離+落下判定) がそのまま走る。
      st.clawFired = true;
      fired = true;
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
      const second = runResolution(st, false, events);
      return {
        falls: { green: resFall.green + second.falls.green, red: resFall.red + second.falls.red },
        clawFired: true,
      };
    }
  }
  checkEnhance(st);
  return { falls: resFall, clawFired: fired };
}
function checkEnhance(st) {
  for (const b of st.balls) {
    if (b.dead || b.enhanced || st.sideClaimed[b.color]) continue;
    for (const owner of st.balls) {
      if (owner.type === 'combo') continue;
      const key = squareKey(owner.color, owner.type);
      if (isSquareGoneFor(st, b.color, key)) continue;
      const sp = squarePosFor(owner);
      if (Math.hypot(b.x - sp.x, b.y - sp.y) <= b.r) {
        claimBox(st, b, key);
        break;
      }
    }
  }
}

// ---------- turn flow ----------
// move: { ball, dir } dir=-1 は壁なし。doConfirm 相当。
function applyMove(st, move, rng) {
  st.rng = rng;
  const b = move.ball;
  let placed = 0;
  if (move.dir >= 0 && st.wallLeft[st.side] > 0 && anyPlaceable(st, b)) {
    placed = placeWallsFor(st, b, move.dir);
  }
  if (placed > 0) {
    st.wallLeft[st.side]--;
    b.builds++;
    addBumper(st, b.x, b.y, b);
  }
  st.launchedBall = b;
  st.clawFired = false;
  if (b.type === 'defense' || b.type === 'strong' || b.type === 'combo') {
    st.sidePower[st.side] = { type: b.type, enhanced: b.enhanced, untilTurn: st.turn + 1 };
  }
  if (b.type === 'combo') {
    for (const lb of aliveBalls(st, st.side)) {
      const la = rng() * Math.PI * 2;
      lb.vx = Math.cos(la) * LAUNCH_SPEED;
      lb.vy = Math.sin(la) * LAUNCH_SPEED;
      lb.stopped = false;
    }
  } else {
    const a = rng() * Math.PI * 2;
    b.vx = Math.cos(a) * LAUNCH_SPEED;
    b.vy = Math.sin(a) * LAUNCH_SPEED;
    b.stopped = false;
  }
}
// 手番開始時の深淵成長チェック (advanceTurn 相当)。true を返したら成長解決が起きた。
function growthCheck(st, events) {
  if (st.turn >= 8) {
    pruneWallsToAbyss(st);
    let anyFall = false;
    for (const b of st.balls) {
      if (!b.dead && abyssOnStop(st, b) === 'fall') { anyFall = true; break; }
    }
    if (anyFall) {
      runResolution(st, true, events);
      return true;
    }
  }
  return false;
}

module.exports = {
  mulberry32, newGame, cloneState, aliveBalls, activePower, abyssR, abyssOnStop,
  anyPlaceable, effectiveEdgesFor, candidateEdgesFor, applyMove, runPlay,
  runResolution, growthCheck, clawPullPairs, ballSpeed, CX, CY, BALL_R,
  MAX_TURNS,
};

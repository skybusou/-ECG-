"use strict";
// 球響盤 ver.4 トラック試作 — 多重シミュレーション
// 物理はスペースの index.html の実装をそのまま複製（SE・描画は除く）。
// フレーム dt はブラウザの rAF 相当として 1/60 固定（ソースは dt を最大0.033に制限）。

// ===== コース寸法（ソースと同一） =====
var W = 360, H = 580;
var CX = W / 2, CY = H / 2;
var HALF = 115;
var R_OUT = 150;
var R_IN = 38;
var BALL_R = 8;
var D_MIN = R_IN + BALL_R;
var D_MAX = R_OUT - BALL_R;
var TOP_Y = CY - HALF;
var BOT_Y = CY + HALF;

// ===== 物理定数（ソースと同一） =====
var RETENTION = 0.87;
var RETENTION_LOW = 0.97;
var RETENTION_HIGH = 0.5;
var SPEED_BORDER = 100;
var SPEED_HIGH = 750;
var STOP_SPEED = 10;
var REST = 0.86;
var LAUNCH_SPEED = 350;
var ZONE_EXTRA_STRAIGHT = 0.75;
var ZONE_EXTRA_CURVE = 0.85;

var ZONE = { LEFT: "left", RIGHT: "right", TOP: "top", BOTTOM: "bottom" };

function spineInfo(x, y) {
  var cy = Math.max(TOP_Y, Math.min(BOT_Y, y));
  var dx = x - CX, dy = y - cy;
  var d = Math.sqrt(dx * dx + dy * dy);
  var rx, ry;
  if (d < 1e-9) { rx = 1; ry = 0; d = 0; }
  else { rx = dx / d; ry = dy / d; }
  return {
    cx: CX, cy: cy, d: d, rx: rx, ry: ry,
    tx: ry, ty: -rx,
    cap: (cy === TOP_Y && y < TOP_Y) ? "top" : (cy === BOT_Y && y > BOT_Y) ? "bottom" : null
  };
}

function zoneOf(x, y) {
  var info = spineInfo(x, y);
  if (info.cap === "top") return ZONE.TOP;
  if (info.cap === "bottom") return ZONE.BOTTOM;
  return x < CX ? ZONE.LEFT : ZONE.RIGHT;
}

var VALVES = [
  { y: BOT_Y, x1: CX - R_OUT, x2: CX - R_IN, forward: +1, valve: true },
  { y: BOT_Y, x1: CX + R_IN,  x2: CX + R_OUT, forward: -1, valve: true },
  { y: TOP_Y, x1: CX + R_IN,  x2: CX + R_OUT, forward: -1, valve: true },
  { y: TOP_Y, x1: CX - R_OUT, x2: CX - R_IN, forward: +1, valve: true }
];

function startPositions() {
  return [
    { x: CX + 70,  y: TOP_Y + 14, team: "red"   },
    { x: CX + 118, y: TOP_Y + 14, team: "green" },
    { x: CX + 70,  y: BOT_Y + 14, team: "red"   },
    { x: CX + 118, y: BOT_Y + 14, team: "green" },
    { x: CX - 70,  y: BOT_Y - 14, team: "green" },
    { x: CX - 118, y: BOT_Y - 14, team: "red"   },
    { x: CX - 70,  y: TOP_Y - 14, team: "green" },
    { x: CX - 118, y: TOP_Y - 14, team: "red"   }
  ];
}

var BUMPER_R = 17;
var BUMPERS = [
  { x: CX - 116, y: CY + 70, team: "green", name: "left" },
  { x: CX + 116, y: CY - 70, team: "red",   name: "right" },
  { x: 72.6,  y: 131.1, team: "green", name: "top" },
  { x: 287.4, y: 448.9, team: "red",   name: "bottom" }
];

// ===== 乱数（試行ごとにシードを変える） =====
function mulberry32(seed) {
  var a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    var t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ===== 1試行 =====
var DT = 1 / 60;
var CAP = 1440;

function runTrial(rng) {
  var balls = startPositions().map(function (p) {
    return { x: p.x, y: p.y, px: p.x, py: p.y, vx: 0, vy: 0, team: p.team,
             lastMoveT: 0, travel: 0, firstStopT: null, finalStopZone: null, finalStopT: null, wasMoving: true };
  });
  for (var i = 0; i < balls.length; i++) {
    var a = rng() * Math.PI * 2;
    balls[i].vx = Math.cos(a) * LAUNCH_SPEED;
    balls[i].vy = Math.sin(a) * LAUNCH_SPEED;
  }

  var bumperHits = { red: 0, green: 0 };
  var prevDiff = 0, zeroReturns = 0, maxAbsDiff = 0;
  var bumperHitsEach = [0, 0, 0, 0];
  var valveBounces = 0;
  // ===== 詳細調査用の追加記録 =====
  var lastBumperT = null;              // 最後のバンパー発動時刻
  var firstBelow8T = null;             // 動球数が初めて8未満になった時刻
  var belowEpisodes = 0, recoveries = 0, wasBelow = false, belowTime = 0;
  var minMoving60 = 8;                 // 最初の60秒での最小動球数
  var hits60 = null, valve60 = null;   // t=60 時点のスナップショット
  var secMoving = [], secCumHits = []; // 秒単位サンプル（index=秒）
  var nextSec = 1;

  function stepBall(b, dt) {
    b.px = b.x; b.py = b.y;
    var sp0 = Math.sqrt(b.vx * b.vx + b.vy * b.vy);
    var f = Math.pow(sp0 > SPEED_HIGH ? RETENTION_HIGH : sp0 < SPEED_BORDER ? RETENTION_LOW : RETENTION, dt);
    var zone = zoneOf(b.x, b.y);
    var zoneExtra = null;
    if (b.team === "red") {
      if (zone === ZONE.RIGHT) zoneExtra = ZONE_EXTRA_STRAIGHT;
      else if (zone === ZONE.BOTTOM) zoneExtra = ZONE_EXTRA_CURVE;
    } else if (b.team === "green") {
      if (zone === ZONE.LEFT) zoneExtra = ZONE_EXTRA_STRAIGHT;
      else if (zone === ZONE.TOP) zoneExtra = ZONE_EXTRA_CURVE;
    }
    if (zoneExtra !== null) f *= Math.pow(zoneExtra, dt);
    b.vx *= f; b.vy *= f;

    var sp1 = Math.sqrt(b.vx * b.vx + b.vy * b.vy);
    if (sp1 <= STOP_SPEED) { b.vx = 0; b.vy = 0; }

    b.x += b.vx * dt;
    b.y += b.vy * dt;

    var info = spineInfo(b.x, b.y);
    if (info.d > D_MAX) {
      var push = D_MAX - info.d;
      b.x += info.rx * push; b.y += info.ry * push;
      var vr = b.vx * info.rx + b.vy * info.ry;
      if (vr > 0) {
        b.vx -= (1 + REST) * vr * info.rx; b.vy -= (1 + REST) * vr * info.ry;
      }
    } else if (info.d < D_MIN) {
      var push2 = D_MIN - info.d;
      b.x += info.rx * push2; b.y += info.ry * push2;
      var vr2 = b.vx * info.rx + b.vy * info.ry;
      if (vr2 < 0) {
        b.vx -= (1 + REST) * vr2 * info.rx; b.vy -= (1 + REST) * vr2 * info.ry;
      }
    }

    for (var i = 0; i < VALVES.length; i++) {
      var v = VALVES[i];
      if (!v.valve) continue;
      var wasAbove = b.py < v.y, isAbove = b.y < v.y;
      if (wasAbove === isAbove) continue;
      var denom = (b.y - b.py);
      var t = denom !== 0 ? (v.y - b.py) / denom : 0;
      var crossX = b.px + (b.x - b.px) * t;
      if (crossX < v.x1 - BALL_R || crossX > v.x2 + BALL_R) continue;
      var dir = b.y > b.py ? +1 : -1;
      if (dir !== v.forward) {
        b.y = b.py;
        b.vy = -b.vy * REST;
        valveBounces++;
      }
    }
  }

  function collideBalls() {
    for (var i = 0; i < balls.length; i++) {
      for (var j = i + 1; j < balls.length; j++) {
        var a = balls[i], b = balls[j];
        var dx = b.x - a.x, dy = b.y - a.y;
        var d2 = dx * dx + dy * dy, minD = BALL_R * 2;
        if (d2 >= minD * minD || d2 === 0) continue;
        var d = Math.sqrt(d2);
        var nx = dx / d, ny = dy / d;
        var overlap = (minD - d) / 2;
        a.x -= nx * overlap; a.y -= ny * overlap;
        b.x += nx * overlap; b.y += ny * overlap;
        var van = a.vx * nx + a.vy * ny;
        var vbn = b.vx * nx + b.vy * ny;
        var rel = van - vbn;
        if (rel > 0) {
          var imp = rel * (1 + REST) / 2;
          a.vx -= imp * nx; a.vy -= imp * ny;
          b.vx += imp * nx; b.vy += imp * ny;
        }
      }
    }
  }

  function collideBumpers() {
    var minD = BALL_R + BUMPER_R;
    for (var i = 0; i < balls.length; i++) {
      var b = balls[i];
      for (var j = 0; j < BUMPERS.length; j++) {
        var bp = BUMPERS[j];
        if (b.team === bp.team) continue;
        var dx = b.x - bp.x, dy = b.y - bp.y;
        var d2 = dx * dx + dy * dy;
        if (d2 >= minD * minD) continue;
        var d = Math.sqrt(d2);
        var nx, ny;
        if (d < 1e-9) { nx = 1; ny = 0; d = 0; }
        else { nx = dx / d; ny = dy / d; }
        b.x = bp.x + nx * minD;
        b.y = bp.y + ny * minD;
        var vn = b.vx * nx + b.vy * ny;
        if (vn < 0) {
          b.vx -= 2 * vn * nx;
          b.vy -= 2 * vn * ny;
          var sp = Math.sqrt(b.vx * b.vx + b.vy * b.vy);
          if (sp > 1e-9) {
            var k = (sp + 400) / sp;
            b.vx *= k; b.vy *= k;
          }
          if (bp.team === "red") bumperHits.red++;
          else bumperHits.green++;
          bumperHitsEach[j]++;
          lastBumperT = t;
          var nd = bumperHits.green - bumperHits.red;
          if (nd === 0 && prevDiff !== 0) zeroReturns++;
          if (Math.abs(nd) > maxAbsDiff) maxAbsDiff = Math.abs(nd);
          prevDiff = nd;
        }
      }
    }
  }

  function physics(dt) {
    var maxSp = 0;
    for (var i = 0; i < balls.length; i++) {
      var s = Math.sqrt(balls[i].vx * balls[i].vx + balls[i].vy * balls[i].vy);
      if (s > maxSp) maxSp = s;
    }
    var n = Math.max(1, Math.min(64, Math.ceil(maxSp * dt / 4)));
    var sdt = dt / n;
    for (var k = 0; k < n; k++) {
      // 周回計測：サブステップ前後の変位を正方向接線へ射影して積算
      var prev = balls.map(function (b) { return { x: b.x, y: b.y }; });
      for (var m = 0; m < balls.length; m++) stepBall(balls[m], sdt);
      collideBalls();
      collideBumpers();
      for (var q = 0; q < balls.length; q++) {
        var b = balls[q];
        var inf = spineInfo(b.x, b.y);
        var proj = (b.x - prev[q].x) * inf.tx + (b.y - prev[q].y) * inf.ty;
        var loopLen = 2 * (2 * HALF) + 2 * Math.PI * Math.max(inf.d, 1);
        b.travel += proj / loopLen;
      }
    }
  }

  var checkpoints = { 10: null, 20: null, 30: null, 60: null, 180: null, 300: null, 600: null };
  var BTH = [60, 300, 600, 1440];
  var bumperSnap = {};
  function snapBumper(th) {
    bumperSnap[th] = { diff: bumperHits.green - bumperHits.red, red: bumperHits.red,
                       green: bumperHits.green, each: bumperHitsEach.slice() };
  }
  var t = 0;
  var allStopT = null;
  var totalFrames = Math.round(CAP / DT);

  for (var frame = 0; frame < totalFrames; frame++) {
    physics(DT);
    t += DT;
    var moving = 0;
    for (var i2 = 0; i2 < balls.length; i2++) {
      var b2 = balls[i2];
      var sp = Math.sqrt(b2.vx * b2.vx + b2.vy * b2.vy);
      if (sp > 0) { moving++; b2.lastMoveT = t; b2.wasMoving = true; }
      else {
        if (b2.firstStopT === null) b2.firstStopT = t;
        if (b2.wasMoving) { b2.finalStopZone = zoneOf(b2.x, b2.y); b2.finalStopT = t; b2.wasMoving = false; }
      }
    }
    // ===== 詳細調査：衰退局面と秒サンプル =====
    if (t <= 60 && moving < minMoving60) minMoving60 = moving;
    if (moving < 8) {
      if (firstBelow8T === null) firstBelow8T = t;
      if (!wasBelow) { belowEpisodes++; wasBelow = true; }
      belowTime += DT;
    } else if (wasBelow) { recoveries++; wasBelow = false; }
    while (nextSec <= Math.floor(t)) {
      secMoving[nextSec] = moving;
      secCumHits[nextSec] = bumperHits.red + bumperHits.green;
      nextSec++;
    }
    if (hits60 === null && t >= 60) { hits60 = bumperHits.red + bumperHits.green; valve60 = valveBounces; }
    var cpKeys = Object.keys(checkpoints);
    for (var c = 0; c < cpKeys.length; c++) {
      var cp = Number(cpKeys[c]);
      if (checkpoints[cp] === null && t >= cp) checkpoints[cp] = moving;
    }
    for (var bi2 = 0; bi2 < BTH.length; bi2++) {
      if (bumperSnap[BTH[bi2]] === undefined && t >= BTH[bi2]) snapBumper(BTH[bi2]);
    }
    if (moving === 0) { allStopT = t; break; }
  }
  BTH.forEach(function (th) { if (bumperSnap[th] === undefined) snapBumper(th); });
  // チェックポイント未到達（早期全停止）は 0
  Object.keys(checkpoints).forEach(function (k) { if (checkpoints[k] === null) checkpoints[k] = 0; });

  // ===== 詳細調査：派生系列 =====
  var totalHits = bumperHits.red + bumperHits.green;
  function cumAt(s) {
    if (s <= 0) return 0;
    var idx = Math.round(s);
    if (secCumHits[idx] !== undefined) return secCumHits[idx];
    return totalHits;
  }
  var endT = allStopT === null ? CAP : allStopT;
  var hitsMin = [];
  for (var hm = 0; hm < 24; hm++) {
    if (endT <= hm * 60 && allStopT !== null) break;
    if (allStopT === null || allStopT > hm * 60) {
      hitsMin.push(cumAt(Math.min((hm + 1) * 60, endT)) - cumAt(hm * 60));
    } else break;
  }
  var deathAlignMoving = null, deathAlignHitsMin = null;
  if (allStopT !== null) {
    var dSec = Math.round(allStopT);
    deathAlignMoving = [];
    for (var o = 0; o <= 60; o++) {
      var ix = dSec - 60 + o;
      deathAlignMoving.push(ix >= 1 && secMoving[ix] !== undefined ? secMoving[ix] : null);
    }
    deathAlignHitsMin = [];
    for (var dm = 0; dm < 10; dm++) {
      if (allStopT - 60 * (dm + 1) < 0) { deathAlignHitsMin.push(null); continue; }
      deathAlignHitsMin.push(cumAt(allStopT - 60 * dm) - cumAt(allStopT - 60 * (dm + 1)));
    }
  }
  var ballsStoppedBy60 = 0, earliestFirstStop = null;
  balls.forEach(function (b) {
    if (b.firstStopT !== null && b.firstStopT <= 60) ballsStoppedBy60++;
    if (b.firstStopT !== null && (earliestFirstStop === null || b.firstStopT < earliestFirstStop)) earliestFirstStop = b.firstStopT;
  });

  return {
    allStopT: allStopT,
    capped: allStopT === null,
    checkpoints: checkpoints,
    bumperHits: bumperHits,
    bumperSnap: bumperSnap,
    zeroReturns: zeroReturns, maxAbsDiff: maxAbsDiff,
    bumperHitsEach: bumperHitsEach,
    valveBounces: valveBounces,
    lastBumperT: lastBumperT,
    gapAfterLastBumper: (allStopT !== null && lastBumperT !== null) ? allStopT - lastBumperT : null,
    firstBelow8T: firstBelow8T,
    declineDur: (allStopT !== null && firstBelow8T !== null) ? allStopT - firstBelow8T : null,
    belowEpisodes: belowEpisodes, recoveries: recoveries, belowTime: belowTime,
    minMoving60: minMoving60, hits60: hits60, valve60: valve60,
    ballsStoppedBy60: ballsStoppedBy60, earliestFirstStop: earliestFirstStop,
    hitsMin: hitsMin, deathAlignMoving: deathAlignMoving, deathAlignHitsMin: deathAlignHitsMin,
    balls: balls.map(function (b) {
      return {
        team: b.team,
        stopZone: b.finalStopZone,
        finalStopT: b.finalStopT,
        endZone: zoneOf(b.x, b.y),
        laps: b.travel,
        lastMoveT: b.lastMoveT,
        firstStopT: b.firstStopT,
        finalSpeed: Math.sqrt(b.vx * b.vx + b.vy * b.vy)
      };
    })
  };
}

// ===== 集計（詳細調査） =====
var TRIALS = parseInt(process.argv[2] || "300", 10);
var results = [];
var t0 = Date.now();
for (var tr = 0; tr < TRIALS; tr++) {
  results.push(runTrial(mulberry32(20261215 + tr * 7919)));
}
var elapsed = ((Date.now() - t0) / 1000).toFixed(1);

function quantiles(arr) {
  var s = arr.slice().sort(function (a, b) { return a - b; });
  function q(p) { return s[Math.min(s.length - 1, Math.floor(p * s.length))]; }
  return { n: s.length, min: s[0], q1: q(0.25), med: q(0.5), q3: q(0.75), max: s[s.length - 1],
           mean: s.reduce(function (a, b) { return a + b; }, 0) / s.length };
}
function fmt(x, d) { return Number(x).toFixed(d === undefined ? 1 : d); }
function distOf(arr) { var d = {}; arr.forEach(function (v) { d[v] = (d[v] || 0) + 1; }); return d; }

var stopped = results.filter(function (r) { return !r.capped; });
var capped = results.filter(function (r) { return r.capped; });
var stopTimes = stopped.map(function (r) { return r.allStopT; });

// --- ハザード率（1分ビン） ---
var hazard = [];
for (var hb = 0; hb < 24; hb++) {
  var aliveStart = results.filter(function (r) { return r.allStopT === null || r.allStopT > hb * 60; }).length;
  var deaths = stopped.filter(function (r) { return r.allStopT > hb * 60 && r.allStopT <= (hb + 1) * 60; }).length;
  hazard.push({ min: hb, aliveStart: aliveStart, deaths: deaths,
                rate: aliveStart ? deaths / aliveStart : null });
}
// 生存曲線（分境界で生きている試行数）
var survival = [];
for (var sv = 0; sv <= 24; sv++) {
  survival.push(results.filter(function (r) { return r.allStopT === null || r.allStopT > sv * 60; }).length);
}

// --- 1. 死亡直前：最後の60秒の動球数（死亡時刻に整列） ---
var daAgg = [];
for (var o2 = 0; o2 <= 60; o2++) {
  var vals = [];
  stopped.forEach(function (r) { var v = r.deathAlignMoving[o2]; if (v !== null) vals.push(v); });
  daAgg.push(vals.length ? { mean: vals.reduce(function (a, b) { return a + b; }, 0) / vals.length,
                             med: quantiles(vals).med, n: vals.length } : null);
}
function daAt(offsetSec) { // 死亡の offsetSec 秒前の動球数分布
  var vals = [];
  stopped.forEach(function (r) { var v = r.deathAlignMoving[60 - offsetSec]; if (v !== null) vals.push(v); });
  return { q: quantiles(vals), dist: distOf(vals) };
}
var lastBallInfo = { green: 0, red: 0, zone: { green: {}, red: {} } };
stopped.forEach(function (r) {
  var last = null;
  r.balls.forEach(function (b) { if (!last || b.lastMoveT > last.lastMoveT) last = b; });
  lastBallInfo[last.team]++;
  var z = last.stopZone || last.endZone;
  lastBallInfo.zone[last.team][z] = (lastBallInfo.zone[last.team][z] || 0) + 1;
});
var gapQ = quantiles(stopped.map(function (r) { return r.gapAfterLastBumper; }).filter(function (v) { return v !== null; }));

// --- 3. エネルギー収支：分あたりバンパー発動 ---
function hitsMinAgg(subset) {
  var out = [];
  for (var m = 0; m < 24; m++) {
    var vals = [];
    subset.forEach(function (r) { if (r.hitsMin.length > m) vals.push(r.hitsMin[m]); });
    out.push(vals.length ? { mean: vals.reduce(function (a, b) { return a + b; }, 0) / vals.length,
                             med: quantiles(vals).med, n: vals.length } : null);
  }
  return out;
}
var hitsMinAll = hitsMinAgg(results);
var hitsMinCapped = hitsMinAgg(capped);
var hitsMinStopped = hitsMinAgg(stopped);
// 死亡整列：死ぬ前の各分の発動回数
var daHitsAgg = [];
for (var dm2 = 0; dm2 < 10; dm2++) {
  var vals2 = [];
  stopped.forEach(function (r) { var v = r.deathAlignHitsMin[dm2]; if (v !== null) vals2.push(v); });
  daHitsAgg.push(vals2.length ? { mean: vals2.reduce(function (a, b) { return a + b; }, 0) / vals2.length,
                                  med: quantiles(vals2).med, n: vals2.length } : null);
}
daHitsAgg.reverse(); // 並びを「死の10分前 → 1分前」に直す
var cappedHitsPerMinQ = quantiles(capped.map(function (r) {
  return (r.bumperHits.red + r.bumperHits.green) / 24;
}));

// --- 4. 早期の差（最初の60秒） ---
function earlyStats(subset) {
  function eff(r, key, totalFn) { return r[key] !== null ? r[key] : totalFn(r); }
  return {
    n: subset.length,
    hits60: quantiles(subset.map(function (r) { return eff(r, "hits60", function (x) { return x.bumperHits.red + x.bumperHits.green; }); })),
    valve60: quantiles(subset.map(function (r) { return eff(r, "valve60", function (x) { return x.valveBounces; }); })),
    moving60: quantiles(subset.map(function (r) { return r.checkpoints[60]; })),
    minMoving60: quantiles(subset.map(function (r) { return r.minMoving60; })),
    ballsStoppedBy60: quantiles(subset.map(function (r) { return r.ballsStoppedBy60; })),
    earliestFirstStop: quantiles(subset.map(function (r) { return r.earliestFirstStop; }).filter(function (v) { return v !== null; }))
  };
}
var earlyCapped = earlyStats(capped);
var earlyStopped = earlyStats(stopped);
var earlyStoppedEarly = earlyStats(stopped.filter(function (r) { return r.allStopT < 600; }));
var earlyStoppedLate = earlyStats(stopped.filter(function (r) { return r.allStopT >= 600; }));

// --- 5. 衰退局面 ---
var declineVals = stopped.map(function (r) { return r.declineDur; }).filter(function (v) { return v !== null; });
var declineQ = quantiles(declineVals);
var suddenDeaths = declineVals.filter(function (v) { return v < 1; }).length;
var declineBuckets = { "1秒未満": 0, "1-10秒": 0, "10-60秒": 0, "1-5分": 0, "5-10分": 0, "10分以上": 0 };
declineVals.forEach(function (v) {
  if (v < 1) declineBuckets["1秒未満"]++;
  else if (v < 10) declineBuckets["1-10秒"]++;
  else if (v < 60) declineBuckets["10-60秒"]++;
  else if (v < 300) declineBuckets["1-5分"]++;
  else if (v < 600) declineBuckets["5-10分"]++;
  else declineBuckets["10分以上"]++;
});
var cappedNeverBelow = capped.filter(function (r) { return r.firstBelow8T === null; }).length;
var stoppedNeverBelowUntilDeath = stopped.filter(function (r) { return r.declineDur !== null && r.declineDur < (1 / 60) * 2; }).length;
var episodesQ = quantiles(results.map(function (r) { return r.belowEpisodes; }));
var recoveriesQ = quantiles(results.map(function (r) { return r.recoveries; }));
var belowTimeStoppedQ = quantiles(stopped.map(function (r) { return r.belowTime; }));

var out = {
  trials: TRIALS, elapsedSec: elapsed,
  stoppedCount: stopped.length, cappedCount: capped.length,
  cappedPct: fmt(100 * capped.length / TRIALS, 1),
  stillAt600: results.filter(function (r) { return r.allStopT === null || r.allStopT > 600; }).length,
  stopTimeQ: stopTimes.length ? quantiles(stopTimes) : null,
  hazard: hazard, survival: survival,
  deathAlignMoving: daAgg,
  daAt60: daAt(60), daAt30: daAt(30), daAt10: daAt(10),
  lastBallInfo: lastBallInfo, gapAfterLastBumperQ: gapQ,
  hitsMinAll: hitsMinAll, hitsMinCapped: hitsMinCapped, hitsMinStopped: hitsMinStopped,
  deathAlignHitsMin: daHitsAgg, cappedHitsPerMinQ: cappedHitsPerMinQ,
  earlyCapped: earlyCapped, earlyStopped: earlyStopped,
  earlyStoppedEarly: earlyStoppedEarly, earlyStoppedLate: earlyStoppedLate,
  declineQ: declineQ, declineBuckets: declineBuckets, suddenDeaths: suddenDeaths,
  cappedNeverBelow: cappedNeverBelow, stoppedCountForDecline: declineVals.length,
  episodesQ: episodesQ, recoveriesQ: recoveriesQ, belowTimeStoppedQ: belowTimeStoppedQ
};
console.log(JSON.stringify(out, null, 1));

// 球響盤 ver.5 タスク2 発射位置計測シミュレータ
// 現行ソース（スペース index.html）の物理をそのまま抽出して Node で回す。
// 状況はタスク2の決定後（task2free）：玉は緑2・赤2の4個の組（2×2、左列緑・右列赤、隙間2px）を
// 下半分の代表点に置いて初速350px/s・全方向ランダムで発射。
// 球は標準化のため各区画中央の初期位置で静止から始める（実プレイのタスク2突入時は
// タスク1終了時の球の位置・動きを引き継ぐため、その分布とは別物である点に注意）。
// 盤面条件はタスク2のもの：島は一方向（入れるが出られない）、島中央バンパーは
// 発動停止（跳ね返りのみ）、奈落は機能停止（玉は落ちない）。
// 数えるもの：島へ入った球の数（中心が島の縁を越えた＝中心線距離38未満になった球。
// 一方向なので入った球は島内に残る）、最初の入島までの時間、色別、
// 玉・球の全部停止までの時間。
// 使い方: node this.js <out.json> [試行数] [最大秒]
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync(process.env.HOME + '/workspace/ts-spaces/qiu-xiang-pan-ver-5-toratukushi-zuo/index.html', 'utf8');
const script = html.match(/<script>([\s\S]*)<\/script>/)[1].split('// ===== 描画 =====')[0];

let seed = 1;
Math.random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };

const ctx = {
  document: { getElementById: () => ({ classList: { toggle() {}, remove() {} }, disabled: false }) },
  performance: { now: () => 0 },
  window: {},
  console, Math
};
vm.createContext(ctx);
vm.runInContext(script + `
;globalThis.__api = {
  setup(ax, ay) {
    enterTask2Place(false);   // phase=task2place、玉は組の初期位置
    resetBigBalls();          // 球は各区画中央で静止（標準化）
    placePairAt(ax, ay);      // 組を代表点へ（通路内へ収める処理込み）
    var cx = balls.reduce((a,b)=>a+b.x,0)/balls.length, cy = balls.reduce((a,b)=>a+b.y,0)/balls.length;
    confirmTask2();           // 決定＝4個の玉を初速350・全方向ランダムで発射
    return { cx: cx, cy: cy };
  },
  step(dt) { physics(dt); },
  state() {
    return {
      smallSpeeds: balls.map(b => Math.hypot(b.vx, b.vy)),
      big: BIG_BALLS.map(g => ({
        team: g.team,
        speed: Math.hypot(g.vx, g.vy),
        d: spineInfo(g.x, g.y).d
      }))
    };
  }
};`, ctx);
const api = ctx.__api;

// 配置の代表点：奈落配置計測と同じ9点（組の中心の目標位置）。
// 経路中央＝中心線距離 d=94、内寄り d=70、外寄り d=118。
const CX = 180, BOTCY = 405;
const PLACEMENTS = [
  { name: '左直線・下部（中央）',   x: CX - 94,  y: 350 },
  { name: '下曲線・左（中央）',     x: CX - 94 * Math.cos(Math.PI / 4), y: BOTCY + 94 * Math.sin(Math.PI / 4) },
  { name: '下曲線・中央（中央）',   x: CX, y: BOTCY + 94 },
  { name: '下曲線・右（中央）',     x: CX + 94 * Math.cos(Math.PI / 4), y: BOTCY + 94 * Math.sin(Math.PI / 4) },
  { name: '右直線・下部（中央）',   x: CX + 94,  y: 350 },
  { name: '下曲線・中央（内寄り）', x: CX, y: BOTCY + 70 },
  { name: '下曲線・中央（外寄り）', x: CX, y: BOTCY + 118 },
  { name: '左直線・下部（外寄り）', x: CX - 118, y: 350 },
  { name: '右直線・下部（内寄り）', x: CX + 70,  y: 350 }
];

const TRIALS = process.argv[3] ? parseInt(process.argv[3]) : 100;
const MAX_T = process.argv[4] ? parseFloat(process.argv[4]) : 180;
const DT = 1 / 60;
const R_IN = 38; // 島の縁（中心線距離）

function trial(p, idx) {
  seed = (20261215 + idx * 7919) >>> 0; // 試行番号で共通シード（配置間で同じ発射方向）
  const placed = api.setup(p.x, p.y);
  let t = 0;
  const enteredAt = [null, null, null, null]; // 球ごとの入島時刻
  let endReason = 'time';
  while (t < MAX_T) {
    api.step(DT);
    t += DT;
    const s = api.state();
    for (let i = 0; i < 4; i++) {
      if (enteredAt[i] === null && s.big[i].d < R_IN) enteredAt[i] = t;
    }
    if (Math.round(t / DT) % 30 === 0) {
      if (s.smallSpeeds.every(v => v === 0) && s.big.every(g => g.speed === 0)) {
        endReason = 'allStopped';
        break;
      }
    }
  }
  const times = enteredAt.filter(v => v !== null).sort((a, b) => a - b);
  const s = api.state();
  return {
    placedX: +placed.cx.toFixed(1), placedY: +placed.cy.toFixed(1),
    entered: times.length,
    enteredGreen: enteredAt.filter((v, i) => v !== null && s.big[i].team === 'green').length,
    enteredRed: enteredAt.filter((v, i) => v !== null && s.big[i].team === 'red').length,
    firstEnter: times.length ? +times[0].toFixed(2) : null,
    secondEnter: times.length > 1 ? +times[1].toFixed(2) : null,
    enterTimes: times.map(v => +v.toFixed(2)),
    enteredByBall: enteredAt.map(v => v !== null ? 1 : 0),
    endT: +t.toFixed(2), endReason
  };
}

const out = [];
for (const p of PLACEMENTS) {
  const rows = [];
  for (let i = 0; i < TRIALS; i++) rows.push(trial(p, i));
  out.push({ name: p.name, x: +p.x.toFixed(1), y: +p.y.toFixed(1), rows });
  const mean = rows.reduce((a, r) => a + r.entered, 0) / TRIALS;
  const any = rows.filter(r => r.entered >= 1).length;
  console.log(p.name, 'mean entered =', mean.toFixed(2), 'any =', any + '/' + TRIALS,
    'placed =', rows[0].placedX + ',' + rows[0].placedY);
}
fs.writeFileSync(process.argv[2], JSON.stringify(out));
console.log('done');

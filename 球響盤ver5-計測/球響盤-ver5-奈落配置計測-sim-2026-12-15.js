// 球響盤 ver.5 奈落配置計測シミュレータ
// 現行ソース（スペース index.html）の物理をそのまま抽出して Node で回す。
// 状況はタスク1の走行（phase="free"、決定＝開始と同じ初期化で玉発射、奈落有効）。
// 使い方: node this.js <out.json>
// 各配置100試行。試行番号ごとに乱数シードを共通化し（配置間で同じ初期発射を使う）、
// 配置間の比較ノイズを抑える。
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
    abyss.placed = true; abyss.x = ax; abyss.y = ay;
    phase = "place";
    confirmPlacement(); // 決定＝開始と同じ初期化（玉発射・球は初期位置）＋奈落有効で free へ
  },
  step(dt) { physics(dt); },
  state() {
    return {
      teams: balls.map(b => b.team),
      speeds: balls.map(b => Math.hypot(b.vx, b.vy)),
      bigSpeeds: BIG_BALLS.map(g => Math.hypot(g.vx, g.vy))
    };
  },
  phaseFn() { return phase; }
};`, ctx);
const api = ctx.__api;

// 配置の代表点：下半分の通路内。経路中央＝中心線距離 d=94（通路中央）。
// 内寄り d=70（インコースのレーン）、外寄り d=118（アウトコースのレーン）。
const CX = 180, BOTCY = 405; // 下曲線の中心（中心線下端点）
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

const TRIALS = 100;
const MAX_T = 120;
const DT = 1 / 60;

function trial(p, idx) {
  seed = (20261215 + idx * 7919) >>> 0; // 試行番号で共通シード（配置間で同じ発射条件）
  api.setup(p.x, p.y);
  let t = 0;
  let prev = api.state();
  let falls = 0, fallsRed = 0, fallsGreen = 0, firstFall = null;
  let endReason = 'time';
  while (t < MAX_T) {
    api.step(DT);
    t += DT;
    const s = api.state();
    if (s.teams.length < prev.teams.length) {
      // 落ちた玉の色を、残った玉の色構成の差分で数える
      const cnt = (arr, tm) => arr.filter(v => v === tm).length;
      const dRed = cnt(prev.teams, 'red') - cnt(s.teams, 'red');
      const dGreen = cnt(prev.teams, 'green') - cnt(s.teams, 'green');
      falls += dRed + dGreen; fallsRed += dRed; fallsGreen += dGreen;
      if (firstFall === null) firstFall = t;
    }
    prev = s;
    if (s.teams.length === 0) { endReason = 'allFell'; break; }
    if (Math.round(t / DT) % 60 === 0) {
      if (s.speeds.every(v => v === 0) && s.bigSpeeds.every(v => v === 0)) { endReason = 'allStopped'; break; }
    }
  }
  return { falls, fallsRed, fallsGreen, firstFall: firstFall === null ? null : +firstFall.toFixed(2), endT: +t.toFixed(2), endReason };
}

// 引数: node this.js <out.json> [開始配置index] [終了配置index(exclusive)]
const from = process.argv[3] ? parseInt(process.argv[3]) : 0;
const to = process.argv[4] ? parseInt(process.argv[4]) : PLACEMENTS.length;
const out = [];
for (const p of PLACEMENTS.slice(from, to)) {
  const rows = [];
  for (let i = 0; i < TRIALS; i++) rows.push(trial(p, i));
  out.push({ name: p.name, x: +p.x.toFixed(1), y: +p.y.toFixed(1), rows });
  const mean = rows.reduce((a, r) => a + r.falls, 0) / TRIALS;
  console.log(p.name, 'mean falls =', mean.toFixed(2));
}
fs.writeFileSync(process.argv[2], JSON.stringify(out));
console.log('done');

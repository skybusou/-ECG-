// CPU ポリシー集。
// baselineCpu は現行スペースの cpuChoose をそのまま移植したもの (挙動を変えない)。
'use strict';
const E = require('./engine.js');
const { aliveBalls, anyPlaceable, effectiveEdgesFor, CX, CY } = E;

// ---------- 現行 CPU (cpuChoose の移植) ----------
function baselineCpu(st, color, rng) {
  const mine = aliveBalls(st, color);
  const foes = aliveBalls(st, color === 'green' ? 'red' : 'green');
  let best = null;
  for (const b of mine) {
    const abyssDist = Math.hypot(b.x - CX, b.y - CY) - E.abyssR(st);
    let nearFoe = 1e9;
    for (const f of foes) nearFoe = Math.min(nearFoe, Math.hypot(b.x - f.x, b.y - f.y));
    let base = 0;
    if (abyssDist < 70) base -= (70 - abyssDist) * 0.6;
    base += Math.max(0, 150 - nearFoe) * 0.35;
    if (b.type === 'strong') base += 12;
    if (b.type === 'defense') base += 6;
    if (b.type === 'swap') base += 8; // 旧転重時代のスペース cpuCandidates の値を継続 (追補9、新転重でも同値の仮定。奈落にはボーナス無し)
    if (b.type === 'combo') {
      // 現行スペースのヒューリスティック: 内円の壁は、壁が立つ時点で
      // 内円の中にいる敵球が多いほど価値が高い (+4, 敵球1個ごとに +9)
      base += 4;
      for (const f of foes) {
        if (Math.hypot(f.x - CX, f.y - CY) < E.innerR()) base += 9;
      }
    }
    if (st.wallLeft[color] <= 0 || !anyPlaceable(st, b)) {
      if (!best || base > best.score) best = { ball: b, dir: -1, score: base };
      continue;
    }
    for (let d = 0; d < 8; d++) {
      const eff = effectiveEdgesFor(st, b, d);
      let placeable = 0, shield = 0;
      for (const e of eff) {
        if (e.blocked) continue;
        placeable++;
        const mxp = (e.x1 + e.x2) / 2 - b.x;
        const myp = (e.y1 + e.y2) / 2 - b.y;
        const ml = Math.hypot(mxp, myp) || 1;
        const tl = Math.hypot(CX - b.x, CY - b.y) || 1;
        const dot = (mxp / ml) * ((CX - b.x) / tl) + (myp / ml) * ((CY - b.y) / tl);
        shield += Math.max(0, dot);
      }
      if (!placeable) continue;
      const score = base + placeable * 30 + shield * 18;
      if (!best || score > best.score) best = { ball: b, dir: d, score };
    }
  }
  return best;
}

// 合法手の列挙 (現行 CPU が実際に選びうる集合と同じ):
// 壁が残っていて置ける球は「置ける向き」のみ、そうでない球は dir=-1 のみ。
function legalMoves(st, color) {
  const out = [];
  for (const b of aliveBalls(st, color)) {
    if (st.wallLeft[color] <= 0 || !anyPlaceable(st, b)) {
      out.push({ ball: b, dir: -1 });
      continue;
    }
    for (let d = 0; d < 8; d++) {
      const eff = effectiveEdgesFor(st, b, d);
      let placeable = 0;
      for (const e of eff) if (!e.blocked) placeable++;
      if (placeable > 0) out.push({ ball: b, dir: d });
    }
  }
  return out;
}

module.exports = { baselineCpu, legalMoves };

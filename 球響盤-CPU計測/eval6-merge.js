// eval6.js のチャンクJSONを合算して追補6の表を出す。
// 使い方: node eval6-merge.js [eval6-out]
'use strict';
const fs = require('fs');
const path = require('path');
const dir = process.argv[2] || 'eval6-out';
const files = fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort();
const chunks = files.map(f => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')));

function addInto(dst, src) {
  for (const k of Object.keys(src)) {
    if (typeof src[k] === 'number') dst[k] = (dst[k] || 0) + src[k];
    else if (src[k] && typeof src[k] === 'object') { dst[k] = dst[k] || {}; addInto(dst[k], src[k]); }
  }
  return dst;
}
const byPairing = {};
const pooledModes = {};
for (const c of chunks) {
  byPairing[c.pairing] = byPairing[c.pairing] || { sets: {}, total: null };
  const setKey = String(c.seedBase);
  byPairing[c.pairing].sets[setKey] = addInto(byPairing[c.pairing].sets[setKey] || {}, c);
  byPairing[c.pairing].total = addInto(byPairing[c.pairing].total || {}, c);
  for (const m of ['trap', 'both', 'none']) {
    if (c.modes[m].turns > 0) pooledModes[m] = addInto(pooledModes[m] || {}, c.modes[m]);
  }
}
const pct = (a, b) => b ? (a / b * 100).toFixed(1) + '%' : '-';
const rate = (a, b) => b ? (a / b).toFixed(3) : '-';
// 二項の標準誤差 (pt) と 50% からの z
function sePt(p, n) { return Math.sqrt(p * (1 - p) / n) * 100; }

console.log(`chunks=${files.length}`);
for (const pairing of ['trap-both', 'trap-none', 'both-none']) {
  const bp = byPairing[pairing];
  if (!bp) continue;
  const [focal, other] = pairing.split('-');
  console.log(`\n== ${pairing} (focal=${focal} vs ${other}) ==`);
  for (const setKey of Object.keys(bp.sets).sort()) {
    const s = bp.sets[setKey];
    const played = s.focalWins + s.otherWins;
    console.log(`  set ${setKey}: focal ${s.focalWins}/${played} = ${pct(s.focalWins, played)} stuck=${s.stuck}`);
  }
  const t = bp.total;
  const played = t.focalWins + t.otherWins;
  const p = t.focalWins / played;
  console.log(`  TOTAL: focal ${t.focalWins}/${played} = ${pct(t.focalWins, played)} (SE ${sePt(p, played).toFixed(1)}pt, z vs 50% = ${((p - 0.5) / Math.sqrt(0.25 / played)).toFixed(2)}) stuck=${t.stuck} 平均ターン ${(t.turnsSum / played).toFixed(1)}`);
  console.log(`  focal先手 ${t.focalFirstWins}/${t.focalFirstN} = ${pct(t.focalFirstWins, t.focalFirstN)}, 後手 ${t.focalSecondWins}/${t.focalSecondN} = ${pct(t.focalSecondWins, t.focalSecondN)}`);
  for (const m of [focal, other]) {
    const ms = t.modes[m];
    console.log(`  [${m}] 手番 ${ms.turns}, 連打選択 ${ms.comboPlays} (${pct(ms.comboPlays, ms.turns)} of 手番, ${pct(ms.comboPlays, ms.comboAliveTurns)} of 連打生存手番), 強化連打 ${ms.comboEnhancedPlays}`);
    console.log(`       反射 合計 ${ms.reflOwnTurn + ms.reflFoeTurn} (自分の出番 ${ms.reflOwnTurn} / 相手の出番 ${ms.reflFoeTurn}), 壁1回あたり ${rate(ms.reflOwnTurn + ms.reflFoeTurn, ms.comboPlays)} (内訳 ${rate(ms.reflOwnTurn, ms.comboPlays)} / ${rate(ms.reflFoeTurn, ms.comboPlays)})`);
    console.log(`       壁帰属落下 厳密 ${ms.fallsStrict} / 緩い ${ms.fallsActive}, 自軍落下総数 ${ms.fallenTotal} (${rate(ms.fallenTotal, played)}/局)`);
  }
}

console.log('\n== 壁の形別プール (全対決合算。trap/both/none はそれぞれ2対決に登場) ==');
for (const m of ['trap', 'both', 'none']) {
  const ms = pooledModes[m];
  if (!ms) continue;
  console.log(`\n[${m}] 手番 ${ms.turns}, 連打生存手番 ${ms.comboAliveTurns}, 連打選択 ${ms.comboPlays} = ${pct(ms.comboPlays, ms.turns)} of 手番 / ${pct(ms.comboPlays, ms.comboAliveTurns)} of 連打生存手番, 強化連打 ${ms.comboEnhancedPlays} (${pct(ms.comboEnhancedPlays, ms.comboPlays)})`);
  console.log(`  反射 合計 ${ms.reflOwnTurn + ms.reflFoeTurn}, 壁1回あたり ${rate(ms.reflOwnTurn + ms.reflFoeTurn, ms.comboPlays)} (自分の出番 ${rate(ms.reflOwnTurn, ms.comboPlays)} / 相手の出番 ${rate(ms.reflFoeTurn, ms.comboPlays)}; 相手出番の割合 ${pct(ms.reflFoeTurn, ms.reflOwnTurn + ms.reflFoeTurn)})`);
  console.log(`  壁帰属落下 厳密 ${ms.fallsStrict} (${rate(ms.fallsStrict, ms.comboPlays)}/回) / 緩い ${ms.fallsActive}`);
  console.log('  連打選択率 (内円内敵球数別, 連打生存手番が分母):');
  for (const b of ['0', '1', '2', '3+']) {
    const s = ms.selByInside[b];
    console.log(`    敵${b}個: ${s.chosen}/${s.turns} = ${pct(s.chosen, s.turns)}`);
  }
  const inside = { turns: 0, chosen: 0 };
  for (const b of ['1', '2', '3+']) { inside.turns += ms.selByInside[b].turns; inside.chosen += ms.selByInside[b].chosen; }
  console.log(`    敵1個以上: ${inside.chosen}/${inside.turns} = ${pct(inside.chosen, inside.turns)}`);
  console.log('  タイミング別 (打った時点の内円内敵球数別, 窓=打った出番+次の相手の出番):');
  const tot = {};
  for (const b of ['0', '1', '2', '3+']) {
    const tm = ms.timing[b];
    addInto(tot, tm);
    console.log(`    敵${b}個: ${tm.plays}回, 敵落 ${tm.foeFallsWindow} (${rate(tm.foeFallsWindow, tm.plays)}/回; 自出番 ${rate(tm.foeFallsOwnTurn, tm.plays)} + 相手出番 ${rate(tm.foeFallsNextTurn, tm.plays)}), 自落 ${tm.ownFallsWindow} (${rate(tm.ownFallsWindow, tm.plays)}/回), 差(敵-自) ${rate(tm.foeFallsWindow - tm.ownFallsWindow, tm.plays)}/回, 反射 ${rate(tm.reflOwnTurn + tm.reflFoeTurn, tm.plays)}/回 (自 ${rate(tm.reflOwnTurn, tm.plays)} / 相手 ${rate(tm.reflFoeTurn, tm.plays)}), 壁帰属厳密 ${tm.fallsStrict}`);
  }
  // 敵0個 vs 1個以上
  const z = ms.timing['0'];
  const nz = {};
  for (const b of ['1', '2', '3+']) addInto(nz, ms.timing[b]);
  console.log(`    敵0個: ${z.plays}回 敵落率 ${rate(z.foeFallsWindow, z.plays)}/回 自落率 ${rate(z.ownFallsWindow, z.plays)}/回 差 ${rate(z.foeFallsWindow - z.ownFallsWindow, z.plays)}`);
  console.log(`    敵1個以上: ${nz.plays}回 敵落率 ${rate(nz.foeFallsWindow, nz.plays)}/回 自落率 ${rate(nz.ownFallsWindow, nz.plays)}/回 差 ${rate(nz.foeFallsWindow - nz.ownFallsWindow, nz.plays)}`);
  console.log(`    合計: ${tot.plays}回 敵落率 ${rate(tot.foeFallsWindow, tot.plays)}/回 自落率 ${rate(tot.ownFallsWindow, tot.plays)}/回 差 ${rate(tot.foeFallsWindow - tot.ownFallsWindow, tot.plays)}, 窓が途中で終わった ${tot.endedOnOwnTurn}回`);
}

const { baselineCpu } = require('./policies.js');
const { playGame } = require('./runner.js');
const t0 = Date.now();
let g = 0, r = 0, stuck = 0, turns = 0, n = 20;
for (let i = 0; i < n; i++) {
  const res = playGame({ green: baselineCpu, red: baselineCpu }, { seed: 1000 + i, ballTypes: 3, firstSide: i % 2 ? 'red' : 'green' });
  if (res.stuck) { stuck++; console.log('STUCK game', i); continue; }
  if (res.winner === 'green') g++; else if (res.winner === 'red') r++;
  turns += res.turns;
}
console.log(`games=${n} green=${g} red=${r} stuck=${stuck} avgTurns=${(turns / n).toFixed(1)} time=${((Date.now() - t0) / 1000).toFixed(1)}s`);

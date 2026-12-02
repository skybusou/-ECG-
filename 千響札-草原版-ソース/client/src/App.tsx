import { memo, useEffect, useRef } from "react";
import { ENGINE_CODE } from "./engineCode";
import { GAME_MARKUP } from "./gameMarkup";
import { LOGO_ASSETS } from "./logoAssets";
import matOppField from "./assets/mat-opp-field.webp";
import matMyField from "./assets/mat-my-field.webp";
import matBand from "./assets/mat-band.webp";
import grassMat from "./assets/grass-mat.webp";
import bgmOpening from "./assets/bgm-opening.mp3";
import bgmBattle5 from "./assets/bgm-battle-5.mp3";
import bgmBattle6 from "./assets/bgm-battle-6.mp3";
import bgmBattle7 from "./assets/bgm-battle-7.mp3";
import bgmTensionOpp from "./assets/bgm-tension-opp.mp3";
import bgmTensionSelf from "./assets/bgm-tension-self.mp3";
import bgmEnding from "./assets/bgm-ending.mp3";
import "./game.css";

// The engine references the symbol/logo images by their static-edition
// relative paths ("assets/<name>.webp"); rewrite each path to the
// imported (owned) asset URL before injection. LOGO_ASSETS is the logo
// table: it is regenerated from client/src/assets/ on every build (see
// client/build.mjs), so it holds exactly the logo files that exist.
// A logo that has not been added yet is simply absent from the table —
// its path stays unrewritten, the build does not fail, and the card
// falls back to a text-only face at runtime (see installLogoFallback).
// Dropping the logo file into client/src/assets/ and rebuilding
// restores the exact same display as with a full set.
// BGM audio files (the user's 7 CC0 tracks): the engine addresses
// them by the same static-edition relative paths, rewritten here to
// the imported (owned) asset URLs exactly like the logos.
const BGM_ASSETS: Record<string, string> = {
  "assets/bgm-opening.mp3": bgmOpening,
  "assets/bgm-battle-5.mp3": bgmBattle5,
  "assets/bgm-battle-6.mp3": bgmBattle6,
  "assets/bgm-battle-7.mp3": bgmBattle7,
  "assets/bgm-tension-opp.mp3": bgmTensionOpp,
  "assets/bgm-tension-self.mp3": bgmTensionSelf,
  "assets/bgm-ending.mp3": bgmEnding,
};

function buildEngineCode(): string {
  let code = ENGINE_CODE;
  for (const [path, url] of Object.entries(LOGO_ASSETS)) {
    code = code.split(path).join(url);
  }
  for (const [path, url] of Object.entries(BGM_ASSETS)) {
    code = code.split(path).join(url);
  }
  return code;
}

// Text-only fallback for a missing logo. Logo images are decoration
// only — every judgement runs on card codes and text — so when an
// <img> fails to load (its logo file was never added), hide the failed
// image; when every image in a face's art area has failed, hide the
// art area itself, leaving the card's name (its nickname) as a
// text-only face while the match continues untouched. Installed once,
// before the engine is injected, and scoped to this artifact's root so
// it can never hide an image anywhere else.
let logoFallbackInstalled = false;
function installLogoFallback(root: HTMLElement) {
  if (logoFallbackInstalled) return;
  logoFallbackInstalled = true;
  root.addEventListener(
    "error",
    (ev) => {
      const el = ev.target;
      if (!(el instanceof HTMLImageElement)) return;
      el.classList.add("logo-missing");
      const art = el.closest(".fc-art, .kama-art");
      if (art && art.querySelectorAll("img:not(.logo-missing)").length === 0) {
        art.classList.add("logo-missing");
      }
    },
    true,
  );
}

// Field facilities （武器庫・木材の壁・手押し砲台）: the buildings are
// drawn directly into the mat paintings (see GameShell), so the
// three pocket hosts (.buff-pocket[data-pocket]) are transparent
// frames over the mat — the shell generates no artwork for them.
// The hosts themselves, their data-pocket colors, and the engine's
// habit of rendering pocket-classified faces into them are exactly
// as in the base edition; only the pocket's drawn look is gone.

// Facility effects for the count-drawn representations. Shields are
// shown at each field's wooden wall (the white pocket) and 《対策》 at
// its hand-pushed cannon (the black pocket): the shield bundle faces
// and the 《対策》 faces themselves are never drawn (game.css hides
// every card element on them; they remain only as the engine's tap
// targets). This shell-side watcher remembers, per side, the shield
// total the engine prints next to the HP (#my-shields / #opp-shields)
// and the 《対策》 group size (from the face's data-card-ids). When a
// count changes to a non-zero value it plays that facility's
// animation — on the wall, a hammer strikes, a worker comes out,
// works, and walks off to the right; at the cannon, a soldier loads
// and walks off to the right (the same flow and grammar for both) —
// by toggling .wall-play / .ctr-play on the pocket (game.css
// animates), and it keeps the facility's ×N chip (.fac-count) at the
// current count: for both facilities the chip starts appearing
// 0.5s into the person's sideways walk and stays until the count
// reaches zero. The effect elements are injected into the pockets
// once; the engine only ever replaces the .fcard faces inside a
// pocket, never its other children, so they persist.
// 《腐蝕》 is carried by the same watcher: while corrode cards sit
// on a side's field (the engine moves a played 《腐蝕》 to the
// opponent's field, so the side is simply wherever its faces are),
// poison mushrooms grow beside that side's cannon — below it on
// the opponent's side, above it on the player's own side (the
// user's ruling, revised 2026-12-01: own side goes above) — as a
// shell-injected patch
// (.fac-shrooms) in the region directly under (own side: over)
// the cannon body:
// an area the cannon's width and a little over twice its height
// holding a fixed bed of 46 mushrooms with a single 「腐蝕」 at
// its centre (the user's refined form, 2026-12-01), with its own
// ×N chip (.fac-shroom-chip, the
// facility chip's style) carrying the corrode count. The patch's
// data-n is a presence flag (1 while any corrode sits there);
// a count change plays the cannon's shared outline glow
// (.fac-glow) plus a sprout (.shroom-play). The 《腐蝕》
// faces themselves are never drawn (game.css); they remain only
// as the engine's tap targets, like the shields and 《対策》.
// The same watcher also carries the classified transcendent
// residents (the 22 pocket-classified transcendent types): their
// faces are not drawn as cards (game.css), so per side it counts
// the resident cards in each pocket system from the faces'
// data-card-ids, keeps the armory's ×N chip at the red resident
// count and the cannon's chip at 《対策》 + black residents, and
// plays the shared outline glow (.fac-glow) on a pocket whose
// resident count changed. The wall's chip stays the shield total
// (hammer/smoke remain shield-only, as decided).
// Display-layer only: it reads attributes and text the engine
// already writes and adds classes and chip text the engine never
// reads.
let facilityFxInstalled = false;
function installFacilityFx(root: HTMLElement) {
  if (facilityFxInstalled) return;
  facilityFxInstalled = true;
  type Side = "my" | "opp";
  type SideFx = {
    shields: number | null;
    counter: number | null;
    corrode: number | null;
    redRes: number | null;
    blackRes: number | null;
    whiteRes: number | null;
    wallTimer: number | undefined;
    ctrTimer: number | undefined;
    shroomTimer: number | undefined;
  };
  const sides: Record<Side, SideFx> = {
    my: {
      shields: null, counter: null, corrode: null, redRes: null, blackRes: null,
      whiteRes: null, wallTimer: undefined, ctrTimer: undefined,
      shroomTimer: undefined,
    },
    opp: {
      shields: null, counter: null, corrode: null, redRes: null, blackRes: null,
      whiteRes: null, wallTimer: undefined, ctrTimer: undefined,
      shroomTimer: undefined,
    },
  };
  // Classified transcendent residents per pocket color (the 22
  // types whose representation is their facility system: black =
  // hand-pushed cannon, red = armory, white = wooden wall). Their
  // faces are not drawn as cards (game.css); the facility's ×N
  // chip and outline glow carry their presence, per the shared
  // rule that count changes are shown as ×N plus a glow.
  const RESIDENT_TYPES: Record<string, string[]> = {
    red: ["AAT", "ATT", "ATS", "TTR", "TKS"],
    black: ["DKS", "DDR", "DRR", "KRR", "SSR"],
    white: [
      "AAD", "ADS", "ADD", "TTD", "TDK", "TDS",
      "DDK", "DKK", "DKR", "DSR", "KKS", "KKR",
    ],
  };
  const glowTimers = new Map<HTMLElement, number>();
  const playGlow = (pocketEl: HTMLElement) => {
    pocketEl.classList.remove("fac-glow");
    void pocketEl.offsetWidth;
    pocketEl.classList.add("fac-glow");
    const prev = glowTimers.get(pocketEl);
    if (prev !== undefined) window.clearTimeout(prev);
    glowTimers.set(
      pocketEl,
      window.setTimeout(() => pocketEl.classList.remove("fac-glow"), 1500),
    );
  };
  let primed = false;
  let scheduled = false;

  const pocket = (side: Side, color: string) =>
    root.querySelector<HTMLElement>(
      `#${side}-field .buff-pocket[data-pocket="${color}"]`,
    );

  const ensureFxElements = () => {
    root.querySelectorAll<HTMLElement>(".buff-pocket").forEach((p) => {
      if (p.dataset.fxReady === "1") return;
      p.dataset.fxReady = "1";
      if (p.dataset.pocket === "white") {
        const hammer = document.createElement("span");
        hammer.className = "fac-hammer";
        hammer.setAttribute("aria-hidden", "true");
        const smoke = document.createElement("span");
        smoke.className = "fac-smoke";
        smoke.setAttribute("aria-hidden", "true");
        const worker = document.createElement("span");
        worker.className = "fac-worker";
        worker.setAttribute("aria-hidden", "true");
        const workerBody = document.createElement("span");
        workerBody.className = "fac-worker-body";
        worker.appendChild(workerBody);
        p.append(hammer, smoke, worker);
      }
      if (p.dataset.pocket === "black") {
        const soldier = document.createElement("span");
        soldier.className = "fac-soldier";
        soldier.setAttribute("aria-hidden", "true");
        const body = document.createElement("span");
        body.className = "fac-soldier-body";
        soldier.appendChild(body);
        p.appendChild(soldier);
        const shrooms = document.createElement("span");
        shrooms.className = "fac-shrooms";
        shrooms.dataset.n = "0";
        shrooms.setAttribute("aria-hidden", "true");
        // The bed's fixed form (the user's refined ruling): a
        // single 「腐蝕」 at the patch's centre, and 46 mushrooms
        // growing around it in four staggered rows. Positions
        // are percentages of the patch; game.css draws each
        // mushroom.
        const word = document.createElement("span");
        word.className = "shroom-word sw-center";
        word.textContent = "腐蝕";
        shrooms.appendChild(word);
        const SHROOM_SPOTS: Array<[number, number, number]> = [
          [13, 7, 0.78], [21, 5, 0.84], [29, 8, 0.76], [37, 4, 0.86],
          [45, 7, 0.8], [53, 5, 0.88], [61, 8, 0.77], [69, 4, 0.85],
          [77, 7, 0.79], [85, 5, 0.83], [91, 8, 0.75],
          [10, 24, 0.92], [18, 27, 1.0], [26, 23, 0.9], [34, 26, 1.02],
          [42, 24, 0.94], [50, 27, 0.98], [58, 23, 1.04], [66, 26, 0.91],
          [74, 24, 0.97], [82, 27, 0.93], [90, 23, 1.01],
          [12, 55, 1.0], [20, 58, 0.94], [28, 54, 1.06], [36, 57, 0.97],
          [64, 54, 1.03], [72, 58, 0.95], [80, 55, 1.05], [88, 57, 0.99],
          [10, 76, 1.05], [18, 80, 0.95], [26, 75, 1.12], [34, 81, 0.98],
          [42, 76, 1.08], [50, 80, 1.0], [58, 75, 1.14], [66, 81, 0.96],
          [74, 76, 1.06], [82, 80, 1.0], [90, 75, 1.1],
          [14, 38, 0.88], [86, 38, 0.9], [22, 66, 1.02], [78, 66, 1.0],
          [50, 88, 1.07],
        ];
        SHROOM_SPOTS.forEach(([x, y, s]) => {
          const one = document.createElement("span");
          one.className = "shroom-one";
          one.style.left = `${x}%`;
          one.style.top = `${y}%`;
          one.style.transform = `translateX(-50%) scale(${s})`;
          shrooms.appendChild(one);
        });
        const shroomChip = document.createElement("span");
        shroomChip.className = "fac-shroom-chip";
        shroomChip.setAttribute("aria-hidden", "true");
        p.append(shrooms, shroomChip);
      }
      if (
        p.dataset.pocket === "white" ||
        p.dataset.pocket === "black" ||
        p.dataset.pocket === "red"
      ) {
        const count = document.createElement("span");
        count.className = "fac-count";
        count.setAttribute("aria-hidden", "true");
        p.appendChild(count);
      }
    });
  };

  const setChip = (pocketEl: HTMLElement | null, n: number) => {
    if (!pocketEl) return;
    const chip = pocketEl.querySelector<HTMLElement>(".fac-count");
    if (!chip) return;
    const label = n > 0 ? `×${n}` : "";
    if (chip.textContent !== label) chip.textContent = label;
  };

  const play = (side: Side, kind: "wall" | "ctr", pocketEl: HTMLElement, ms: number) => {
    const fx = sides[side];
    const cls = kind === "wall" ? "wall-play" : "ctr-play";
    const key = kind === "wall" ? "wallTimer" : "ctrTimer";
    pocketEl.classList.remove(cls);
    void pocketEl.offsetWidth;
    pocketEl.classList.add(cls);
    window.clearTimeout(fx[key]);
    fx[key] = window.setTimeout(() => pocketEl.classList.remove(cls), ms);
  };

  const scan = () => {
    scheduled = false;
    ensureFxElements();
    (["my", "opp"] as const).forEach((side) => {
      const fx = sides[side];
      const shieldEl = root.querySelector(`#${side}-shields`);
      const shields = shieldEl ? Number(shieldEl.textContent) || 0 : 0;
      const wall = pocket(side, "white");
      if (wall) {
        setChip(wall, shields);
        if (primed && fx.shields !== null && shields !== fx.shields && shields > 0) {
          play(side, "wall", wall, 5600);
        }
      }
      fx.shields = shields;
      let counter = 0;
      root
        .querySelectorAll<HTMLElement>(
          `#${side}-cards .fcard.t-S, #${side}-field .buff-pocket .fcard.t-S`,
        )
        .forEach((el) => {
          const ids = el.getAttribute("data-card-ids");
          counter += ids ? ids.split(",").length : 1;
        });
      const cannon = pocket(side, "black");
      if (cannon) {
        if (primed && fx.counter !== null && counter !== fx.counter && counter > 0) {
          play(side, "ctr", cannon, 5600);
        }
      }
      fx.counter = counter;
      // 《腐蝕》: count this side's corrode cards from their faces
      // (grouped faces carry all member ids in data-card-ids). The
      // mushrooms below this side's cannon follow the count, and a
      // change plays the cannon's outline glow plus a sprout.
      let corrode = 0;
      root
        .querySelectorAll<HTMLElement>(
          `#${side}-cards .fcard.t-R, #${side}-field .buff-pocket .fcard.t-R`,
        )
        .forEach((el) => {
          const ids = el.getAttribute("data-card-ids");
          corrode += ids ? ids.split(",").length : 1;
        });
      if (cannon) {
        const shrooms = cannon.querySelector<HTMLElement>(".fac-shrooms");
        if (shrooms) {
          // Presence flag only: the bed's form is fixed (46
          // mushrooms around a single central 「腐蝕」); the
          // count itself is carried by the chip below.
          const n = corrode > 0 ? "1" : "0";
          if (shrooms.dataset.n !== n) shrooms.dataset.n = n;
        }
        const shroomChip =
          cannon.querySelector<HTMLElement>(".fac-shroom-chip");
        if (shroomChip) {
          const label = corrode > 0 ? `×${corrode}` : "";
          if (shroomChip.textContent !== label) shroomChip.textContent = label;
        }
        if (primed && fx.corrode !== null && corrode !== fx.corrode) {
          playGlow(cannon);
          cannon.classList.remove("shroom-play");
          void cannon.offsetWidth;
          cannon.classList.add("shroom-play");
          window.clearTimeout(fx.shroomTimer);
          fx.shroomTimer = window.setTimeout(
            () => cannon.classList.remove("shroom-play"),
            1600,
          );
        }
      }
      fx.corrode = corrode;
      // Classified transcendent residents: count the cards whose
      // faces sit in each pocket system (grouped faces carry all
      // member ids in data-card-ids). Shield-bundle faces in the
      // white system are the shield total's business, not residents.
      const residentCount = (color: string) => {
        const types = RESIDENT_TYPES[color] ?? [];
        let n = 0;
        types.forEach((t) => {
          root
            .querySelectorAll<HTMLElement>(
              `#${side}-cards .fcard.t-${t}, #${side}-field .buff-pocket .fcard.t-${t}`,
            )
            .forEach((el) => {
              if (el.classList.contains("shield-bundle")) return;
              const ids = el.getAttribute("data-card-ids");
              n += ids ? ids.split(",").length : 1;
            });
        });
        return n;
      };
      const redRes = residentCount("red");
      const blackRes = residentCount("black");
      const whiteRes = residentCount("white");
      const armory = pocket(side, "red");
      if (armory) {
        setChip(armory, redRes);
        if (primed && fx.redRes !== null && redRes !== fx.redRes) {
          playGlow(armory);
        }
      }
      fx.redRes = redRes;
      if (cannon) {
        // The cannon's chip counts everything waiting in its
        // system: the 《対策》 group plus the black residents.
        setChip(cannon, counter + blackRes);
        if (primed && fx.blackRes !== null && blackRes !== fx.blackRes) {
          playGlow(cannon);
        }
      }
      fx.blackRes = blackRes;
      if (wall) {
        if (primed && fx.whiteRes !== null && whiteRes !== fx.whiteRes) {
          playGlow(wall);
        }
      }
      fx.whiteRes = whiteRes;
    });
    primed = true;
  };
  const schedule = () => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(scan);
    }
  };
  const observer = new MutationObserver(schedule);
  observer.observe(root, { childList: true, subtree: true, characterData: true });
  schedule();
}

// Start-phase notification slots: installAttackMarch and
// installChargeTilt (below) register their starters here, and
// the animate wrapper installed by installFigureFlight calls
// them when it sees the engine's start-phase pulse on a settled
// 《攻撃》 / 《溜撃》 face. Module-level so the installers stay
// independent of call order; all run before the engine is
// injected.
let attackMarchNotify: ((face: HTMLElement) => void) | null = null;
let chargeTiltNotify: ((face: HTMLElement) => void) | null = null;

// Figure flight: centering, slowdown, and landing alignment for
// the swordsmen trio (《攻撃》) and the club giant (《溜撃》).
// Playing one of these two basics is the only movement the
// figures ever make: the engine flies a .fcard.flying clone of
// the face to the field container, animating it with the Web
// Animations API — 560ms at speed 1. The opponent's plays use
// the engine's from-the-top entrance: the clone starts above
// the screen and drops along the destination's center line into
// the opponent's field. The player's own plays instead start
// from the hand card (flyCard), and that flight never played
// as a visible walk on the player's field — the play simply
// completed and the figure was standing there. So for the
// player's own flights this wrapper now rebuilds the animation
// as the vertical mirror of the opponent's entrance (see
// below), in the same keyframe shape the opponent's entrance
// uses, which is known to play. The engine string is not
// edited: this shell-side wrapper is installed on
// Element.prototype.animate before the engine is injected, and
// it rewrites ONLY the animations of .fcard.flying.t-A /
// .fcard.flying.t-T clones — every other element's animation
// passes through untouched (the 《対策》 soldier's walk is a CSS
// animation inside the pocket and is not affected either).
// For every figure flight it builds the walk at 10% of the
// original speed — but the walk no longer gates the match
// (the user's 2026-12-01 lane rules, detailed at the lane
// system below): the rebuilt keyframes are handed to a
// shell-owned visual clone that plays them in a lane on the
// destination side (five lanes per side, queued beyond that),
// while the engine's own clone receives an invisible
// animation of the flight's original duration, so the
// engine's await ends at the ordinary flight pacing and the
// next choice is presented while the walk is still playing.
// Per side:
// - Opponent (target #opp-cards): shifts the clone's starting
//   left by the flight's total dx (zero in practice), zeroes
//   the x component of every keyframe translate, keeping each
//   keyframe's rotation and scale, and shifts each keyframe's y
//   by a landing correction apportioned by the keyframe's
//   offset (0 at the first frame, the full correction at the
//   last), so the flight ends exactly where the settled
//   reserved face rests: the face's resting center sits at the
//   container's top edge, pushed across the phase line by
//   --protrude-opp (minus the opponent container's 66px drop).
// - Player (target #my-cards): the flight is rebuilt as the
//   mirror image of the opponent's entrance. The clone is
//   repositioned so its center starts on the destination's
//   center column, just below the bottom of the screen — the
//   mirror of the opponent's start just above the top — and
//   the keyframes follow the opponent entrance's own shape
//   (offsets 0 / 0.68 / 0.9 / 1, a straight center-line path,
//   the same tilt profile with mirrored signs, the same
//   follow-through scale at 0.9), ending exactly at the settled
//   reserved face's resting center: the container's center
//   shifted by the same landing correction (the face rests
//   bottom-aligned in the container, pushed up across the
//   phase line by --protrude — plus --protrude-fig for the
//   two basics, whose soldiers wait further forward, past
//   the line, per game.css). The settled face's horizontal
//   centering is game.css's side of the same fix
//   (margin-inline: auto on the A/T faces in #my-cards /
//   #opp-cards).
// The target container and the correction are measured live at
// flight start from the clone's own rect, the flight's total
// translate, and the two field containers' centers. If anything
// about the call does not match the flight's known shape
// (non-array keyframes, a keyframe without a translate, no
// numeric duration), the call passes through completely
// unchanged rather than half-rewriting an animation; if the
// target container cannot be pinned down, the flight keeps the
// generic centering/slowdown rewrite without a landing
// correction, exactly as before.
let figureFlightInstalled = false;
function installFigureFlight() {
  if (figureFlightInstalled) return;
  figureFlightInstalled = true;
  const originalAnimate = Element.prototype.animate;
  const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  );

  // ---- Figure-flight lanes (the user's 2026-12-01 lane rules) ----
  // A figure flight no longer gates the match: the engine awaits
  // only a short, invisible animation on its own clone (the
  // flight's original duration, the same pacing as any other
  // card's flight), so the next choice is presented while the
  // walk is still playing — the opponent has already chosen, so
  // input is never blocked on an animation's end. The visible
  // walk itself is a shell-owned clone (.fig-lane-visual) that
  // plays the full slow flight the wrapper builds, in a LANE on
  // its destination side. Lanes are assigned per side in the
  // user's fixed order — center, right, left, right edge, left
  // edge (offsets below, px from the center column) — so up to
  // five figure walks per side (ten across both sides) play at
  // once without overlapping. A walk that finds every lane on
  // its side busy is QUEUED (stacked) and starts, in order, as
  // lanes free up. Animations that use no lane (the 《対策》
  // soldier and the wall hammer at the facilities, the start-
  // phase marches and tilts) are untouched and keep playing in
  // parallel as before, so the real concurrency is higher still.
  // Landing order (the user's 2026-12-01 ruling): the settled
  // face must not appear at its post before its walk ends — it
  // is held hidden while the lane job runs (the landing registry
  // below), the walk converges out of its lane so it ends
  // exactly at the face's resting place, and the job's finish
  // swaps the visual for the face in one synchronous step, with
  // no disappearance in between.
  const LANE_OFFSETS = [0, 72, -72, 144, -144];
  type FigSide = "my-cards" | "opp-cards";
  interface LaneJob {
    node: HTMLElement;
    frames: Array<Record<string, unknown>>;
    options: KeyframeAnimationOptions;
    left: number;
    top: number;
    onDone?: () => void;
  }
  const laneState: Record<
    FigSide,
    { busy: boolean[]; queue: LaneJob[] }
  > = {
    "my-cards": { busy: [false, false, false, false, false], queue: [] },
    "opp-cards": { busy: [false, false, false, false, false], queue: [] },
  };
  const startLaneJob = (side: FigSide, laneIdx: number, job: LaneJob) => {
    const st = laneState[side];
    st.busy[laneIdx] = true;
    // The lane offset is baked into the keyframes' x translate
    // with a (1 − progress) factor instead of shifting the node:
    // the walk runs in its lane but CONVERGES as it goes, so at
    // progress 1 the figure stands exactly where the settled
    // face rests — the place the animation ends is the place the
    // face then appears (the user's ruling, 2026-12-01).
    const laneOff = LANE_OFFSETS[laneIdx] ?? 0;
    let frames = job.frames;
    if (laneOff !== 0) {
      const n = frames.length;
      frames = frames.map((f, i) => {
        const p =
          typeof f.offset === "number" && Number.isFinite(f.offset)
            ? f.offset
            : n > 1
              ? i / (n - 1)
              : 1;
        const x = Math.round(laneOff * (1 - p) * 100) / 100;
        const t = typeof f.transform === "string" ? f.transform : "";
        const m = /translate\(\s*(-?[\d.]+)(px)?\s*,/.exec(t);
        const newT = m
          ? t.replace(
              /translate\(\s*(-?[\d.]+)(px)?\s*,/,
              `translate(${Math.round((Number(m[1]) + x) * 100) / 100}${m[2] ?? "px"},`,
            )
          : `translate(${x}px, 0px) ${t}`;
        return { ...f, transform: newT };
      });
    }
    job.node.style.left = `${job.left}px`;
    job.node.style.top = `${job.top}px`;
    document.body.appendChild(job.node);
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      // The swap to the settled face happens FIRST, in this same
      // synchronous step: the face is revealed (onDone) and only
      // then is the visual removed, so no painted frame ever
      // shows the walk gone with the figure not yet there — the
      // animation hands over to the illustration at the exact
      // moment it ends, with no disappearance in between (the
      // user's ruling, 2026-12-01).
      job.onDone?.();
      job.node.remove();
      st.busy[laneIdx] = false;
      drainLanes(side);
    };
    const anim = originalAnimate.call(
      job.node,
      frames as unknown as Keyframe[],
      job.options,
    );
    anim.finished.then(finish, finish);
    // Safety net: if the animation is interrupted in a way that
    // never settles `finished`, free the lane anyway shortly
    // after its scheduled end.
    const dur =
      typeof job.options.duration === "number" ? job.options.duration : 0;
    window.setTimeout(finish, dur + 2000);
  };
  const drainLanes = (side: FigSide) => {
    const st = laneState[side];
    while (st.queue.length > 0) {
      const idx = st.busy.indexOf(false);
      if (idx < 0) return;
      const job = st.queue.shift();
      if (!job) return;
      startLaneJob(side, idx, job);
    }
  };
  const offerFigureLane = (side: FigSide, job: LaneJob) => {
    const st = laneState[side];
    const idx = st.busy.indexOf(false);
    if (idx >= 0 && st.queue.length === 0) startLaneJob(side, idx, job);
    else st.queue.push(job);
  };

  // ---- Landing order (the user's 2026-12-01 ruling) ----
  // The engine settles the played card's face into the field
  // container as soon as its own (now invisible, original-
  // duration) flight ends — long before the slow lane walk
  // arrives. Left alone, the figure would pop into existence at
  // its waiting post near the river while its walk is still on
  // its way. So a flight handed to a lane registers a pending
  // landing here, and the settled face is held invisible
  // (.fig-landing-wait, re-applied across the engine's
  // re-renders by the observer below, the same pattern as the
  // march installer's .march-away) until that lane job finishes.
  // The job's finish reveals the face and removes the walk
  // visual in one synchronous step, and the walk converges to
  // the face's resting place (see startLaneJob), so the figure
  // appears exactly where the animation ended, at the moment it
  // ends — never before, and with no gap in between. A queued
  // job keeps its face hidden until it has itself run and
  // finished. Under prefers-reduced-motion no walk is staged,
  // so no landing is registered and the face settles as before.
  // The key is the destination side plus the figure class —
  // NOT the card id: the engine's flight clone is a bare
  // makeFieldFace element carrying neither an id nor
  // data-card-ids, so an id key can never match anything (that
  // was the state the user's screenshot caught: the registry
  // silently matched no face and the reserved soldier stood by
  // the river while its walk was still on its way). Same-type
  // cards share ONE settled face (the engine groups them), so
  // the class key names exactly the face the walk is heading
  // to; several pending walks of one class keep that face
  // hidden until the last of them finishes.
  interface PendingLanding {
    side: FigSide;
    cls: string;
  }
  const pendingLandings = new Set<PendingLanding>();
  let landingScanQueued = false;
  const applyLandingHides = () => {
    const hide = new Set<HTMLElement>();
    pendingLandings.forEach((p) => {
      if (!p.cls) return;
      const container = document.getElementById(p.side);
      if (!container) return;
      container
        .querySelectorAll<HTMLElement>(`.fcard.${p.cls}:not(.flying)`)
        .forEach((face) => hide.add(face));
    });
    document
      .querySelectorAll<HTMLElement>(
        "#my-cards .fcard.fig-landing-wait, #opp-cards .fcard.fig-landing-wait",
      )
      .forEach((f) => {
        if (!hide.has(f)) f.classList.remove("fig-landing-wait");
      });
    hide.forEach((f) => f.classList.add("fig-landing-wait"));
  };
  const scheduleLandingScan = () => {
    if (landingScanQueued) return;
    landingScanQueued = true;
    requestAnimationFrame(() => {
      landingScanQueued = false;
      applyLandingHides();
    });
  };
  const landingObserver = new MutationObserver(scheduleLandingScan);
  landingObserver.observe(document.body, { childList: true, subtree: true });
  const registerLanding = (side: FigSide, cls: string): (() => void) => {
    const entry: PendingLanding = { side, cls };
    pendingLandings.add(entry);
    scheduleLandingScan();
    return () => {
      // Reveal synchronously (not via the rAF scan): the lane
      // job's finish calls this in the same step that removes
      // the walk visual, so the swap paints as one frame.
      pendingLandings.delete(entry);
      applyLandingHides();
    };
  };

  // Landing info for a figure flight whose total translate is
  // (dx, dy): which field container the flight ends in, that
  // container's rect, and the landing correction (px) — the
  // settled reserved face's center minus the flight endpoint's
  // center, in viewport y. Returns null when the target
  // container cannot be determined; the correction is 0 when
  // any value it needs cannot be measured.
  const landingInfo = (
    el: HTMLElement,
    dx: number,
    dy: number,
  ): {
    id: "my-cards" | "opp-cards";
    rect: DOMRect;
    yCorr: number;
  } | null => {
    const rect = el.getBoundingClientRect();
    const endX = rect.left + rect.width / 2 + dx;
    const endY = rect.top + rect.height / 2 + dy;
    for (const id of ["my-cards", "opp-cards"] as const) {
      const container = document.getElementById(id);
      if (!container) continue;
      const cr = container.getBoundingClientRect();
      if (
        Math.abs(cr.left + cr.width / 2 - endX) > 60 ||
        Math.abs(cr.top + cr.height / 2 - endY) > 60
      ) {
        continue;
      }
      const cs = getComputedStyle(document.documentElement);
      const protrude = Number.parseFloat(
        cs.getPropertyValue("--protrude"),
      );
      const protrudeOpp = Number.parseFloat(
        cs.getPropertyValue("--protrude-opp"),
      );
      // The two basics' settled faces on the player's side wait
      // further forward than the generic protrusion: game.css
      // adds --protrude-fig on top of --protrude for them, so
      // their flights must land by the same extra amount. An
      // unreadable value just drops the extra (the generic
      // landing still applies).
      const protrudeFigRaw = Number.parseFloat(
        cs.getPropertyValue("--protrude-fig"),
      );
      const protrudeFig =
        id === "my-cards" &&
        (el.classList.contains("t-A") || el.classList.contains("t-T")) &&
        Number.isFinite(protrudeFigRaw)
          ? protrudeFigRaw
          : 0;
      const faceH = el.offsetHeight;
      if (
        !Number.isFinite(protrude) ||
        !Number.isFinite(protrudeOpp) ||
        !(faceH > 0) ||
        !(cr.height > 0)
      ) {
        return { id, rect: cr, yCorr: 0 };
      }
      // Player: the face rests bottom-aligned in the container,
      // pushed up across the phase line by --protrude (plus
      // --protrude-fig for the two basics, above).
      // Opponent: it rests top-aligned (the container's own rect
      // already starts below its 66px drop), pushed down by
      // --protrude-opp minus that same 66px.
      // The two basics land 8px higher than the settled face's
      // box (the user's ruling, 2026-12-01: the animation
      // soldier is put 8px above the reserved soldier's former
      // place, and the reserved soldier appears at that same
      // place): game.css stands the settled silhouette 8px up
      // inside its box (bottom: 9px against the walk clone's
      // 1px), so ending the walk's box 8px above the face's box
      // makes the two figures coincide at the swap.
      const lift =
        el.classList.contains("t-A") || el.classList.contains("t-T")
          ? 8
          : 0;
      return {
        id,
        rect: cr,
        yCorr:
          (id === "my-cards"
            ? cr.height / 2 - faceH / 2 - protrude - protrudeFig
            : protrudeOpp - 66 + faceH / 2 - cr.height / 2) - lift,
      };
    }
    return null;
  };

  // Silhouette heights (the ::before drawing's height in game.css)
  // for every figure-drawn flight: the two basics and the seven
  // figure-family upper composites. The stepped emergence divides
  // a silhouette's height into its step count (a step per ~14px of
  // height, so a small silhouette takes few steps and a large one
  // takes more — the user's rule), and the protrusion landing
  // correction is tuned only for the two basics (other figures
  // land on the container's center, as their flights always did).
  const FIG_HEIGHTS: Record<string, number> = {
    "t-A": 55, "t-T": 60, "t-AT": 78, "t-AK": 76, "t-AD": 76,
    "t-AS": 68, "t-TD": 76, "t-TK": 76, "t-TS": 74,
  };
  const figureClassOf = (el: HTMLElement): string | null => {
    for (const cls of Object.keys(FIG_HEIGHTS)) {
      if (el.classList.contains(cls)) return cls;
    }
    return null;
  };
  const figHeightOf = (el: HTMLElement): number => {
    const cls = figureClassOf(el);
    return (cls && FIG_HEIGHTS[cls]) || 55;
  };

  Element.prototype.animate = function (
    this: Element,
    keyframes: Keyframe[] | PropertyIndexedKeyframes | null,
    options?: number | KeyframeAnimationOptions,
  ): Animation {
    const el = this;
    // Start-phase firing pulse: at the start phase the engine
    // pulses the face of each card about to resolve — for a
    // settled (non-flying) figure face that call is the unique
    // 3-keyframe scale(1) → scale(1.16) → scale(1) animation
    // with no opacity in any frame (the destruction bounce and
    // the play pop-in both carry opacity). 《攻撃》 faces notify
    // the march installer and 《溜撃》 faces the tilt installer,
    // then the pulse itself runs completely untouched.
    const startNotify =
      el instanceof HTMLElement && el.classList.contains("t-A")
        ? attackMarchNotify
        : el instanceof HTMLElement && el.classList.contains("t-T")
          ? chargeTiltNotify
          : null;
    if (
      startNotify &&
      el instanceof HTMLElement &&
      el.classList.contains("fcard") &&
      !el.classList.contains("flying") &&
      Array.isArray(keyframes) &&
      keyframes.length === 3
    ) {
      const ks = keyframes as unknown as Array<Record<string, unknown>>;
      const mid = ks[1];
      if (
        ks.every(
          (k) => typeof k.transform === "string" && !("opacity" in k),
        ) &&
        mid &&
        typeof mid.transform === "string" &&
        mid.transform.includes("scale(1.16)")
      ) {
        startNotify(el);
      }
    }
    if (
      el instanceof HTMLElement &&
      el.classList.contains("flying") &&
      figureClassOf(el) !== null &&
      Array.isArray(keyframes) &&
      typeof options === "object" &&
      options !== null &&
      typeof options.duration === "number"
    ) {
      const duration = options.duration;
      const translateRe =
        /translate\(\s*(-?[\d.]+)(px)?\s*,\s*(-?[\d.]+)(px)?\s*\)/;
      let dx: number | null = null;
      let dy = 0;
      let ok = true;
      const parsed: Array<{
        frame: Record<string, unknown>;
        y: number;
        yText: string;
        offset: number | null;
      }> = [];
      for (const frame of keyframes as unknown as Array<
        Record<string, unknown>
      >) {
        const t = frame.transform;
        if (typeof t !== "string") {
          ok = false;
          break;
        }
        const m = translateRe.exec(t);
        if (!m) {
          ok = false;
          break;
        }
        const x = Number(m[1]);
        const y = Number(m[3]);
        if (!Number.isFinite(x) || !Number.isFinite(y)) {
          ok = false;
          break;
        }
        dx = x;
        dy = y;
        parsed.push({
          frame,
          y,
          yText: `${m[3]}${m[4] ?? ""}`,
          offset:
            typeof frame.offset === "number" &&
            Number.isFinite(frame.offset)
              ? frame.offset
              : null,
        });
      }
      if (ok && dx !== null) {
        const info = landingInfo(el, dx, dy);
        // The engine's own placement of its clone, captured
        // before the rebuild below repositions it: after the
        // rebuild the clone is restored to this placement (it
        // plays an invisible, original-duration animation so the
        // match flow is not gated on the walk), and the rebuilt
        // placement goes to the shell's lane visual instead.
        const engineLeft = el.style.left;
        const engineTop = el.style.top;
        let built: {
          frames: Array<Record<string, unknown>>;
          duration: number;
        } | null = null;
        if (info && info.id === "my-cards") {
          // The player's own flight: the silhouette emerges from
          // behind the bush band above the hand (the grassy strip
          // on the hand strip's top edge, installed by
          // installBushBand) on the destination's center column,
          // then walks straight up the middle to the settled
          // face's resting center. The emergence is STEPPED, not
          // smooth (the user's rule): the figure rises one step at
          // a time — a step per ~14px of the silhouette's own
          // height — with each segment eased steps(1, end) so it
          // holds and jumps, and a clip-path keeps the part still
          // below the bush line hidden, so the figure truly rises
          // out of the bushes. The walk after the emergence keeps
          // the opponent entrance's tilt profile (signs mirrored).
          // The protrusion landing correction applies only to the
          // two basics, whose settled faces protrude; the upper
          // figures land on the container's center, as before.
          // If the bush line cannot be measured, the flight falls
          // back to the previous mirror rebuild from below the
          // screen.
          const w = el.offsetWidth;
          const h = el.offsetHeight;
          if (w > 0 && h > 0) {
            const figH = figHeightOf(el);
            const tuned =
              el.classList.contains("t-A") || el.classList.contains("t-T");
            const destCx = info.rect.left + info.rect.width / 2;
            const destCy =
              info.rect.top + info.rect.height / 2 + (tuned ? info.yCorr : 0);
            const bush = document.querySelector(".bush-band");
            const strip = document.querySelector(".hand-strip");
            const lineEl = bush ?? strip;
            const lineRect = lineEl?.getBoundingClientRect();
            const destFigBottom = destCy + h / 2 - 1;
            if (lineRect && destFigBottom < lineRect.top - 8) {
              const steps = Math.max(2, Math.round(figH / 14));
              const stepMs = 240;
              const startFigBottom = lineRect.top + figH;
              el.style.left = `${destCx - w / 2}px`;
              el.style.top = `${startFigBottom - h + 1}px`;
              const dyT = Math.round((destFigBottom - startFigBottom) * 100) / 100;
              const tyE = -figH;
              const walkDist = Math.abs(dyT - tyE);
              const walkMs = Math.min(4000, Math.max(1200, walkDist * 16));
              const totalMs = steps * stepMs + walkMs;
              const frames: Array<Record<string, unknown>> = [];
              for (let i = 0; i <= steps; i++) {
                const ty = Math.round((-figH * i) / steps * 100) / 100;
                const hidden =
                  Math.round((figH - (figH * i) / steps) * 100) / 100 + 1;
                frames.push({
                  transform: `translate(0px, ${ty}px) rotate(${i === 0 ? 2 : 0}deg) scale(.96)`,
                  clipPath: `inset(0px 0px ${hidden}px 0px)`,
                  offset: (i * stepMs) / totalMs,
                  ...(i < steps ? { easing: "steps(1, end)" } : {}),
                });
              }
              // The walk itself is not a plain slide: the figure
              // bobs as it goes — a gait of small vertical bounces
              // and side-to-side sway sampled along the path (the
              // silhouette drawings are static, so the walking
              // read comes from this body motion, the same device
              // as the march ghost's bob in game.css).
              const gait = [0.16, 0.32, 0.48, 0.64, 0.8];
              gait.forEach((f, gi) => {
                const up = gi % 2 === 0;
                const tyG =
                  Math.round(
                    (tyE + (dyT - tyE) * f + (up ? -2.6 : 0.8)) * 100,
                  ) / 100;
                frames.push({
                  transform: `translate(0px, ${tyG}px) rotate(${up ? -1.8 : 1.4}deg) scale(1.01)`,
                  clipPath: "inset(0px 0px 0px 0px)",
                  offset: (steps * stepMs + walkMs * f) / totalMs,
                });
              });
              frames.push(
                {
                  transform: `translate(0px, ${dyT}px) rotate(0deg) scale(1.07)`,
                  clipPath: "inset(0px 0px 0px 0px)",
                  offset: (steps * stepMs + walkMs * 0.92) / totalMs,
                },
                {
                  transform: `translate(0px, ${dyT}px) rotate(0deg) scale(1)`,
                  clipPath: "inset(0px 0px 0px 0px)",
                  offset: 1,
                },
              );
              built = { frames, duration: totalMs };
            }
            if (!built) {
            const startCy = window.innerHeight + h / 2 + 12;
            el.style.left = `${destCx - w / 2}px`;
            el.style.top = `${startCy - h / 2}px`;
            const dyT = Math.round((destCy - startCy) * 100) / 100;
            const dyMid = Math.round(dyT * 0.62 * 100) / 100;
            const mirrored = [
              {
                transform: "translate(0px, 0px) rotate(2deg) scale(.96)",
                offset: 0,
              },
              {
                transform: `translate(0px, ${dyMid}px) rotate(-1.5deg) scale(1.02)`,
                offset: 0.68,
              },
              {
                transform: `translate(0px, ${dyT}px) rotate(0deg) scale(1.07)`,
                offset: 0.9,
              },
              {
                transform: `translate(0px, ${dyT}px) rotate(0deg) scale(1)`,
                offset: 1,
              },
            ];
            built = {
              frames: mirrored as unknown as Array<Record<string, unknown>>,
              duration: duration * 10,
            };
            }
          }
        }
        if (!built) {
        let yCorr = info ? info.yCorr : 0;
        // The correction is apportioned by keyframe offset; if
        // any frame's offset is unknown the apportioning cannot
        // be trusted, so the flight goes without it.
        if (yCorr !== 0 && parsed.some((p) => p.offset === null)) {
          yCorr = 0;
        }
        const centered = parsed.map((p) => {
          const yText =
            yCorr === 0
              ? p.yText
              : `${Math.round((p.y + yCorr * (p.offset ?? 0)) * 100) / 100}px`;
          return {
            ...p.frame,
            transform: (p.frame.transform as string).replace(
              translateRe,
              `translate(0px, ${yText})`,
            ),
          };
        });
        if (dx !== 0) {
          const left = Number.parseFloat(el.style.left);
          if (Number.isFinite(left)) el.style.left = `${left + dx}px`;
        }
        // Opponent's entrance, mirrored stepped emergence: the
        // figure drops from above the opponent's HP row (their
        // hand-side line is the bottom edge of their bush band —
        // the grassy strip hanging from the HP row's lower edge,
        // the vertical mirror of the player's bush band), and
        // while it is crossing that line its descent is quantized
        // into steps of the silhouette's own height (a step per
        // ~14px), so it comes out from behind the band one step
        // at a time instead of sliding smoothly — the mirror of
        // the player's bush emergence. Past the line the original
        // (centered, landing-corrected) path runs as before.
        if (info && info.id === "opp-cards") {
          const head = document.querySelector(".mat-head");
          // The emergence line is measured live from the bush
          // band's own rect (the same style as the player's side,
          // which measures .bush-band); if the band is absent,
          // fall back to the HP row's bottom edge, as before.
          const bushOpp = document.querySelector("#opp-field .bush-band-opp");
          const lineEl = bushOpp ?? head;
          const startTop = Number.parseFloat(el.style.top);
          const hgt = el.offsetHeight;
          const figH = figHeightOf(el);
          const totalY = dy + yCorr;
          // Whatever path the flight takes (stepped or plain),
          // the clone stays hidden while it is still above the
          // opponent's hand-side line (the bush band's bottom
          // edge): it emerges from behind the band instead of
          // sliding visibly across the HP display.
          if (lineEl && Number.isFinite(startTop) && hgt > 0) {
            const lineYc = lineEl.getBoundingClientRect().bottom;
            centered.forEach((f, i) => {
              const yy =
                (parsed[i]?.y ?? 0) + yCorr * (parsed[i]?.offset ?? 0);
              const inset = Math.min(Math.max(lineYc - startTop - yy, 0), hgt);
              (f as Record<string, unknown>).clipPath =
                `inset(${Math.round(inset * 100) / 100}px 0px 0px 0px)`;
            });
          }
          if (lineEl && Number.isFinite(startTop) && hgt > 0 && totalY > 0) {
            const lineY = lineEl.getBoundingClientRect().bottom;
            const figTop0 = startTop + (hgt - 1 - figH);
            const tyE = lineY - figTop0;
            const stepH = figH / Math.max(2, Math.round(figH / 14));
            if (tyE > stepH && tyE < totalY - 4) {
              const rotRe = /rotate\(\s*(-?[\d.]+)deg\s*\)/;
              const sclRe = /scale\(\s*(-?[\d.]+)\s*\)/;
              const keys = centered.map((f, i) => {
                const t = String(
                  (f as Record<string, unknown>).transform ?? "",
                );
                const mm = translateRe.exec(t);
                const rr = rotRe.exec(t);
                const ss = sclRe.exec(t);
                return {
                  offset: parsed[i]?.offset ?? null,
                  y: (parsed[i]?.y ?? 0) + yCorr * (parsed[i]?.offset ?? 0),
                  rot: rr ? Number(rr[1]) : 0,
                  scl: ss ? Number(ss[1]) : 1,
                };
              });
              if (keys.every((k) => k.offset !== null)) {
                const at = (tt: number) => {
                  for (let i = 0; i < keys.length - 1; i++) {
                    const a = keys[i];
                    const b = keys[i + 1];
                    if (!a || !b) continue;
                    const oa = a.offset ?? 0;
                    const ob = b.offset ?? 1;
                    if (tt >= oa && tt <= ob) {
                      const f = ob > oa ? (tt - oa) / (ob - oa) : 0;
                      return {
                        y: a.y + (b.y - a.y) * f,
                        rot: a.rot + (b.rot - a.rot) * f,
                        scl: a.scl + (b.scl - a.scl) * f,
                      };
                    }
                  }
                  const last = keys[keys.length - 1];
                  return {
                    y: last?.y ?? 0,
                    rot: last?.rot ?? 0,
                    scl: last?.scl ?? 1,
                  };
                };
                const stepped: Array<Record<string, unknown>> = [];
                const SAMPLES = 28;
                for (let sIdx = 0; sIdx <= SAMPLES; sIdx++) {
                  const tt = sIdx / SAMPLES;
                  const v = at(tt);
                  // In the emergence zone the descent is stepped;
                  // past the line the figure walks, so a gait bob
                  // (small vertical bounce) rides on the path
                  // instead of a plain slide.
                  const yq =
                    v.y < tyE
                      ? Math.floor(v.y / stepH) * stepH
                      : Math.round(
                          (v.y + Math.sin(tt * Math.PI * 9) * 1.9) * 100,
                        ) / 100;
                  stepped.push({
                    transform: `translate(0px, ${Math.round(yq * 100) / 100}px) rotate(${Math.round(v.rot * 100) / 100}deg) scale(${Math.round(v.scl * 1000) / 1000})`,
                    clipPath: `inset(${Math.round(Math.min(Math.max(lineY - startTop - yq, 0), hgt) * 100) / 100}px 0px 0px 0px)`,
                    offset: tt,
                  });
                }
                built = {
                  frames: stepped as unknown as Array<
                    Record<string, unknown>
                  >,
                  duration: duration * 10,
                };
              }
            }
          }
        }
        if (!built) {
          if (!info) {
            // Target container unknown: no lane can be assigned,
            // so the flight keeps its previous form (the rebuilt
            // slow walk on the engine's own clone).
            return originalAnimate.call(
              this,
              centered as unknown as Keyframe[],
              { ...options, duration: duration * 10 },
            );
          }
          built = {
            frames: centered as unknown as Array<Record<string, unknown>>,
            duration: duration * 10,
          };
        }
        }
        if (built && info) {
          // Lane handoff: the rebuilt slow walk moves to a
          // shell-owned visual in a lane on the destination side
          // (queued if all five lanes are busy), and the engine's
          // own clone plays an invisible animation of the flight's
          // ORIGINAL duration, so the engine's await — and with it
          // the next choice — is no longer gated on the walk.
          const startLeft = Number.parseFloat(el.style.left);
          const startTop = Number.parseFloat(el.style.top);
          if (!Number.isFinite(startLeft) || !Number.isFinite(startTop)) {
            return originalAnimate.call(
              this,
              built.frames as unknown as Keyframe[],
              { ...options, duration: built.duration },
            );
          }
          el.style.left = engineLeft;
          el.style.top = engineTop;
          if (!reducedMotion.matches) {
            const node = el.cloneNode(true) as HTMLElement;
            node.classList.add("fig-lane-visual");
            node.removeAttribute("id");
            // Hold the settled face hidden until this walk ends
            // (the landing-order registry above): the engine
            // settles the face at its own flight's pace, far
            // ahead of the walk, and it must not appear near the
            // river before the animation arrives.
            const releaseLanding = registerLanding(
              info.id,
              figureClassOf(el) ?? "",
            );
            offerFigureLane(info.id, {
              node,
              frames: built.frames,
              options: { ...options, duration: built.duration },
              left: startLeft,
              top: startTop,
              onDone: releaseLanding,
            });
          }
          const invisible = (
            keyframes as unknown as Array<Record<string, unknown>>
          ).map((f) => ({ ...f, opacity: 0 }));
          return originalAnimate.call(
            this,
            invisible as unknown as Keyframe[],
            options,
          );
        }
      }
    }
    return originalAnimate.call(this, keyframes, options);
  };
}

// Start-phase figure animations (the user's 2026-12-01
// additions), built from SHARED exit/act primitives so every
// card that offers one of these motions reuses the same
// implementation (the user's standing rule):
// - startFxSideFade: the figure slides to the RIGHT while
//   fading out — the ending for an attack BLOCKED by a shield
//   (防御＝横にフェードアウト). No advance happens first.
// - startFxDustFade: a dense, dark dust cloud (a .dust-cloud
//   child, drawn by game.css) swells over the figure, then the
//   figure and the cloud fade out together ON THE SPOT — the
//   ending for a figure that is DESTROYED (破壊＝その場で
//   フェードアウト).
// - startFxTilt: the figure tips 60° over and comes back —
//   the simple act motion for cards that act MULTIPLE times
//   at the start phase (《溜撃》 and its kind). The player's
//   soldiers tip COUNTERclockwise (−60°), the opponent's
//   CLOCKwise (+60°).
//
// Attack march: the second half of the 《攻撃》 lifecycle. The
// first half already exists — playing 《攻撃》 flies the swordsmen
// trio in from the player's own side (the figure-flight wrapper
// above; the opponent's from the top, mirrored) and the settled
// face stands as the trio at the center column in front of the
// river, waiting for the owner's next start phase. This installer
// adds what happens when that start phase fires the card:
// 1. The engine pulses the waiting face right before resolving
//    its damage; the animate wrapper detects that pulse and calls
//    the starter registered here.
// 2. The waiting face's figure and count chip are hidden
//    (.march-away, kept applied across the engine's re-renders by
//    the scan below, keyed on the face's data-card-ids / id) and a
//    shell-side clone (.atk-march, the same trio drawing, drawn by
//    game.css) takes over at the exact waiting position.
// 3. The ending splits by the resolution's outcome, read from
//    the numbers the engine itself prints (the defender's shield
//    total and HP in the HP rows):
//    - The defender has shields and the attack is not piercing:
//      the clone does NOT advance. It waits at the waiting
//      position while the damage resolves (this also covers the
//      shield prompt, where the engine waits on the player). If
//      the shield total drops — the attack was blocked — it
//      leaves with startFxSideFade. If the defender's HP drops
//      instead — the shield was not used and the hit went
//      through — it marches to the back (below) and ends with
//      startFxDustFade. If the face leaves with neither number
//      changed, the damage was negated outright, which reads as
//      a defensive outcome: startFxSideFade.
//    - Otherwise (no shields, or piercing): the clone walks
//      straight up/down the center column to the defender's
//      wall facility （木材の壁） and performs the attack motion
//      there (two short lunges toward the defender) — the
//      damage effect's place and timing belong to the wall
//      facility (the user's ruling), and the engine's own
//      damage float for the hit is held and released over the
//      wall at the same moment (see the held-float code in the
//      installer). It stays until the firing card's face key
//      leaves the field, and is then destroyed where it stands:
//      startFxDustFade (the card self-destructs after firing).
// A reservation that is cancelled without firing never pulses, so
// no march starts and the figure simply disappears with the
// field state, as before. Grouped faces: each card of the group
// fires (and pulses) separately; when one card of a group has
// resolved, the face's key changes, so the remaining card's
// figure reappears waiting and can march again on its own pulse.
// Display-layer only: it reads rects and text the engine already
// writes, adds one class the engine never reads, and animates
// only its own clone elements. Under prefers-reduced-motion no
// march is staged at all.

// Shared primitive: slide right while fading out (the shield-
// blocked ending). The ghost keeps whatever position it holds;
// only its own transform/opacity are animated.
async function startFxSideFade(
  ghost: HTMLElement,
  dir: 1 | -1 = 1,
): Promise<void> {
  await ghost.animate(
    [
      { transform: "translateX(0px)", opacity: 1 },
      { transform: `translateX(${84 * dir}px)`, opacity: 0 },
    ],
    { duration: 950, easing: "ease-in", fill: "forwards" },
  ).finished;
}

// Shared primitive: dense dark dust covers the figure, then
// figure and dust fade out together on the spot (the destroyed
// ending). The dust element is appended to the ghost; game.css
// draws it as layered dark-brown/grey puffs wider than the
// figure.
async function startFxDustFade(ghost: HTMLElement): Promise<void> {
  const dust = document.createElement("span");
  dust.className = "dust-cloud";
  dust.setAttribute("aria-hidden", "true");
  ghost.appendChild(dust);
  await dust.animate(
    [
      { opacity: 0, transform: "translateX(-50%) scale(.62)" },
      { opacity: 1, transform: "translateX(-50%) scale(1.06)", offset: 0.7 },
      { opacity: 1, transform: "translateX(-50%) scale(1.12)" },
    ],
    { duration: 460, easing: "ease-out", fill: "forwards" },
  ).finished;
  await ghost.animate([{ opacity: 1 }, { opacity: 0 }], {
    duration: 950,
    easing: "ease-out",
    fill: "forwards",
  }).finished;
}

// Shared primitive: tip 60° over and back (the act motion for
// cards that act multiple times at the start phase). Direction
// is by the OWNER's side: the player's figures tip
// counterclockwise, the opponent's clockwise. The figure
// element's transform origin is its feet (game.css).
async function startFxTilt(
  fig: HTMLElement,
  owner: "my" | "opp",
): Promise<void> {
  const deg = owner === "my" ? -60 : 60;
  await fig.animate(
    [
      { transform: "rotate(0deg)" },
      { transform: `rotate(${deg}deg)`, offset: 0.45 },
      { transform: `rotate(${deg}deg)`, offset: 0.58 },
      { transform: "rotate(0deg)" },
    ],
    { duration: 820, easing: "ease-in-out", fill: "forwards" },
  ).finished;
}
let attackMarchInstalled = false;
function installAttackMarch(root: HTMLElement) {
  if (attackMarchInstalled) return;
  attackMarchInstalled = true;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const marching = new Set<string>();
  const keyOf = (el: HTMLElement): string =>
    el.getAttribute("data-card-ids") || el.id || "";
  const facesNow = () =>
    root.querySelectorAll<HTMLElement>(
      "#my-cards .fcard.t-A, #opp-cards .fcard.t-A",
    );

  let scheduled = false;
  const applyHidden = () => {
    facesNow().forEach((el) => {
      el.classList.toggle("march-away", marching.has(keyOf(el)));
    });
  };
  const schedule = () => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        applyHidden();
      });
    }
  };
  const observer = new MutationObserver(schedule);
  observer.observe(root, { childList: true, subtree: true });

  const waitMs = (ms: number) =>
    new Promise<void>((resolve) => window.setTimeout(resolve, ms));

  // The damage number's place and timing belong to the wall
  // facility too (the same ruling as the march destination):
  // the engine prints its "-N" float on the defender's field
  // the instant the start phase resolves — right after the
  // phase begins, while the figure is still walking. While a
  // march toward a side is pending, the first plain damage
  // float on that side's field is held (its animation paused,
  // the element hidden) and released over the wall facility at
  // the moment the figure's attack lands there. A float still
  // held when its march ends without an attack (blocked, or a
  // stalled resolution) is released where it was printed, so
  // nothing is ever swallowed. Display layer only: the float
  // element is the engine's own; only its animation play state,
  // visibility, and position are touched.
  const marchPending = new Map<"my" | "opp", number>();
  const heldFloats = new Map<
    "my" | "opp",
    { el: HTMLElement; done: boolean }
  >();
  const releaseHeldFloat = (foe: "my" | "opp", atWall: boolean) => {
    const h = heldFloats.get(foe);
    if (!h || h.done) return;
    h.done = true;
    heldFloats.delete(foe);
    const el = h.el;
    if (atWall && el.isConnected) {
      const field = root.querySelector<HTMLElement>(`#${foe}-field`);
      const pocket = root.querySelector<HTMLElement>(
        `#${foe}-field .buff-pocket[data-pocket="white"]`,
      );
      if (field && pocket) {
        const fr2 = field.getBoundingClientRect();
        const pr = pocket.getBoundingClientRect();
        el.style.left = `${Math.round(pr.left + pr.width / 2 - fr2.left)}px`;
        el.style.top = `${Math.round(pr.top + pr.height / 2 - fr2.top - 20)}px`;
      }
    }
    el.style.visibility = "";
    el.getAnimations().forEach((a) => {
      try {
        a.play();
      } catch {
        /* the animation was already finished/cancelled */
      }
    });
  };
  const floatObserver = new MutationObserver((muts) => {
    for (const m of muts) {
      const field = m.target;
      if (!(field instanceof HTMLElement)) continue;
      const foe: "my" | "opp" | null =
        field.id === "my-field"
          ? "my"
          : field.id === "opp-field"
            ? "opp"
            : null;
      if (!foe) continue;
      if ((marchPending.get(foe) ?? 0) <= 0 || heldFloats.has(foe)) continue;
      m.addedNodes.forEach((n) => {
        if (!(n instanceof HTMLElement)) return;
        if (!n.classList.contains("dmg-float")) return;
        if (!/^-\d+$/.test(n.textContent ?? "")) return;
        n.getAnimations().forEach((a) => {
          try {
            a.pause();
          } catch {
            /* nothing to pause */
          }
        });
        n.style.visibility = "hidden";
        heldFloats.set(foe, { el: n, done: false });
      });
    }
  });
  floatObserver.observe(root, { childList: true, subtree: true });

  const startMarch = async (face: HTMLElement) => {
    if (reduced.matches) return;
    const key = keyOf(face);
    if (!key || marching.has(key)) return;
    const inMy = !!face.closest("#my-cards");
    const inOpp = !!face.closest("#opp-cards");
    if (!inMy && !inOpp) return;
    const side: "my" | "opp" = inMy ? "my" : "opp";
    const foe: "my" | "opp" = inMy ? "opp" : "my";
    const fr = face.getBoundingClientRect();
    if (!(fr.width > 0) || !(fr.height > 0)) return;
    const startCx = fr.left + fr.width / 2;
    // The trio drawing sits bottom-aligned in the face, 9px up
    // inside the box (game.css stands the settled silhouette at
    // bottom: 9px — the 8px lift the landing rule gives it).
    const startBottom = fr.bottom - 9;

    // The march destination is the defender's wall facility
    // （木材の壁, the white pocket): the figure advances until
    // its feet reach the wall's near edge and its attack — the
    // damage moment — happens there, in place and in timing
    // (the user's ruling: the damage effect belongs at the wall
    // facility, not at the field's far edge, and not the instant
    // the start phase resolves; see the held damage float
    // below). A shield-blocked attack still never advances at
    // all — see the outcome split below. The outcome baselines
    // are the defender's shield total and HP, read from the
    // engine's own HP-row numbers at pulse time.
    const foeRow = root.querySelector<HTMLElement>(`#${foe}-field .field-row`);
    if (!foeRow) return;
    const rowRect = foeRow.getBoundingClientRect();
    const readNum = (sel: string): number => {
      const n = Number(root.querySelector(sel)?.textContent);
      return Number.isFinite(n) ? n : 0;
    };
    const foeShields0 = readNum(`#${foe}-shields`);
    const foeHp0 = readNum(`#${foe}-hp`);
    const piercing = face.classList.contains("piercing");
    const wallPocket = root.querySelector<HTMLElement>(
      `#${foe}-field .buff-pocket[data-pocket="white"]`,
    );
    const wallRect = wallPocket?.getBoundingClientRect();
    // The figure's feet land so its body stands against the
    // wall: from below, the feet reach the wall's bottom edge;
    // from above, the feet stop 55px (the figure's height) past
    // the wall's top edge — the same overlap on both sides.
    const targetBottom =
      wallRect && wallRect.height > 0
        ? side === "my"
          ? Math.round(wallRect.bottom)
          : Math.round(wallRect.top) + 55
        : side === "my"
          ? rowRect.top + 55
          : rowRect.bottom - 1;
    const dy = Math.round(targetBottom - startBottom);
    if (Math.abs(dy) < 30) return;

    marching.add(key);
    marchPending.set(foe, (marchPending.get(foe) ?? 0) + 1);
    applyHidden();

    const ghost = document.createElement("div");
    ghost.className = "atk-march";
    ghost.setAttribute("aria-hidden", "true");
    const fig = document.createElement("span");
    fig.className = "atk-march-fig";
    ghost.appendChild(fig);
    ghost.style.left = `${startCx - 42}px`;
    ghost.style.top = `${startBottom - 55}px`;
    root.appendChild(ghost);

    const startedAt = Date.now();
    const faceGone = (): boolean => {
      let still = false;
      facesNow().forEach((el) => {
        if (keyOf(el) === key) still = true;
      });
      return !still;
    };
    // Stay until the firing card's resolution is done — its
    // face key leaves the field (for a group, the key changes
    // when this card leaves it). Bounded so a stalled prompt
    // cannot park a ghost on the field forever.
    const waitFaceGone = async () => {
      while (Date.now() - startedAt < 11000) {
        if (faceGone()) break;
        await waitMs(150);
      }
    };
    // The march itself: straight along the center column at a
    // steady pace in the same slow family as the figure flights
    // (≈9ms per px, bounded), with the bobbing gait on the
    // figure itself (game.css .atk-march-fig), then the attack
    // motion (two short lunges toward the defender).
    const marchAndLunge = async () => {
      const marchMs = Math.min(5200, Math.max(2200, Math.abs(dy) * 9));
      await ghost.animate(
        [
          { transform: "translateY(0px)" },
          { transform: `translateY(${dy}px)` },
        ],
        { duration: marchMs, easing: "linear", fill: "forwards" },
      ).finished;
      // The attack lands at the wall facility: the held damage
      // float is released over the wall at this moment.
      releaseHeldFloat(foe, true);
      const dir = side === "my" ? -1 : 1;
      await fig.animate(
        [
          { transform: "translateY(0px) rotate(0deg)" },
          {
            transform: `translateY(${dir * 11}px) rotate(${dir * -6}deg)`,
            offset: 0.35,
          },
          { transform: "translateY(0px) rotate(0deg)", offset: 0.6 },
          {
            transform: `translateY(${dir * 8}px) rotate(${dir * -4}deg)`,
            offset: 0.8,
          },
          { transform: "translateY(0px) rotate(0deg)" },
        ],
        { duration: 560, easing: "ease-in-out", fill: "forwards" },
      ).finished;
    };
    try {
      if (foeShields0 > 0 && !piercing) {
        // A shield block is possible: do NOT advance. Hold at
        // the waiting position and read the outcome off the
        // defender's numbers as the engine resolves the damage
        // (the shield prompt, when it is the player's call, is
        // waited out here with the figure standing still).
        let outcome: "blocked" | "hit" | null = null;
        while (Date.now() - startedAt < 11000) {
          if (readNum(`#${foe}-shields`) < foeShields0) {
            outcome = "blocked";
            break;
          }
          if (readNum(`#${foe}-hp`) < foeHp0) {
            outcome = "hit";
            break;
          }
          if (faceGone()) {
            // Resolved with neither number changed: the damage
            // was negated outright — a defensive outcome.
            outcome = "blocked";
            break;
          }
          await waitMs(120);
        }
        if (outcome === "hit") {
          await marchAndLunge();
          await waitFaceGone();
          await startFxDustFade(ghost);
        } else {
          // Blocked (or the bounded wait ran out on a stalled
          // prompt): leave sideways from the waiting position,
          // without ever advancing. The slide is mirrored by
          // side (the player's warriors slip to the right, the
          // opponent's to the left), so the blocked ending plays
          // on BOTH fields — the opponent's warriors included,
          // which previously never showed it.
          await startFxSideFade(ghost, side === "my" ? 1 : -1);
        }
      } else {
        await marchAndLunge();
        await waitFaceGone();
        // The card self-destructs after firing: destroyed on
        // the spot, under a dense dust cloud.
        await startFxDustFade(ghost);
      }
    } catch {
      // An animation was cancelled (element removed, page state
      // changed): fall through and clean up the ghost regardless.
    }
    ghost.remove();
    marching.delete(key);
    marchPending.set(foe, Math.max(0, (marchPending.get(foe) ?? 1) - 1));
    releaseHeldFloat(foe, false);
    applyHidden();
  };

  attackMarchNotify = (face) => {
    void startMarch(face);
  };
}

// Charge tilt: the start-phase act of 《溜撃》, the card that
// acts multiple times across start phases (first the 1 that
// hits everyone and the giant STAYS, then the 5 that destroys
// it). Per the user's simple-animation rule it never marches:
// on each firing pulse a shell-side clone (.charge-tilt, the
// same club-giant drawing as the face, drawn by game.css)
// takes over at the waiting position and plays the shared
// startFxTilt — tip 60° over and back, counterclockwise for
// the player's giant, clockwise for the opponent's. When the
// tilt ends, the card either stays (first act: the clone is
// removed and the waiting figure reappears) or has left the
// field (final act: the card self-destructed, so the clone is
// destroyed on the spot with the shared startFxDustFade).
// The face's figure and count chip are hidden (.tilt-away)
// while the clone is out, keyed exactly like the march. A
// bounded watch covers the shield prompt the foe's damage can
// raise mid-resolution. Display-layer only, same as the march;
// under prefers-reduced-motion nothing is staged.
let chargeTiltInstalled = false;
function installChargeTilt(root: HTMLElement) {
  if (chargeTiltInstalled) return;
  chargeTiltInstalled = true;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const tilting = new Set<string>();
  const keyOf = (el: HTMLElement): string =>
    el.getAttribute("data-card-ids") || el.id || "";
  const facesNow = () =>
    root.querySelectorAll<HTMLElement>(
      "#my-cards .fcard.t-T, #opp-cards .fcard.t-T",
    );

  let scheduled = false;
  const applyHidden = () => {
    facesNow().forEach((el) => {
      el.classList.toggle("tilt-away", tilting.has(keyOf(el)));
    });
  };
  const schedule = () => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        applyHidden();
      });
    }
  };
  const observer = new MutationObserver(schedule);
  observer.observe(root, { childList: true, subtree: true });

  const waitMs = (ms: number) =>
    new Promise<void>((resolve) => window.setTimeout(resolve, ms));

  const startTilt = async (face: HTMLElement) => {
    if (reduced.matches) return;
    const key = keyOf(face);
    if (!key || tilting.has(key)) return;
    const inMy = !!face.closest("#my-cards");
    const inOpp = !!face.closest("#opp-cards");
    if (!inMy && !inOpp) return;
    const side: "my" | "opp" = inMy ? "my" : "opp";
    const fr = face.getBoundingClientRect();
    if (!(fr.width > 0) || !(fr.height > 0)) return;

    tilting.add(key);
    applyHidden();

    const ghost = document.createElement("div");
    ghost.className = "charge-tilt";
    ghost.setAttribute("aria-hidden", "true");
    const fig = document.createElement("span");
    fig.className = "charge-tilt-fig";
    ghost.appendChild(fig);
    // The giant drawing sits bottom-aligned in the face, 9px
    // up inside the box (game.css stands the settled
    // silhouette at bottom: 9px — the 8px lift the landing
    // rule gives it), horizontally centered, 56×60px.
    ghost.style.left = `${fr.left + fr.width / 2 - 28}px`;
    ghost.style.top = `${fr.bottom - 9 - 60}px`;
    root.appendChild(ghost);

    const startedAt = Date.now();
    try {
      await startFxTilt(fig, side);
      // Did this act end the card? The face key leaves the
      // field when the firing card self-destructs (for a
      // group, the key changes when this card leaves it).
      // Watch briefly — resolution (including a shield prompt
      // on the foe's damage) finishes inside this window.
      let gone = false;
      while (Date.now() - startedAt < 6000) {
        let still = false;
        facesNow().forEach((el) => {
          if (keyOf(el) === key) still = true;
        });
        if (!still) {
          gone = true;
          break;
        }
        // Still standing after the tilt and a short settle:
        // the first act — the card stays for the next start
        // phase, so hand the figure back promptly instead of
        // holding the clone through unrelated prompts.
        if (Date.now() - startedAt > 2100) break;
        await waitMs(130);
      }
      if (gone) await startFxDustFade(ghost);
    } catch {
      // An animation was cancelled: clean up regardless.
    }
    ghost.remove();
    tilting.delete(key);
    applyHidden();
  };

  chargeTiltNotify = (face) => {
    void startTilt(face);
  };
}

// Idle life: the waiting-time animation layer (the user's
// 2026-12-01 direction — the time spent choosing is longer than
// the time spent resolving, so the diorama should keep quietly
// moving while the player thinks; the source of the grammar is
// anime: a living miniature world you watch and intervene in).
// One shared scheduler drives every idle motion, reusing the
// same small set of motions (the user's standing rule: common
// motions share one implementation):
// - Swordsmen practice swings (素振り) and look-arounds (見回し):
//   a settled 《攻撃》 face picked independently at random. During
//   the idle, game.css splits the trio drawing into three
//   one-swordsman background layers and phase-shifts them
//   (left → centre → right), so the three swordsmen move one by
//   one, each on their own timing, by only 1–3px / ±2°. The two
//   motions are the shared idle primitives for figures.
// - Wind gusts (風の伝播): the riverbank trees of the shared
//   band sway in x order (left to right, delay proportional to
//   x), and both bush bands breathe with the same gust.
// - The river's flow itself is continuous and lives in game.css
//   (the highlight stroke dashes drift downstream), so it is
//   not scheduled here.
// - The watering spot beside the player's own HP text is pure
//   scenery now: its bird and squirrel moved out to the resident
//   fauna layer (installFauna below) under the user's ruling
//   that they stay on screen and roam freely (2026-12-01).
// - Stray arrows (the user's playful extra, 2026-12-01): an
//   arrow periodically crosses the stage from a random point
//   to another random point, on a shallow arc. It belongs to
//   the same nature / ambience overlay layer as the watering
//   visits (markup #stray-arrows in gameMarkup.ts, layering in
//   game.css: above the mat, below the text); the flight is
//   one shared implementation — a quadratic bezier sampled
//   into WAAPI keyframes, the arrow kept on the tangent.
// Concurrency is capped at 2 simultaneous idle motions across
// the whole screen; a tick that finds a big animation running
// (a figure flight, the attack march, the charge tilt, a zoom)
// or the menu popup open simply skips. Display-layer only: it
// adds classes and animates scenery elements the engine never
// reads. Under prefers-reduced-motion nothing is scheduled.
let idleLifeInstalled = false;
function installIdleLife(root: HTMLElement) {
  if (idleLifeInstalled) return;
  idleLifeInstalled = true;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reduced.matches) return;
  let active = 0;
  const MAX_ACTIVE = 2;

  const stageBusy = (): boolean => {
    if (document.hidden) return true;
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    if (popup && !popup.hidden) return true;
    return !!root.querySelector(
      ".atk-march, .charge-tilt, .fcard.flying, .alchemy-zoom, .fate-zoom",
    );
  };

  // One figure idle: pick a random settled swordsman trio that
  // is not already idling (and not hidden behind a march clone),
  // play the given shared motion class, and free the slot when
  // the CSS animation ends.
  const playFigureIdle = (cls: "idle-swing" | "idle-look"): boolean => {
    const faces = Array.from(
      root.querySelectorAll<HTMLElement>(
        "#my-cards .fcard.t-A:not(.march-away), " +
          "#opp-cards .fcard.t-A:not(.march-away)",
      ),
    ).filter(
      (f) =>
        !f.classList.contains("idle-swing") &&
        !f.classList.contains("idle-look"),
    );
    const face = faces[Math.floor(Math.random() * faces.length)];
    if (!face) return false;
    active += 1;
    face.classList.add(cls);
    window.setTimeout(
      () => {
        face.classList.remove(cls);
        active -= 1;
      },
      cls === "idle-swing" ? 1600 : 2200,
    );
    return true;
  };

  // One wind gust: the band's riverbank trees sway left to
  // right (the wind crossing the field), each tree keeping its
  // own markup transform with a small rotation appended around
  // its trunk base; both bush bands sway once with the gust.
  const playGust = (): boolean => {
    const uses = Array.from(
      root.querySelectorAll<SVGUseElement>(
        ".fixtures-band .band-river use[href=\"#rv-tree\"]",
      ),
    );
    if (uses.length === 0) return false;
    type Tree = { el: SVGUseElement; base: string; x: number };
    const trees: Tree[] = [];
    uses.forEach((el) => {
      const base = el.getAttribute("transform") ?? "";
      const m = /translate\(\s*(-?[\d.]+)/.exec(base);
      if (!m) return;
      trees.push({ el, base, x: Number(m[1]) });
    });
    if (trees.length === 0) return false;
    trees.sort((a, b) => a.x - b.x);
    const minX = trees[0]?.x ?? 0;
    active += 1;
    trees.forEach((t) => {
      const delay = Math.round((t.x - minX) * 5);
      t.el.animate(
        [
          { transform: `${t.base} translate(0px, 6px) rotate(0deg) translate(0px, -6px)` },
          {
            transform: `${t.base} translate(0px, 6px) rotate(2deg) translate(0px, -6px)`,
            offset: 0.45,
          },
          {
            transform: `${t.base} translate(0px, 6px) rotate(-0.8deg) translate(0px, -6px)`,
            offset: 0.75,
          },
          { transform: `${t.base} translate(0px, 6px) rotate(0deg) translate(0px, -6px)` },
        ],
        { duration: 950, delay, easing: "ease-in-out", fill: "none" },
      );
    });
    root
      .querySelectorAll<HTMLElement>(".bush-band, .bush-band-opp")
      .forEach((band, i) => {
        band.animate(
          [
            { transform: "rotate(0deg) translateX(0px)" },
            { transform: "rotate(.5deg) translateX(1px)", offset: 0.45 },
            { transform: "rotate(-.2deg) translateX(0px)", offset: 0.75 },
            { transform: "rotate(0deg) translateX(0px)" },
          ],
          {
            duration: 1500,
            delay: i * 260,
            easing: "ease-in-out",
            fill: "none",
          },
        );
      });
    window.setTimeout(() => {
      active -= 1;
    }, 2600);
    return true;
  };

  // One stray arrow: pick two random points on the stage (far
  // enough apart to read as a flight), draw one arrow into the
  // #stray-arrows overlay, and fly it along a shallow quadratic
  // arc — sampled into WAAPI keyframes so the head stays on the
  // tangent — fading in at the loose end and out at the target
  // end, then remove it. Display-layer only: the overlay is
  // aria-hidden and pointer-events: none, and the engine never
  // reads it.
  const playStrayArrow = (): boolean => {
    const svg = root.querySelector<SVGSVGElement>("#stray-arrows");
    const stage = root.querySelector<HTMLElement>(".stage");
    if (!svg || !stage) return false;
    const rect = stage.getBoundingClientRect();
    if (rect.width < 140 || rect.height < 140) return false;
    const margin = 18;
    const pick = () => ({
      x: margin + Math.random() * (rect.width - margin * 2),
      y: margin + Math.random() * (rect.height - margin * 2),
    });
    const from = pick();
    let to = pick();
    const minDist = Math.min(250, rect.width * 0.5);
    for (let i = 0; i < 6; i += 1) {
      if (Math.hypot(to.x - from.x, to.y - from.y) >= minDist) break;
      to = pick();
    }
    const dist = Math.hypot(to.x - from.x, to.y - from.y);
    if (dist < 60) return false;
    // Control point: the midpoint lifted against gravity, so
    // the arrow rises a little and settles onto its target.
    const cx = (from.x + to.x) / 2;
    const cy = (from.y + to.y) / 2 - dist * (0.07 + Math.random() * 0.07);
    const NS = "http://www.w3.org/2000/svg";
    const g = document.createElementNS(NS, "g");
    g.setAttribute("class", "stray-arrow");
    const shaft = document.createElementNS(NS, "line");
    shaft.setAttribute("x1", "-17");
    shaft.setAttribute("y1", "0");
    shaft.setAttribute("x2", "9");
    shaft.setAttribute("y2", "0");
    shaft.setAttribute("stroke", "#7a5230");
    shaft.setAttribute("stroke-width", "2.4");
    shaft.setAttribute("stroke-linecap", "round");
    const fletchTop = document.createElementNS(NS, "polygon");
    fletchTop.setAttribute("points", "-17,0 -9.5,-4.6 -7.5,0");
    fletchTop.setAttribute("fill", "#b8402a");
    const fletchBottom = document.createElementNS(NS, "polygon");
    fletchBottom.setAttribute("points", "-17,0 -9.5,4.6 -7.5,0");
    fletchBottom.setAttribute("fill", "#93331f");
    const head = document.createElementNS(NS, "polygon");
    head.setAttribute("points", "9,-3.6 19,0 9,3.6");
    head.setAttribute("fill", "#d9dee3");
    g.append(shaft, fletchTop, fletchBottom, head);
    svg.appendChild(g);
    const steps = 16;
    const frames: Keyframe[] = [];
    for (let i = 0; i <= steps; i += 1) {
      const t = i / steps;
      const mt = 1 - t;
      const x = mt * mt * from.x + 2 * mt * t * cx + t * t * to.x;
      const y = mt * mt * from.y + 2 * mt * t * cy + t * t * to.y;
      const dx = 2 * mt * (cx - from.x) + 2 * t * (to.x - cx);
      const dy = 2 * mt * (cy - from.y) + 2 * t * (to.y - cy);
      const deg = (Math.atan2(dy, dx) * 180) / Math.PI;
      frames.push({
        transform:
          `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) ` +
          `rotate(${deg.toFixed(1)}deg)`,
        opacity: t < 0.1 ? t / 0.1 : t > 0.88 ? (1 - t) / 0.12 : 1,
        offset: t,
      });
    }
    active += 1;
    let freed = false;
    const done = () => {
      if (freed) return;
      freed = true;
      g.remove();
      active -= 1;
    };
    const anim = g.animate(frames, {
      duration: Math.max(650, Math.min(1250, dist * 1.7)),
      easing: "cubic-bezier(.35,.55,.65,1)",
      fill: "both",
    });
    anim.onfinish = done;
    anim.oncancel = done;
    return true;
  };

  const tick = () => {
    window.setTimeout(tick, 2400 + Math.random() * 2000);
    if (stageBusy() || active >= MAX_ACTIVE) return;
    const roll = Math.random();
    if (roll < 0.24) {
      if (!playFigureIdle("idle-swing")) playGust();
    } else if (roll < 0.42) {
      if (!playFigureIdle("idle-look")) playGust();
    } else if (roll < 0.54) {
      playGust();
    } else if (roll < 0.74) {
      if (!playStrayArrow()) playGust();
    } else {
      playGust();
    }
  };
  window.setTimeout(tick, 1800);
}

// Resident fauna (the user's ruling, 2026-12-01): the bird and
// the squirrel are always on screen and never fade out; they
// roam freely across the whole stage. The markup is one SVG
// (#fauna in gameMarkup.ts) on the same nature layer as the
// stray arrows; its viewBox (472×560) is the stage's design
// size, and positions here are viewBox units, scaled by the
// browser. Each resident keeps walking on its own loop, outside
// the idle scheduler's event budget: the bird glides from point
// to point anywhere on the stage (a shallow arc, kept off the
// tangent like the stray arrows), the squirrel hops between
// the bush bands at the two fields' feet and sometimes pauses
// to dip its head — the shared "drink" head motion, reused from
// the watering spot they used to visit. Facing follows the
// direction of travel (the drawings face right by default).
// Opacity is never touched. Display-layer only: aria-hidden,
// pointer-events: none, and the engine never reads it. Under
// prefers-reduced-motion nothing is scheduled and both
// residents simply stay where the markup put them.
let faunaInstalled = false;
function installFauna(root: HTMLElement) {
  if (faunaInstalled) return;
  const svg = root.querySelector<SVGSVGElement>("#fauna");
  if (!svg) return;
  faunaInstalled = true;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reduced.matches) return;
  const W = 472;
  const H = 560;
  type Resident = {
    el: SVGGraphicsElement;
    home: { x: number; y: number };
    cur: { x: number; y: number };
    pick: () => { x: number; y: number };
    speed: number;
    lift: number;
    rest: [number, number];
    dipEvery: number;
  };
  const rand = (a: number, b: number) => a + Math.random() * (b - a);
  const residents: Resident[] = [];
  const bird = svg.querySelector<SVGGraphicsElement>("#fauna-bird");
  if (bird) {
    residents.push({
      el: bird,
      home: { x: 118, y: 132 },
      cur: { x: 118, y: 132 },
      pick: () => ({ x: rand(36, W - 70), y: rand(34, H - 120) }),
      speed: 62,
      lift: 0.16,
      rest: [2600, 7000],
      dipEvery: 3,
    });
  }
  const squirrel = svg.querySelector<SVGGraphicsElement>("#fauna-squirrel");
  if (squirrel) {
    // The bush bands sit at the feet of the two fields: the
    // opponent's band just under the opponent's HP row (upper
    // area), the player's band just above the player's HP row
    // (lower area). The squirrel hops between points on those
    // two bands.
    const bands = [118, 442];
    residents.push({
      el: squirrel,
      home: { x: 300, y: bands[1] ?? 442 },
      cur: { x: 300, y: bands[1] ?? 442 },
      pick: () => ({
        x: rand(30, W - 78),
        y: (bands[Math.floor(Math.random() * bands.length)] ?? 442) +
          rand(-3, 3),
      }),
      speed: 95,
      lift: 0.05,
      rest: [1800, 5200],
      dipEvery: 2,
    });
  }
  residents.forEach((r) => {
    r.el.setAttribute(
      "transform",
      `translate(${r.home.x} ${r.home.y})`,
    );
    let legs = 0;
    const step = () => {
      if (document.hidden) {
        window.setTimeout(step, 3000);
        return;
      }
      const from = { ...r.cur };
      let to = r.pick();
      for (let i = 0; i < 6; i += 1) {
        if (Math.hypot(to.x - from.x, to.y - from.y) >= 60) break;
        to = r.pick();
      }
      const dist = Math.hypot(to.x - from.x, to.y - from.y);
      if (dist < 24) {
        window.setTimeout(step, 1200);
        return;
      }
      const cx = (from.x + to.x) / 2;
      const cy = (from.y + to.y) / 2 - dist * r.lift;
      const flip = to.x < from.x ? -1 : 1;
      const steps = 18;
      const frames: Keyframe[] = [];
      for (let i = 0; i <= steps; i += 1) {
        const t = i / steps;
        const mt = 1 - t;
        const x = mt * mt * from.x + 2 * mt * t * cx + t * t * to.x;
        const y = mt * mt * from.y + 2 * mt * t * cy + t * t * to.y;
        frames.push({
          transform:
            `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) ` +
            `scale(${flip}, 1)`,
          offset: t,
        });
      }
      legs += 1;
      const anim = r.el.animate(frames, {
        duration: Math.max(1400, Math.min(9000, (dist / r.speed) * 1000)),
        easing: "ease-in-out",
        fill: "both",
      });
      let chained = false;
      const next = () => {
        if (chained) return;
        chained = true;
        r.cur = to;
        if (legs % r.dipEvery === 0) {
          r.el.classList.add("fauna-dip");
          window.setTimeout(() => r.el.classList.remove("fauna-dip"), 3000);
        }
        window.setTimeout(step, rand(r.rest[0], r.rest[1]));
      };
      anim.onfinish = next;
      anim.oncancel = next;
    };
    window.setTimeout(step, rand(600, 2400));
  });
}

// Menu popup: everything that used to sit below the mat (choice
// panel, log, shared deck/discard info, controls, volume panel)
// now lives inside #menu-popup, a fixed overlay that starts
// hidden. This shell-side installer owns only the overlay's
// open/close and one first-press sound gate; every control inside
// the popup keeps the engine's own wiring (the engine addresses
// them by id, wherever they sit). Open: the メニュー button
// (#btn-menu, built into the player's HP row at the right end of
// its heading row, directly above the right end of the HP bar —
// the same built-in small-button pattern as the mute copy in the
// opponent's HP row). Close: the popup's 閉じる button, a tap on
// the dimmed backdrop outside the panel, or Escape. The button
// toggles, so a second press closes the popup again.
//
// First-press unmute gate (the user's rule): the game starts
// muted. The FIRST press of either the メニュー button or either
// mute button (#btn-mute / #btn-mute-copy), whichever comes first,
// lifts the mute on that press; from then on every button behaves
// normally (mute buttons toggle, the menu button opens/closes).
// A mute button's first press unmutes through the engine's own
// toggle, so the gate only has to act when the menu button is
// pressed first: it then clicks the mute copy, whose engine
// handler performs the exact same unmute (and BGM restart) as a
// direct press. The gate fires once per page load and never
// re-arms; the synthetic click it dispatches re-enters this same
// listener with the gate already spent, so nothing double-fires.
// Display-layer only: it reads the mute button's aria-pressed
// (which the engine keeps synced) and dispatches one click.
let menuPopupInstalled = false;
let menuPopupOpener: (() => void) | null = null;
let menuPopupChoicesOpener: ((system?: string | null) => void) | null =
  null;
let menuPopupCloser: (() => void) | null = null;
function installMenuPopup(root: HTMLElement) {
  if (menuPopupInstalled) return;
  menuPopupInstalled = true;
  let gateSpent = false;
  // The archetype systems' presentation titles (the same set
  // installArchetypePopup watches). The two popup forms divide
  // the choice panel by this line, per the user's ruling: the
  // full menu shows the normal set's choices and never a system's
  // (those belong to the system's own popup), and the archetype
  // form shows only that system's choices.
  const SYS_TITLE = /錬成|供物|入替の触媒|即時起動/;
  const titleNow = () =>
    root.querySelector("#choice-title")?.textContent ?? "";

  // Two ways to open the same overlay: the full menu (the メニュー
  // button) and the archetype form (installArchetypePopup), which
  // shows ONLY that system's choices — the popup then carries the
  // .choices-only class and game.css hides everything in the panel
  // except the choice panel (log, deck info, controls, and sound
  // panel stay in the DOM with the engine's wiring, just not
  // shown). Any close, and any full-menu open, clears the class.
  // The full menu's title row carries a 閉じる button at its
  // right end (the user's later ruling, menu form only); the
  // archetype form shows no title row at all (game.css hides
  // the head in .choices-only), so it has no close button —
  // closing it is the facility re-tap that cancels the mode
  // (installArchetypePopup closes it with the mode). A backdrop
  // tap, the メニュー toggle, or Escape also closes the menu.
  // While a system presentation is live, the full menu carries
  // .sys-live and game.css hides its choice panel: the system's
  // choices are the system popup's business, and the menu keeps
  // the normal set's choices only.
  // The archetype form must never cover the alchemy tower, so a
  // re-tap on the tower can always cancel the mode: opening it
  // measures the fixtures band's top into --band-top (game.css
  // caps the panel's height above the band) and the overlay lets
  // taps pass through everywhere except the panel itself.
  const setOpenMode = (
    open: boolean,
    choicesOnly: boolean,
    system?: string | null,
  ) => {
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    if (popup) {
      popup.hidden = !open;
      popup.classList.toggle("choices-only", open && choicesOnly);
      // Which system's popup this is (the facility that opened
      // it): game.css uses .for-offering / .for-alchemy to keep
      // the OTHER system's choices — and the plain hand plays —
      // out of a mixed list shown in this form, so the offering
      // altar's popup holds offering choices only (the user's
      // report: unrelated content was in the 儀式台 popup).
      popup.classList.toggle(
        "for-offering",
        open && choicesOnly && system === "offering",
      );
      popup.classList.toggle(
        "for-alchemy",
        open && choicesOnly && system === "alchemy",
      );
      popup.classList.toggle(
        "sys-live",
        open && !choicesOnly && SYS_TITLE.test(titleNow()),
      );
      if (open && choicesOnly) {
        const band = root.querySelector<HTMLElement>(".fixtures-band");
        if (band) {
          popup.style.setProperty(
            "--band-top",
            `${band.getBoundingClientRect().top}px`,
          );
        }
      }
    }
    const btn = root.querySelector<HTMLElement>("#btn-menu");
    if (btn) btn.setAttribute("aria-expanded", String(open));
  };
  const setOpen = (open: boolean) => setOpenMode(open, false);
  menuPopupOpener = () => setOpen(true);
  menuPopupChoicesOpener = (system?: string | null) =>
    setOpenMode(true, true, system ?? null);
  menuPopupCloser = () => setOpen(false);
  // Keep .sys-live in step with the live presentation while the
  // full menu is open (a system presentation can be pending when
  // the menu opens, and the title is the engine's own sign).
  let lastTitle = "";
  const syncSysLive = () => {
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    if (!popup || popup.hidden || popup.classList.contains("choices-only")) {
      return;
    }
    const title = titleNow();
    if (title === lastTitle) return;
    lastTitle = title;
    popup.classList.toggle("sys-live", SYS_TITLE.test(title));
  };
  // The division also runs INSIDE the mixed presentations (the
  // user's corrected ruling: what leaves the menu is only the
  // popup-side systems' choices). The main list (title "") and
  // the free-action list mix both kinds in one panel: the
  // systems' entries — 錬成する / 単独錬成 / 起動： (alchemy
  // activations) / フリー起動 (sulfur free activations) /
  // 供物を生成： / 神の招来： / 保管棚へ移す：, plus the offering
  // cards' own actions, whose names carry ：供物× — are tagged
  // .sys-choice, and game.css hides them in the full menu only.
  // Hand plays (…を出す（N番）) are never tagged: the hand's
  // choices stay in the list by the standing rule. The buttons
  // stay in the DOM, so the engine's facility taps (which click
  // the registered start / activation / generation buttons
  // programmatically) work exactly as before — only their
  // visibility in the full menu changes. System presentations
  // (titles 錬成：… etc.) are not tagged: there .sys-live
  // already keeps the full menu's panel out.
  // The same tagging also splits the two systems from each
  // other (.alc-choice / .off-choice), and the popup carries
  // .list-mixed while a mixed presentation is live: the
  // archetype (choices-only) form uses both to show ONLY the
  // choices of the system whose facility opened it — tapping
  // the altar leaves the presentation itself untouched (the
  // offering mode is a hand-tap mapping over the main list),
  // so without this the 儀式台 popup showed the whole main
  // list, alchemy entries and hand plays included (the user's
  // report). In a system presentation nothing is tagged and
  // .list-mixed is off, so the filter never touches a list
  // that already belongs to one system.
  const ALC_NAME =
    /^(錬成する|単独錬成|起動：|フリー起動|保管棚へ移す：)/;
  const OFF_NAME = /^(供物を生成：|神の招来：)/;
  const tagSystemChoices = () => {
    const list = root.querySelector<HTMLElement>("#choice-list");
    if (!list) return;
    const title = titleNow();
    const mixed = title === "" || title.startsWith("フリーアクション");
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    if (popup) popup.classList.toggle("list-mixed", mixed);
    list.querySelectorAll<HTMLElement>(".choice-btn").forEach((b) => {
      let alc = false;
      let off = false;
      if (mixed) {
        const name =
          b.querySelector(".choice-name")?.textContent ??
          b.textContent ??
          "";
        if (!/を出す（/.test(name)) {
          alc = ALC_NAME.test(name);
          off = OFF_NAME.test(name) || name.includes("：供物×");
        }
      }
      b.classList.toggle("alc-choice", alc);
      b.classList.toggle("off-choice", off);
      b.classList.toggle("sys-choice", alc || off);
      // 主行動へ進む belongs to neither system: it is the
      // free-action presentation's own proceed control, and
      // the archetype popup can still be open when that
      // presentation arrives (it stays open across the turn).
      // Hiding it would leave the popup with no way forward,
      // so the per-system filter always lets it through.
      b.classList.toggle(
        "flow-choice",
        mixed && (b.textContent ?? "").includes("主行動へ進む"),
      );
    });
  };
  const sysObserver = new MutationObserver(() => {
    window.requestAnimationFrame(() => {
      syncSysLive();
      tagSystemChoices();
    });
  });
  sysObserver.observe(root, {
    childList: true,
    subtree: true,
    characterData: true,
  });

  root.addEventListener("click", (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    const menuBtn = t.closest<HTMLElement>("#btn-menu");
    const muteBtn = t.closest<HTMLElement>("#btn-mute, #btn-mute-copy");
    if (!gateSpent && (menuBtn || muteBtn)) {
      gateSpent = true;
      if (menuBtn) {
        const mute = root.querySelector<HTMLElement>(
          "#btn-mute-copy, #btn-mute",
        );
        if (mute && mute.getAttribute("aria-pressed") === "true") {
          mute.click();
        }
      }
    }
    if (t.closest<HTMLElement>("#btn-menu-close")) {
      setOpen(false);
      return;
    }
    if (menuBtn) {
      const popup = root.querySelector<HTMLElement>("#menu-popup");
      setOpen(popup ? popup.hidden : true);
      return;
    }
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    if (popup && t === popup) setOpen(false);
  });
  root.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") setOpen(false);
  });
}

// Alchemy / offering choice popup (the user's report: the
// alchemy and offering systems' choice popup never came out).
// The grammar the user fixed for every archetype is "tap the
// facility → the display switches to the choices in a popup".
// The alchemy tower and the offering altar do engage their
// systems on a tap (modes, arrows, and tap marks all fire), but
// the choices themselves live in the choice panel inside the
// menu popup — which stayed closed, so the player saw arrows
// and nothing to choose from: the popup never came out. This
// The popup it opens is the archetype form of the menu popup:
// ONLY that system's choices are shown (the user's ruling —
// the archetype popup holds its own choices and nothing else:
// no log, no deck info, no controls, no sound panel; see
// installMenuPopup's choices-only mode). "Only that system's
// choices" also holds inside a mixed list: the altar tap does
// not change the presentation (offering mode is a hand-tap
// mapping over the main list), so the opener is told which
// facility was tapped and installMenuPopup's per-system tags
// keep the other system's entries and the hand plays out of
// the popup (the user's report: the 儀式台 popup contained
// content unrelated to offerings). This
// installer completes the grammar on the shell side:
// - When a tap on the player's tower / altar (any cauldron or
//   the offering cell in #my-fixtures) actually engages the
//   system — read back from the engine's own signs after the
//   tap: the mode arrows are shown, a fixture cell carries
//   .kama-active, or the live choice title is an alchemy /
//   offering one — the menu popup (which holds the choice
//   panel) opens if it is closed, so the choices are in front
//   of the player. A tap that engages nothing (a dead tap, or
//   the re-tap that cancels a mode) opens nothing.
// - While an alchemy / offering flow continues, its later
//   presentations (choose a cauldron, choose materials, the
//   success confirmation, the catalyst swap) carry titles that
//   only occur inside those systems; if such a presentation
//   arrives while the popup is closed (the player closed it
//   mid-flow), it opens again for that decision. Ordinary turn
//   presentations never carry those titles, so nothing opens
//   uninvited during normal play.
// The popup itself obeys the user's fixed grammar (game.css
// carries the rules): it holds no cancel choice (the engine's
// .choice-btn.cancel options are not shown in this form) and no
// close button — cancelling is re-tapping the facility, which
// the tap handler below also uses to close the popup with the
// mode — and it never covers the alchemy tower (panel height
// capped above the fixtures band, taps pass through the
// backdrop), so that re-tap is always available.
// Display-layer only: it reads classes, titles, and visibility
// the engine already writes, and opens the shell's own popup
// through the opener installMenuPopup registered. It clicks
// nothing and resolves no choice.
let archetypePopupInstalled = false;
function installArchetypePopup(root: HTMLElement) {
  if (archetypePopupInstalled) return;
  archetypePopupInstalled = true;
  const SYS_TITLE = /錬成|供物|入替の触媒|即時起動/;
  const popupOpen = () => {
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    return !!popup && !popup.hidden;
  };
  // The system whose facility opened the popup rides along to
  // the opener, so the popup can hold that system's choices
  // only (installMenuPopup's .for-offering / .for-alchemy).
  const openPopup = (system?: string | null) => {
    if (!popupOpen() && menuPopupChoicesOpener) {
      menuPopupChoicesOpener(system ?? null);
    }
  };
  const titleNow = () =>
    root.querySelector("#choice-title")?.textContent ?? "";
  const engaged = (): boolean => {
    if (SYS_TITLE.test(titleNow())) return true;
    const arrows = root.querySelector<HTMLElement>("#alchemy-arrows");
    if (
      arrows &&
      arrows.style.display !== "none" &&
      arrows.innerHTML.length > 0
    ) {
      return true;
    }
    return !!root.querySelector("#my-fixtures .kama-active");
  };
  root.addEventListener("click", (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    if (!t.closest("#my-fixtures .kama")) return;
    // Which facility was tapped decides which system's popup
    // this is: the altar （儀式台） opens the offering popup,
    // any cauldron / shelf cell the alchemy one.
    const tappedSystem = t.closest(".offering-box[data-altar]")
      ? "offering"
      : "alchemy";
    // Let the engine's own tap handlers run first; the signs
    // they leave (mode, arrows, marks, new title) are what the
    // check reads.
    window.setTimeout(() => {
      if (engaged()) {
        openPopup(tappedSystem);
      } else {
        // A tap that engages nothing while the archetype popup
        // is open is the re-tap that cancels the mode (or a dead
        // tap on another vessel): the popup's job ends with the
        // mode, so it closes too. There is no close button and
        // no cancel choice in the popup — leaving is this
        // re-tap, per the user's fixed grammar.
        const popup = root.querySelector<HTMLElement>("#menu-popup");
        if (
          popup &&
          !popup.hidden &&
          popup.classList.contains("choices-only") &&
          menuPopupCloser
        ) {
          menuPopupCloser();
        }
      }
    }, 180);
  });
  let lastTitle = "";
  const checkTitle = () => {
    const title = titleNow();
    if (title === lastTitle) return;
    lastTitle = title;
    if (SYS_TITLE.test(title)) {
      // A reopened popup belongs to the system its title names
      // (only 供物 titles are the offering system's; 錬成 /
      // 入替の触媒 / 即時起動 are the alchemy system's).
      openPopup(/供物/.test(title) ? "offering" : "alchemy");
    }
  };
  const observer = new MutationObserver(() => {
    window.requestAnimationFrame(checkTitle);
  });
  observer.observe(root, {
    childList: true,
    subtree: true,
    characterData: true,
  });
}

// Pocket cancel forwarding: during the shield prompt the engine
// marks the player's shield bundles .shield-guide-cancel and
// resolves a tap inside a bundle as "cancel" (it clicks the
// take-the-damage choice button). Bundles that sit in a facility
// (pocket) have no drawn face, so the engine's in-face
// 「キャンセル」 label is invisible there; game.css instead shows
// the label on the facility itself and makes the facility
// tappable for exactly that state. This forwarder completes the
// wiring: a tap on the facility (outside the bundle face itself,
// which the engine already handles) is re-dispatched as a click
// on the marked bundle face inside it, so the engine's own
// bundle-tap = cancel path runs unchanged — the same result as
// the existing cancel grammar, display/wiring layer only.
let pocketCancelInstalled = false;
function installPocketCancel(root: HTMLElement) {
  if (pocketCancelInstalled) return;
  pocketCancelInstalled = true;
  root.addEventListener("click", (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    if (t.closest(".fcard")) return;
    const pocket = t.closest<HTMLElement>(".buff-pocket");
    if (!pocket) return;
    const bundle = pocket.querySelector<HTMLElement>(
      ".fcard.shield-guide-cancel",
    );
    if (bundle) bundle.click();
  });
}

// Pocket tap-source forwarding: the counterpart of the pocket
// cancel forwarding above, for the target-mode sources that live
// in a facility — above all the hand-pushed cannon (《対策》 in
// the black pocket). The engine's grammar is "tap the source
// card → arrows appear → tap the target", and it works for the
// wall because the wall's scenes carry their own facility-level
// wiring (the cancel forwarding above, the guide marks on the
// drawn origin face). The cannon had none: its face is never
// drawn and sits at the pocket's left edge as a bare tap target,
// while the building the player actually aims at is the mat
// painting in the middle of the pocket — so pressing the cannon
// hit nothing and no arrow ever appeared (the user's report:
// at ×1, in the player's action phase, no arrow toward the
// opponent, unlike the wall). This forwarder completes the
// wiring the same way the cancel one does: while the engine has
// a live target-mode source marked inside one of the player's
// own pockets (.tap-src, or .tap-active once the mode is open),
// a tap on that facility outside the face itself is
// re-dispatched as a click on the marked face, so the engine's
// own field-tap delegation enters/leaves target mode and draws
// the arrows exactly as a direct face tap would. Nothing is
// shown unless the facility is pressed: with no live prompt no
// face carries the mark and the tap passes through as before,
// and the arrows themselves appear only inside the engine's
// press-driven target mode — never on presentation (that is
// the difference from the wall's guide arrows, per the user's
// ruling). Display/wiring layer only.
let pocketTapSourceInstalled = false;
function installPocketTapSource(root: HTMLElement) {
  if (pocketTapSourceInstalled) return;
  pocketTapSourceInstalled = true;
  root.addEventListener("click", (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    if (t.closest(".fcard")) return;
    const pocket = t.closest<HTMLElement>("#my-field .buff-pocket");
    if (!pocket) return;
    const src = pocket.querySelector<HTMLElement>(
      ".fcard.tap-src, .fcard.tap-active",
    );
    if (src) src.click();
  });
}

// Opponent-field choice popup: the shared foundation for every
// archetype's opponent-field operations (the user's grammar,
// 2026-12-01). The problem it solves: when a choice needs a target
// on the opponent's field, the engine's path is "tap the source
// card → arrows appear → tap the target face" — but the opponent's
// field is far and small, so its faces carry almost no readable
// visual information to aim at. So while the engine's target mode
// is live, this shell-side display layer switches the opponent's
// field wholesale (#opp-choice-popup, a child of #opp-field that
// covers it entirely) to a "what you can do" display: the current
// prompt sentence (mirrored from #choice-title) plus one large
// choice row per opponent-side target the engine has marked
// .tap-target — opponent field cards, opponent pocket (facility)
// faces, and opponent fixtures cells (cauldrons / shelves in the
// shared band). Pressing a row clicks the marked target element
// itself, so the engine's own field-tap delegation resolves it to
// the exact same choice button as a direct tap on the face: no
// processing lives here, only the display and the press path.
// The grammar is the established one, unchanged: the popup holds
// NO cancel or close choice — leaving target mode is still
// re-tapping the source card/facility (on the player's own field,
// never covered by the popup), and picking a row resolves the
// choice, at which point the engine clears the marks and this
// watcher hides the popup. Targets on the player's own side are
// not listed (their faces stay visible and tappable as before),
// and opponent targets the engine does not mark as field-tappable
// (grouped members inside a bundle, multi-part vessels) stay
// reachable through the menu's choice list exactly as before.
// The mechanism keys only on the engine's generic target marks —
// it names no card, archetype, or mechanic — so any present or
// future archetype whose choices target the opponent's field
// through the same showChoices/tap path gets this popup as the
// common foundation. Display-layer only: it reads classes and
// text the engine already writes and clicks elements the engine
// already wired.
let oppChoicePopupInstalled = false;
function installOppChoicePopup(root: HTMLElement) {
  if (oppChoicePopupInstalled) return;
  oppChoicePopupInstalled = true;
  // The popup elements are resolved lazily inside every scan:
  // like the other shell installers, this runs before the game
  // markup is written into the container, and the observer's
  // first passes simply find nothing until it exists.
  const popupEls = () => {
    const popup = root.querySelector<HTMLElement>("#opp-choice-popup");
    const titleEl = root.querySelector<HTMLElement>("#opp-choice-title");
    const listEl = root.querySelector<HTMLElement>("#opp-choice-list");
    return popup && titleEl && listEl ? { popup, titleEl, listEl } : null;
  };

  const FACILITY_OF_POCKET: Record<string, string> = {
    red: "武器庫",
    white: "木材の壁",
    black: "手押し砲台",
  };
  const norm = (s: string | null | undefined): string =>
    (s ?? "").replace(/\s+/g, " ").trim();

  type OppRow = {
    main: string;
    sub: string;
    target: HTMLElement;
  };

  // The opponent-side targets of the live target mode, in field
  // (document) order, each described from its own element: a card
  // face gives its field name (the nickname the field itself
  // shows) plus its ×N count and where it sits (a facility name
  // for pocket faces); a fixtures cell gives its vessel (opponent
  // cauldron / shelf, numbered as the engine numbers them, or the
  // opponent's altar) plus the cell's own text (its name and
  // contents), which is the readable information the band's
  // hidden cells cannot show. Every vessel row's name carries
  // its ownership （相手の…): the same vessel words name the
  // player's own vessels in the menu's choice list, where the
  // shell marks them 自分の… instead (installVesselOwnership),
  // so the two sides never read as the same name.
  const collectRows = (): OppRow[] => {
    const rows: OppRow[] = [];
    root
      .querySelectorAll<HTMLElement>(
        "#opp-cards .fcard.tap-target, " +
          "#opp-field .buff-pocket .fcard.tap-target, " +
          "#opp-fixtures .kama.tap-target",
      )
      .forEach((el) => {
        if (el.classList.contains("kama")) {
          const cIdx = el.getAttribute("data-cauldron-idx");
          const sIdx = el.getAttribute("data-shelf-idx");
          // Ownership is part of every vessel row's name, the
          // altar included: the altar cell carries neither a
          // cauldron nor a shelf index, so without its own case
          // it would fall through and be misread as a shelf.
          const main =
            cIdx != null
              ? `相手の釜${Number(cIdx) + 1}`
              : sIdx != null
                ? `相手の保管棚${Number(sIdx) + 1}`
                : "相手の祭壇";
          let detail = norm(el.textContent);
          if (detail.length > 72) detail = `${detail.slice(0, 72)}…`;
          rows.push({ main, sub: detail, target: el });
          return;
        }
        let main =
          norm(el.querySelector(".fc-name")?.textContent) ||
          norm(el.getAttribute("aria-label")) ||
          "相手のカード";
        let count = norm(el.querySelector(".fc-count")?.textContent);
        if (!count) {
          const ids = el.getAttribute("data-card-ids");
          const n = ids ? ids.split(",").length : 1;
          if (n > 1) count = `×${n}`;
        }
        if (count) main += ` ${count}`;
        const pocket = el.closest<HTMLElement>(".buff-pocket");
        const place = pocket
          ? `相手の${FACILITY_OF_POCKET[pocket.dataset.pocket ?? ""] ?? "施設"}`
          : "相手の場";
        rows.push({ main, sub: place, target: el });
      });
    return rows;
  };

  let lastTargets: HTMLElement[] = [];
  let lastTitle = "";
  let scheduled = false;
  const scan = () => {
    scheduled = false;
    const els = popupEls();
    if (!els) return;
    const { popup, titleEl, listEl } = els;
    const rows = collectRows();
    if (rows.length === 0) {
      if (!popup.hidden) popup.hidden = true;
      lastTargets = [];
      lastTitle = "";
      return;
    }
    const title = norm(root.querySelector("#choice-title")?.textContent);
    const targets = rows.map((r) => r.target);
    const unchanged =
      !popup.hidden &&
      title === lastTitle &&
      targets.length === lastTargets.length &&
      targets.every((el, i) => el === lastTargets[i]);
    if (unchanged) return;
    lastTargets = targets;
    lastTitle = title;
    titleEl.textContent = title;
    listEl.innerHTML = "";
    rows.forEach((r) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "choice-btn ocp-row";
      const name = document.createElement("span");
      name.className = "choice-name";
      name.textContent = r.main;
      b.appendChild(name);
      if (r.sub) {
        const sub = document.createElement("span");
        sub.className = "choice-sub";
        sub.textContent = r.sub;
        b.appendChild(sub);
      }
      b.setAttribute("aria-label", `${r.main}を選ぶ`);
      b.addEventListener("click", () => {
        r.target.click();
      });
      listEl.appendChild(b);
    });
    popup.hidden = false;
  };
  const schedule = () => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(scan);
    }
  };
  // Target marks are class changes (refreshTargetTapMarks), and
  // the faces/cells themselves are childList changes; watch both.
  // The scan is idempotent and rebuilds only when the target set
  // (by element identity) or the prompt sentence actually changed,
  // so the watcher's own popup writes settle immediately.
  const observer = new MutationObserver(schedule);
  observer.observe(root, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ["class"],
  });
  schedule();
}

// Alchemy material choices framed as "what could happen"
// (the user's 2026-12-01 direction): alchemy's second material
// is the top of the shared deck, so picking a material by name
// alone — "which card do I use?" — hides everything that
// matters. While the engine's material-choice panel is up
// (title 「錬成：素材にする手札を選んでください」), this
// installer adds, to each material button, the outcomes that
// material can produce: for every color formula the drawn card
// could have (grouped by the drawn card's tier — basic / upper
// / transcendent), the thing the color formula yields, or the
// failure when the two materials' attribute counts reach 5.
// The table below restates the engine's own color-formula
// judgment (judgeByColors) purely to DESCRIBE outcomes; it
// decides nothing, and the engine's buttons, processing,
// numbers, and rules are untouched — the span is display only,
// inserted before the button's existing effect-text sub. The
// stock check （錬成待機） is not visible from the display
// layer, so outcomes are stated as possibilities, exactly as
// the user framed them （起こり得る結果）.
// Vessel ownership in the choice list (the test-play report:
// rows naming a cauldron or shelf did not say whose it was).
// The choice panel's vessel rows come in two families. The
// opponent's vessels are answered in the opponent-field popup,
// whose rows already carry 相手の… (installOppChoicePopup). The
// rows in THIS list are always the player's own vessels — the
// cauldron choice （錬成：釜を選んでください, names 「釜1」/
// 「釜2（第二の釜）」) and the activation / shelf-move rows whose
// sub names the vessel the item sits in （釜1。/ 釜1の付属物。/
// 保管棚1の中身を… / 満杯の釜1から保管棚1へ移す) — but nothing
// in their text said so, and the same words （釜・保管棚） name
// the opponent's vessels elsewhere, so the two sides read as
// one. This installer marks the ownership in the text itself:
// every own-vessel reference in a row's name or sub gains
// 自分の, so the list reads 自分の釜 / 自分の保管棚 against the
// popup's 相手の釜 / 相手の保管棚 / 相手の祭壇. Display layer
// only: it rewrites text nodes of rows the engine rendered;
// the engine resolves a press through the button element
// itself, never through its text, so no processing, wiring,
// or choice changes. The rewrites are anchored at the start
// of the name / sub and cannot match their own output, so
// rescans settle immediately.
let vesselOwnershipInstalled = false;
function installVesselOwnership(root: HTMLElement) {
  if (vesselOwnershipInstalled) return;
  vesselOwnershipInstalled = true;

  const NAME_RE = /^釜(\d+)(（第二の釜）)?$/;
  const markSub = (text: string): string =>
    text
      .replace(
        /^満杯の釜(\d+)から保管棚(\d+)へ移す/,
        "満杯の自分の釜$1から自分の保管棚$2へ移す",
      )
      .replace(/^釜(\d+)(の付属物)?(?=。|の中身を)/, "自分の釜$1$2")
      .replace(/^保管棚(\d+)(?=。|の中身を)/, "自分の保管棚$1");

  let scheduled = false;
  const scan = () => {
    scheduled = false;
    const list = root.querySelector("#choice-list");
    if (!list) return;
    list.querySelectorAll<HTMLElement>(".choice-btn").forEach((btn) => {
      const nameEl = btn.querySelector(".choice-name");
      if (nameEl) {
        const m = NAME_RE.exec(nameEl.textContent ?? "");
        if (m) nameEl.textContent = `自分の釜${m[1]}${m[2] ?? ""}`;
      }
      // The engine's own sub only: the outcome installers add
      // their display spans under the same .choice-sub class
      // with their own marker classes, and their texts are not
      // vessel references.
      const subEl = btn.querySelector(
        ".choice-sub:not(.alchemy-outcomes):not(.offering-outcomes)",
      );
      if (subEl) {
        const before = subEl.textContent ?? "";
        const after = markSub(before);
        if (after !== before) subEl.textContent = after;
      }
    });
  };
  const schedule = () => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(scan);
  };
  const observer = new MutationObserver(schedule);
  observer.observe(root, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  schedule();
}

// The facility popup's cancel sign stays up for the whole
// popup (the test-play report: in some popup states no cancel
// sign was anywhere). game.css draws the 「キャンセル」 mat
// lettering beside the facility while its cell carries the
// engine's .kama-active mark — the tower's right for the
// alchemy tower, the stone table's left for the offering
// altar — but a facility popup also sits open in states where
// no cell is active: the cauldron choice (no vessel picked
// yet), the instant-activation confirmation after a successful
// alchemy, the catalyst swap, the summon's target choice.
// In those states the mode — and its re-tap-to-cancel grammar —
// is still live and the popup is still the facility's, yet the
// sign was gone. This installer mirrors the popup's own state
// (open, archetype form, which system) onto the shell root as
// .fac-popup-alchemy / .fac-popup-offering, and game.css shows
// the same lettering, at the same decided positions, under
// those classes too. Nothing about the grammar changes: no
// cancel or close choice is added to the popup, closing is
// still the facility re-tap, and the wall's sign (above the
// facility, shown for the whole shield prompt) is untouched.
// Display layer only: it reads the popup's hidden flag and
// classes the shell itself sets, and toggles two classes.
let facilityCancelSignsInstalled = false;
function installFacilityCancelSigns(root: HTMLElement) {
  if (facilityCancelSignsInstalled) return;
  facilityCancelSignsInstalled = true;
  const sync = () => {
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    const open =
      !!popup &&
      !popup.hidden &&
      popup.classList.contains("choices-only");
    root.classList.toggle(
      "fac-popup-alchemy",
      open && !!popup && popup.classList.contains("for-alchemy"),
    );
    root.classList.toggle(
      "fac-popup-offering",
      open && !!popup && popup.classList.contains("for-offering"),
    );
  };
  const observer = new MutationObserver(sync);
  observer.observe(root, {
    subtree: true,
    attributes: true,
    attributeFilter: ["class", "hidden"],
  });
  sync();
}

// Rematch button on the finished-match screen (the user's
// report: after the match ends, put a big 再戦 button on the
// screen itself). Until now the only 新規対戦 controls lived
// inside the menu popup (the controls box's #btn-reset and the
// result presentation's own choice button), so a finished match
// had to be left through the menu. This installer is display
// layer only: it watches the engine's own result presentation —
// #choice-title reading 「試合終了：…」, which the engine's
// showMatchResult sets exactly when the match is decided — and
// shows the stage's #rematch-overlay (result line + reason
// mirrored from the engine's title / note, plus the big button)
// only while that presentation is live. During a match the
// overlay never appears. A press on #btn-rematch clicks the
// menu's existing #btn-reset, whose engine handler runs the
// exact 新規対戦 path (qxNewMatch — the same function the result
// presentation's own 新規対戦 button calls), so the rematch is
// identical to the established one; the menu's controls stay in
// place, and once the new match's presentation replaces the
// result title the overlay hides itself. The engine string,
// cards, numbers, CPU, and rules are untouched.
let rematchButtonInstalled = false;
function installRematchButton(root: HTMLElement) {
  if (rematchButtonInstalled) return;
  rematchButtonInstalled = true;
  const sync = () => {
    const overlay = root.querySelector<HTMLElement>("#rematch-overlay");
    if (!overlay) return;
    const title = root.querySelector("#choice-title")?.textContent ?? "";
    const m = /^試合終了：(.*)$/.exec(title);
    if (!m) {
      overlay.hidden = true;
      return;
    }
    const result = root.querySelector<HTMLElement>("#rematch-result");
    if (result) result.textContent = m[1] ?? "";
    const reason = root.querySelector<HTMLElement>("#rematch-reason");
    if (reason) {
      reason.textContent =
        root.querySelector("#choice-note")?.textContent ?? "";
    }
    overlay.hidden = false;
  };
  const observer = new MutationObserver(() => {
    window.requestAnimationFrame(sync);
  });
  observer.observe(root, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  root.addEventListener("click", (ev) => {
    const t = ev.target;
    if (!(t instanceof HTMLElement)) return;
    if (t.closest("#btn-rematch")) {
      root.querySelector<HTMLElement>("#btn-reset")?.click();
    }
  });
  sync();
}

let alchemyOutcomesInstalled = false;
function installAlchemyOutcomes(root: HTMLElement) {
  if (alchemyOutcomesInstalled) return;
  alchemyOutcomesInstalled = true;

  const ATTR_OF_NAME: Record<string, string> = {
    "攻撃": "A",
    "溜撃": "T",
    "防御": "D",
    "重鎧": "K",
    "対策": "S",
    "腐蝕": "R",
  };
  type Col = "R" | "W" | "B";
  const COLOR_OF_ATTR: Record<string, Col> = {
    A: "R",
    T: "R",
    D: "W",
    K: "W",
    S: "B",
    R: "B",
  };
  const COLOR_NAME: Record<Col, string> = { R: "赤", W: "白", B: "黒" };
  const COLOR_ORDER: Col[] = ["R", "W", "B"];
  const PAIR_RESULT: Record<string, string> = {
    RR: "《即時起動の炉》",
    RW: "《第二の釜》",
    RB: "《入替の触媒》",
    WW: "《安全弁》",
    WB: "《保管棚》",
    BB: "《対抗薬》",
  };
  const PRODUCT_OF: Record<Col, string> = {
    R: "《轟く雷粉》（錬成品）",
    W: "《不壊の霊薬》（錬成品）",
    B: "《万能の溶液》（錬成品）",
  };
  const REINF_SINGLE_OF: Record<Col, string> = {
    R: "《即応の素》（釜強化）",
    W: "《身代わりの素》（釜強化）",
    B: "《三択の分岐機》（釜強化）",
  };
  const REINF_PAIR: Record<string, string> = {
    RW: "《即応と身代わり》（釜強化）",
    RB: "《即応と分岐》（釜強化）",
    WB: "《身代わりと分岐》（釜強化）",
  };
  const PRODUCT_CHOICE = "錬成品3種のうち1つ";

  const judge = (colors: Col[]): string => {
    const counts: Record<Col, number> = { R: 0, W: 0, B: 0 };
    for (const c of colors) counts[c]++;
    const present = COLOR_ORDER.filter((c) => counts[c] > 0);
    if (colors.length === 2) {
      const key = [...colors]
        .sort((a, b) => COLOR_ORDER.indexOf(a) - COLOR_ORDER.indexOf(b))
        .join("");
      return PAIR_RESULT[key] ?? "失敗（色式が成立しない）";
    }
    const dom = present.find((c) => counts[c] >= 3);
    if (dom) return PRODUCT_OF[dom];
    if (present.length === 3) return PRODUCT_CHOICE;
    if (colors.length === 3) {
      const dbl = present.find((c) => counts[c] === 2);
      return dbl ? REINF_SINGLE_OF[dbl] : PRODUCT_CHOICE;
    }
    return REINF_PAIR[present.join("")] ?? "失敗（色式が成立しない）";
  };

  const outcomesFor = (matAttrs: string[]): string => {
    const matColors = matAttrs
      .map((a) => COLOR_OF_ATTR[a])
      .filter((c): c is Col => !!c);
    const kinds: Array<{ label: string; patterns: Col[][] }> = [
      { label: "基本を引く", patterns: [["R"], ["W"], ["B"]] },
      {
        label: "上位を引く",
        patterns: [
          ["R", "R"],
          ["R", "W"],
          ["R", "B"],
          ["W", "W"],
          ["W", "B"],
          ["B", "B"],
        ],
      },
      {
        label: "超越を引く",
        patterns: [
          ["R", "R", "R"],
          ["R", "R", "W"],
          ["R", "R", "B"],
          ["R", "W", "W"],
          ["R", "W", "B"],
          ["R", "B", "B"],
          ["W", "W", "W"],
          ["W", "W", "B"],
          ["W", "B", "B"],
          ["B", "B", "B"],
        ],
      },
    ];
    const lines: string[] = [
      "もう1枚の素材は山札の一番上。引いた札の色式で結果が変わる：",
    ];
    for (const kind of kinds) {
      const byResult = new Map<string, string[]>();
      const fails: string[] = [];
      for (const p of kind.patterns) {
        const pLabel = p.map((c) => COLOR_NAME[c]).join("");
        if (matAttrs.length + p.length >= 5) {
          fails.push(pLabel);
          continue;
        }
        const r = judge([...matColors, ...p]);
        const arr = byResult.get(r) ?? [];
        arr.push(pLabel);
        byResult.set(r, arr);
      }
      const parts: string[] = [];
      byResult.forEach((ps, r) => parts.push(`${ps.join("・")}→${r}`));
      if (fails.length === kind.patterns.length) {
        parts.push("失敗（属性数の合計が5以上）");
      } else if (fails.length > 0) {
        parts.push(`${fails.join("・")}→失敗（属性数の合計が5以上）`);
      }
      if (parts.length > 0) lines.push(`${kind.label}： ${parts.join(" ／ ")}`);
    }
    return lines.join("\n");
  };

  const materialAttrsOf = (btn: HTMLElement): string[] | null => {
    const nameEl = btn.querySelector(".choice-name");
    const text = nameEl?.textContent ?? "";
    const m = /《([^》]+)》/.exec(text);
    if (!m || !m[1]) return null;
    let inner = m[1];
    const colon = inner.lastIndexOf("：");
    if (colon >= 0) inner = inner.slice(colon + 1);
    const attrs: string[] = [];
    for (const tok of inner.split("×")) {
      const a = ATTR_OF_NAME[tok.trim()];
      if (!a) return null;
      attrs.push(a);
    }
    return attrs.length > 0 ? attrs : null;
  };

  let scheduled = false;
  const scan = () => {
    scheduled = false;
    const title = root.querySelector("#choice-title");
    if (!title || title.textContent !== "錬成：素材にする手札を選んでください")
      return;
    const list = root.querySelector("#choice-list");
    if (!list) return;
    list
      .querySelectorAll<HTMLElement>(".choice-btn:not(.cancel)")
      .forEach((btn) => {
        if (btn.querySelector(".alchemy-outcomes")) return;
        const attrs = materialAttrsOf(btn);
        if (!attrs) return;
        const span = document.createElement("span");
        span.className = "choice-sub alchemy-outcomes";
        span.textContent = outcomesFor(attrs);
        const sub = btn.querySelector(".choice-sub");
        if (sub) btn.insertBefore(span, sub);
        else btn.appendChild(span);
      });
  };
  const schedule = () => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(scan);
  };
  const observer = new MutationObserver(schedule);
  observer.observe(root, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  schedule();
}

// Offering choices framed as "what could happen" — the same
// treatment the alchemy material choices got above (the user's
// 2026-12-01 direction, carried over to the offering system):
// the offering buttons name the card being used or sacrificed,
// which hides what the choice actually brings about. This
// installer adds, to each offering-system button, a display-only
// span (inserted before the button's existing effect-text sub,
// the same position and style as the alchemy outcomes) that
// restates the engine's own offering processing as outcomes:
// - 生成 (generation): what the sacrificed hand card becomes —
//   a field offering and what it can do there, or an offering-
//   area cup and which summons its pairings unlock — plus the
//   generation-wide consequences (the HP loss is not damage;
//   the generation turn cannot summon).
// - 神の招来 (summoning): what the summoned transcendent does
//   when it "acts", that the two cups return to the offering
//   waiting, and which lower-offering buffs could ride along
//   (red: piercing 3 to the opponent right after; white: stays
//   transformed and negates damage; black: the setting value
//   shifts by 3) when the matching offering stands on the field.
// - 保管棚へ移す (shelf move): what the move changes (the full
//   cauldron gains room; the content's resident effect sleeps
//   while it is on the shelf).
// - The offering cards' own actions （拾遺の祭司 / 貫通の楔 /
//   黒き秤 free actions, 《運命の一擲》 self-destruction) and
//   their follow-up choices (the ASR target choice, the
//   priest's recovery choice, the wedge's host choice, the
//   scale's destroy-target choice): what picking that button
//   brings about.
// The texts restate the engine's processing (offeringTargetFor,
// doGenerate, SUMMON_COMBOS / doSummon, humanFreeActions)
// purely to DESCRIBE outcomes; they decide nothing, and the
// engine's buttons, processing, numbers, and rules are
// untouched. Buffs and pairings are stated as possibilities,
// exactly as the user framed them （起こり得る結果）.
let offeringOutcomesInstalled = false;
function installOfferingOutcomes(root: HTMLElement) {
  if (offeringOutcomesInstalled) return;
  offeringOutcomesInstalled = true;

  const GEN_OUTCOME: Record<string, string> = {
    "血約の壁":
      "場に出る供物：壁を1つ提供する（壁として使うと自壊する）。神の招来の時、場にあれば赤バフとして合わせて捧げることができ、その場合は招来の直後に相手へ貫通3ダメージが起こる",
    "無垢の壁":
      "場に出る供物：壁を1つ提供する（壁として使うと自壊する）。神の招来の時、場にあれば白バフとして合わせて捧げることができ、その場合は姿を変えて場に残り、場にある限り自分はダメージを受けなくなる",
    "黒き秤":
      "場に出る供物：次の自分の行動フェイズから自壊でき、自壊したなら場のカードを0〜1枚破壊できる。神の招来の時、場にあれば黒バフとして合わせて捧げることができ、その場合は設定値が±3される",
    "双血の杯":
      "供物置き場に出る供物：単体では効果を持たず、神の招来の材料になる。《双壁の杯》と揃えば《完全再生の聖鎧》、《双罰の杯》と揃えば《命運の調律者》を招来できる",
    "双壁の杯":
      "供物置き場に出る供物：単体では効果を持たず、神の招来の材料になる。《双血の杯》と揃えば《完全再生の聖鎧》、《双罰の杯》と揃えば《最後の保険》を招来できる",
    "双罰の杯":
      "供物置き場に出る供物：単体では効果を持たず、神の招来の材料になる。《双血の杯》と揃えば《命運の調律者》、《双壁の杯》と揃えば《最後の保険》を招来できる",
    "貫通の楔":
      "場に出る供物：次の自分の行動フェイズから自壊でき、フリーアクションとして、開始フェイズにダメージを予約している自分のカードの下に置ける。下に置かれている間、その予約ダメージは貫通になる",
    "運命の一擲":
      "場に出る供物：次の自分の行動フェイズから自壊でき、フリーアクションとして、共有山札の一番上のカードを使用する（何が出るかは使ってみるまで分からない）",
    "拾遺の祭司":
      "場に出る供物：次の自分の行動フェイズから、フリーアクションとして、共有捨て札から防御か重鎧を含むカードを0〜1枚選んで使用でき、その後に供物待機へ戻る",
  };
  const GEN_NOTE =
    "HPを2失うのはダメージではない（壁やダメージ無効では防げない）。生成した手番は神の招来を行えない";
  const SUMMON_OUTCOME: Record<string, string> = {
    "完全再生の聖鎧":
      "捧げた上位2枚は供物待機に戻る。招来すると：《完全再生の聖鎧》が「行動」し、自分のHPが13になる。その後、このカードは自壊して共有捨て札へ置かれる。場に《血約の壁》があれば赤バフとして合わせて捧げられ、招来の直後に相手へ貫通3ダメージが起こり得る。場に《無垢の壁》があれば白バフとして合わせて捧げられ、姿を変えて場に残り、場にある限り自分はダメージを受けなくなる",
    "命運の調律者":
      "捧げた上位2枚は供物待機に戻る。招来すると：《命運の調律者》が「行動」し、どちらかのHPを設定値にする（対象は次に選ぶ。通常は7、黒バフが合わされば相手は4・自分は10）。その後、このカードは自壊して共有捨て札へ置かれる。場に《血約の壁》があれば赤バフとして合わせて捧げられ、招来の直後に相手へ貫通3ダメージが起こり得る。場に《黒き秤》があれば黒バフとして合わせて捧げられる",
    "最後の保険":
      "捧げた上位2枚は供物待機に戻る。招来すると：《最後の保険》が場に出る。自分のHPが0になるフェイズが終わる時にこのカードを破壊して、自分のHPを設定値4にする。場に《無垢の壁》があれば白バフとして合わせて捧げられ、姿を変えて場に残り、場にある限り自分はダメージを受けなくなる。場に《黒き秤》があれば黒バフとして合わせて捧げられ、このカードの下に置かれて設定値が4＋3＝7になる",
  };
  const SHELF_OUTCOME =
    "移すと：満杯の釜に空きができ、その釜へまた中身を入れられるようになる。保管棚にある間、この中身は常駐効力を発揮しない";
  const FREE_OUTCOME: Record<string, string> = {
    "拾遺の祭司":
      "使うと：共有捨て札から防御か重鎧を含むカードを1枚選んで使用する（対象は次に選ぶ）。通常のカード使用ではないため反応効果は発生しない。その後、祭司は供物待機へ戻る",
    "貫通の楔":
      "使うと：楔は自壊し、予約ダメージを持つ自分のカード（対象は次に選ぶ）の下に置かれる。下に置かれている間、その予約ダメージは貫通になり、楔は破壊の対象にならない",
    "黒き秤":
      "使うと：秤は自壊して供物待機へ戻り、場のカードを0〜1枚破壊する（対象は次に選ぶ。供物カードも対象にでき、破壊しないことも選べる）",
  };
  const DICE_OUTCOME =
    "自壊すると：運命の一擲は供物待機へ戻り、フリーアクションとして共有山札の一番上のカードを使用する。何のカードかは使ってみるまで分からない";

  const labelOf = (btn: HTMLElement): string | null => {
    const text = btn.querySelector(".choice-name")?.textContent ?? "";
    const m = /《([^》]+)》/.exec(text);
    if (!m || !m[1]) return null;
    let inner = m[1];
    const colon = inner.lastIndexOf("：");
    if (colon >= 0) inner = inner.slice(0, colon);
    return inner || null;
  };

  const outcomeFor = (title: string, btn: HTMLElement): string | null => {
    const name = btn.querySelector(".choice-name")?.textContent ?? "";
    // Follow-up choices inside an offering card's own action:
    // the outcome is fixed by the presentation, not by which
    // card the button names.
    if (title === "《命運の調律者》：HPを7にする対象を選んでください") {
      if (name.startsWith("相手のHPを"))
        return "選ぶと：相手のHPが設定値になる。赤バフ（場の《血約の壁》）が合わさっていれば、招来の直後に相手へ貫通3ダメージも起こる";
      if (name.startsWith("自分のHPを"))
        return "選ぶと：自分のHPが設定値になる。赤バフ（場の《血約の壁》）が合わさっていれば、招来の直後に相手へ貫通3ダメージも起こる";
      return null;
    }
    if (title === "《拾遺の祭司》：捨て札から使用するカードを選んでください")
      return "選ぶと：このカードを共有捨て札から使用する（通常のカード使用ではないため反応効果は発生しない）。祭司は供物待機へ戻る";
    if (title === "《貫通の楔》：装備する自分のカードを選んでください")
      return "選ぶと：楔は自壊してこのカードの下に置かれる。下に置かれている間は破壊の対象にならない";
    if (title === "《黒き秤》：破壊する対象を選んでください") {
      if (name.startsWith("破壊しない"))
        return "選ぶと：何も破壊せず、秤だけが自壊して供物待機へ戻る";
      return "選ぶと：この対象が破壊される。秤は自壊して供物待機へ戻る";
    }
    if (name.startsWith("供物を生成：")) {
      const label = labelOf(btn);
      const o = label ? GEN_OUTCOME[label] : null;
      return o ? `${o}\n${GEN_NOTE}` : null;
    }
    if (name.startsWith("神の招来：")) {
      const label = labelOf(btn);
      return (label && SUMMON_OUTCOME[label]) || null;
    }
    if (name.startsWith("保管棚へ移す：")) return SHELF_OUTCOME;
    if (name.startsWith("フリーアクション：")) {
      const label = labelOf(btn);
      return (label && FREE_OUTCOME[label]) || null;
    }
    if (name.startsWith("自壊：")) {
      return labelOf(btn) === "運命の一擲" ? DICE_OUTCOME : null;
    }
    return null;
  };

  let scheduled = false;
  const scan = () => {
    scheduled = false;
    const title = root.querySelector("#choice-title")?.textContent ?? "";
    const list = root.querySelector("#choice-list");
    if (!list) return;
    list
      .querySelectorAll<HTMLElement>(".choice-btn:not(.cancel)")
      .forEach((btn) => {
        if (btn.querySelector(".offering-outcomes")) return;
        const text = outcomeFor(title, btn);
        if (!text) return;
        const span = document.createElement("span");
        span.className = "choice-sub offering-outcomes";
        span.textContent = text;
        const sub = btn.querySelector(".choice-sub");
        if (sub) btn.insertBefore(span, sub);
        else btn.appendChild(span);
      });
  };
  const schedule = () => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(scan);
  };
  const observer = new MutationObserver(schedule);
  observer.observe(root, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  schedule();
}

// Mouse （鼠）: the user's standing rule (2026-12-01) — "press the
// buttons in my place, find the problems, and hand them to the
// materials desk; that makes the loop." This shell-side installer
// is that presser. It lives entirely in the display/wiring layer:
// it never calls an engine function and never reads engine state —
// it finds the real, visible, pressable elements on the page (the
// same ones the user presses), dispatches the real pointer/mouse
// event sequence at each element's centre, and compares a state
// signature of the visible page before and after. A press whose
// signature does not change at all is recorded as a problem
// candidate: pressed, yet nothing changed, no reason came back,
// and none of the expected information appeared. Two ways of
// pressing: sequential (every visible target, skipping
// target+signature pairs already tried, up to 150 presses) and
// random (up to 80 presses). The full record is kept in three
// places for the materials desk: the #mouse-report <pre> inside
// the mouse section of the menu popup, localStorage under
// "mouse-report", and window.__MOUSE_REPORT__. When a run ends,
// the shell root carries data-mouse-done="1" and the record's
// first line is the completion mark 【完了】. The controls live in
// the menu popup (a 鼠 section this installer builds into the
// panel); a URL hash of #mouse=seq / #mouse=rand starts the
// matching run a few seconds after load, once the match has
// begun and its choices are out. The volume range inputs and the
// mouse's own controls are never targets.
let mouseInstalled = false;
function installMouse(root: HTMLElement) {
  if (mouseInstalled) return;
  mouseInstalled = true;

  type Mode = "seq" | "rand";
  const SEQ_LIMIT = 150;
  const RAND_LIMIT = 80;
  const SETTLE_MS = 1000;

  let reportPre: HTMLPreElement | null = null;
  let running = false;
  let stopRequested = false;

  const ensurePanel = (): boolean => {
    if (reportPre) return true;
    const panel = root.querySelector<HTMLElement>(".menu-popup-panel");
    if (!panel) return false;
    const section = document.createElement("section");
    section.className = "mouse-panel";
    section.setAttribute("aria-label", "鼠（自動押下）");
    section.innerHTML =
      '<h3 class="mouse-title">鼠（自動押下）</h3>' +
      '<div class="mouse-btns">' +
      '<button class="btn" type="button" data-mouse-run="seq">順番に押す</button>' +
      '<button class="btn" type="button" data-mouse-run="rand">ランダムに押す</button>' +
      '<button class="btn" type="button" data-mouse-stop="1">止める</button>' +
      "</div>" +
      '<pre class="mouse-report" id="mouse-report" aria-label="鼠の記録"></pre>';
    panel.appendChild(section);
    reportPre = section.querySelector<HTMLPreElement>("#mouse-report");
    section.addEventListener("click", (ev) => {
      const t = ev.target;
      if (!(t instanceof HTMLElement)) return;
      if (t.closest("[data-mouse-stop]")) {
        stopRequested = true;
        return;
      }
      const runBtn = t.closest<HTMLElement>("[data-mouse-run]");
      if (runBtn) {
        const mode = runBtn.getAttribute("data-mouse-run");
        if (mode === "seq" || mode === "rand") void runMouse(mode);
      }
    });
    return reportPre !== null;
  };
  // The installers run before the shell writes the game markup
  // into the container, so the section is built on the first tick
  // after the markup lands.
  if (!ensurePanel()) {
    const timer = window.setInterval(() => {
      if (ensurePanel()) window.clearInterval(timer);
    }, 300);
  }

  const textOf = (sel: string): string =>
    (root.querySelector(sel)?.textContent ?? "")
      .replace(/\s+/g, " ")
      .trim();

  // The state signature: the stage's text, the choice title and
  // list, the log count, the shared deck / discard counts, the
  // turn display, and whether the menu popup is open. The mouse's
  // own section never enters it (it sits in the popup panel, and
  // the stage clone drops it defensively as well).
  const signature = (): string => {
    const stage = root.querySelector<HTMLElement>("#stage");
    let stageText = "";
    if (stage) {
      const clone = stage.cloneNode(true) as HTMLElement;
      clone.querySelectorAll(".mouse-panel").forEach((n) => n.remove());
      stageText = (clone.textContent ?? "").replace(/\s+/g, " ").trim();
    }
    const choices = Array.from(
      root.querySelectorAll<HTMLElement>("#choice-list .choice-btn"),
    )
      .map((b) => (b.textContent ?? "").replace(/\s+/g, " ").trim())
      .join(" / ");
    const popup = root.querySelector<HTMLElement>("#menu-popup");
    const popupState = !popup
      ? "なし"
      : popup.hidden
        ? "閉"
        : popup.classList.contains("choices-only")
          ? "開（選択肢のみ）"
          : "開";
    return [
      `場:${stageText}`,
      `題:${textOf("#choice-title")}`,
      `肢:${choices}`,
      `ログ:${textOf("#log-count")}`,
      `山:${textOf("#deck-count")}`,
      `捨:${textOf("#discard-count")}`,
      `番:${textOf("#turn-label")}`,
      `メニュー:${popupState}`,
    ].join(" | ");
  };

  const isShown = (el: HTMLElement): boolean => {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    if (
      r.bottom < 0 ||
      r.right < 0 ||
      r.top > window.innerHeight ||
      r.left > window.innerWidth
    ) {
      return false;
    }
    const cs = getComputedStyle(el);
    return (
      cs.display !== "none" &&
      cs.visibility !== "hidden" &&
      cs.pointerEvents !== "none"
    );
  };
  const inHiddenDecor = (el: HTMLElement): boolean => {
    let n: HTMLElement | null = el;
    while (n && n !== root) {
      if (n.getAttribute("aria-hidden") === "true") return true;
      n = n.parentElement;
    }
    return false;
  };
  // A pointer-cursor element nested inside another one (a label
  // span inside a card face, say) is the same press as its
  // ancestor; only the outermost element of a pointer chain is
  // collected.
  const hasPointerAncestor = (el: HTMLElement): boolean => {
    let n = el.parentElement;
    while (n && n !== root) {
      if (getComputedStyle(n).cursor === "pointer") return true;
      n = n.parentElement;
    }
    return false;
  };

  // The pressable elements, in document order: every enabled
  // button, plus every visible element whose computed cursor is
  // pointer — the facilities' transparent frames and cells （錬成塔・
  // 儀式台・武器庫・木材の壁・手押し砲台）, the hand cards, the
  // tap-marked field cards, and the rest of the game's click
  // targets all carry that cursor. Excluded: anything under
  // aria-hidden decoration, the form inputs (the volume ranges),
  // and the mouse's own controls.
  const collectTargets = (): HTMLElement[] => {
    const out: HTMLElement[] = [];
    const seen = new Set<HTMLElement>();
    const add = (el: HTMLElement) => {
      if (!seen.has(el)) {
        seen.add(el);
        out.push(el);
      }
    };
    root.querySelectorAll<HTMLButtonElement>("button").forEach((b) => {
      if (b.disabled) return;
      if (b.closest(".mouse-panel")) return;
      if (inHiddenDecor(b)) return;
      if (!isShown(b)) return;
      add(b);
    });
    root.querySelectorAll<HTMLElement>("*").forEach((el) => {
      if (!(el instanceof HTMLElement)) return;
      if (el.closest(".mouse-panel")) return;
      if (
        el.tagName === "INPUT" ||
        el.tagName === "TEXTAREA" ||
        el.tagName === "SELECT"
      ) {
        return;
      }
      if (inHiddenDecor(el)) return;
      if (!isShown(el)) return;
      if (getComputedStyle(el).cursor !== "pointer") return;
      if (hasPointerAncestor(el)) return;
      add(el);
    });
    return out;
  };

  const describe = (el: HTMLElement): string => {
    const id = el.id ? `#${el.id}` : "";
    const cls =
      typeof el.className === "string" && el.className.trim()
        ? `.${el.className.trim().split(/\s+/).join(".")}`
        : "";
    const txt = (el.textContent ?? "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 50);
    return `${el.tagName.toLowerCase()}${id}${cls}「${txt}」`;
  };

  // A press is the real event sequence at the element's centre —
  // the same path a person's press takes through the engine's and
  // the shell's own listeners. No engine function is ever called.
  const press = (el: HTMLElement) => {
    const r = el.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const base = {
      bubbles: true,
      cancelable: true,
      composed: true,
      clientX: x,
      clientY: y,
      screenX: x,
      screenY: y,
      button: 0,
      view: window,
    } as const;
    const pointer = (type: string, buttons: number) => {
      if (typeof PointerEvent !== "undefined") {
        el.dispatchEvent(
          new PointerEvent(type, {
            ...base,
            buttons,
            pointerId: 1,
            pointerType: "mouse",
            isPrimary: true,
          }),
        );
      } else {
        el.dispatchEvent(new MouseEvent(type, { ...base, buttons }));
      }
    };
    pointer("pointerdown", 1);
    el.dispatchEvent(new MouseEvent("mousedown", { ...base, buttons: 1 }));
    pointer("pointerup", 0);
    el.dispatchEvent(new MouseEvent("mouseup", { ...base, buttons: 0 }));
    el.dispatchEvent(new MouseEvent("click", { ...base, buttons: 0 }));
  };

  const wait = (ms: number) =>
    new Promise<void>((resolve) => window.setTimeout(resolve, ms));

  async function runMouse(mode: Mode): Promise<void> {
    if (running) return;
    ensurePanel();
    running = true;
    stopRequested = false;
    root.removeAttribute("data-mouse-done");
    const limit = mode === "seq" ? SEQ_LIMIT : RAND_LIMIT;
    const modeName = mode === "seq" ? "順番" : "ランダム";
    const lines: string[] = [
      `鼠の記録：${modeName}に押す（上限${limit}回）`,
    ];
    const noChange: string[] = [];
    const tried = new Set<string>();
    let count = 0;
    const flush = (head?: string) => {
      const body = (head ? [head, ...lines] : lines).join("\n");
      if (reportPre) reportPre.textContent = body;
      try {
        window.localStorage.setItem("mouse-report", body);
      } catch {
        // Storage unavailable: the <pre> and the window copy remain.
      }
      (window as unknown as Record<string, unknown>)[
        "__MOUSE_REPORT__"
      ] = body;
    };
    flush();
    while (!stopRequested && count < limit) {
      const targets = collectTargets();
      if (targets.length === 0) {
        lines.push("（押せる要素が見当たらなかったため終了）");
        break;
      }
      let target: HTMLElement | undefined;
      if (mode === "rand") {
        target = targets[Math.floor(Math.random() * targets.length)];
      } else {
        const sig = signature();
        target = targets.find(
          (t) => !tried.has(`${describe(t)}@${sig}`),
        );
        if (!target) {
          lines.push("（未実施の対象と状態の組が尽きたため終了）");
          break;
        }
      }
      if (!target) break;
      const before = signature();
      if (mode === "seq") tried.add(`${describe(target)}@${before}`);
      const title = textOf("#choice-title");
      const desc = describe(target);
      count += 1;
      press(target);
      await wait(SETTLE_MS);
      const changed = signature() !== before;
      if (!changed) {
        noChange.push(
          `#${count} ${desc} ／ 選択肢：${title || "（なし）"}`,
        );
      }
      lines.push(
        `#${count} [${modeName}] ${desc} ／ 選択肢：${title || "（なし）"} ／ 結果：${changed ? "変化あり" : "変化なし（問題候補）"}`,
      );
      flush();
    }
    lines.push("―― まとめ ――");
    lines.push(`押下の総数：${count}`);
    lines.push(`変化なし（問題候補）：${noChange.length}件`);
    noChange.forEach((s) => lines.push(`  ${s}`));
    if (stopRequested) lines.push("（止めるボタンにより中断）");
    flush("【完了】");
    root.setAttribute("data-mouse-done", "1");
    running = false;
  }

  // Auto-run from the URL hash: #mouse=seq starts the sequential
  // sweep, #mouse=rand the random one, a few seconds after load —
  // by then the match has begun and its choices are out.
  const hashMatch = /mouse=(seq|rand)/.exec(window.location.hash);
  if (hashMatch) {
    const mode: Mode = hashMatch[1] === "rand" ? "rand" : "seq";
    window.setTimeout(() => {
      void runMouse(mode);
    }, 4000);
  }
}

let engineInjected = false;

// Rendered once; never re-renders (no props). Sets the game markup
// imperatively and injects the engine script into <body>. The engine
// auto-starts on the first/second-player choice screen, exactly like
// the battle edition always has.
const GameShell = memo(function GameShell() {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = ref.current;
    if (!container || container.dataset.booted === "1") return;
    container.dataset.booted = "1";
    // Mat paintings: the buildings （武器庫・木材の壁・手押し砲台・
    // 錬成塔・儀式台） are drawn directly into the mat itself —
    // one painting per mat region (opponent field row / shared
    // band / own field row), composited at build time from the
    // shared grass painting and the facility illustrations, so
    // every building stands on the mat's own grass and no
    // per-illustration background remains. Hand the imported
    // image URLs to game.css as custom properties on the shell
    // root; the facilities themselves are transparent frames over
    // the paintings (see the mat-baked section at the end of
    // game.css). Display layer only.
    // The imported asset URLs are document-relative ("./assets/…",
    // the same form the engine's logo <img> paths use). Inside a
    // CSS custom property they would instead be resolved against
    // the bundled stylesheet's own URL and 404, so resolve each
    // one against the document base first and hand over an
    // absolute URL.
    const absAsset = (u: string) => new URL(u, document.baseURI).href;
    container.style.setProperty("--mat-opp-img", `url("${absAsset(matOppField)}")`);
    container.style.setProperty("--mat-my-img", `url("${absAsset(matMyField)}")`);
    container.style.setProperty("--mat-band-img", `url("${absAsset(matBand)}")`);
    container.style.setProperty("--grass-img", `url("${absAsset(grassMat)}")`);
    installLogoFallback(container);
    installFacilityFx(container);
    installFigureFlight();
    installAttackMarch(container);
    installChargeTilt(container);
    installIdleLife(container);
    installMenuPopup(container);
    installArchetypePopup(container);
    installPocketCancel(container);
    installPocketTapSource(container);
    installOppChoicePopup(container);
    installVesselOwnership(container);
    installFacilityCancelSigns(container);
    installRematchButton(container);
    installAlchemyOutcomes(container);
    installOfferingOutcomes(container);
    installMouse(container);
    container.innerHTML = GAME_MARKUP;
    // installFauna looks its SVG up in the markup, so it must run
    // only after the markup exists (it used to run with the other
    // installers above, found no #fauna, and never came back).
    installFauna(container);
    if (!engineInjected) {
      engineInjected = true;
      const script = document.createElement("script");
      script.textContent = buildEngineCode();
      document.body.appendChild(script);
    }
  }, []);

  return <div ref={ref} className="sandbox-root" />;
});

export function App() {
  return <GameShell />;
}

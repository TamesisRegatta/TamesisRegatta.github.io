// Renders a 4K (3840x2160) card for a finals video: a start card naming both
// crews, with their badges and stations, or an end card naming the winner.
// It writes the finished card as a still PNG and, unless --still-only, a
// 6-second 25fps PNG sequence that builds up to it, to import into Premiere as
// an image sequence and hold on the still. The last frame matches the still.
//
// Run it after `npm ci` in briefings/, whose Playwright it uses. A crew is
// "<name>:<badge>", the badge being a file name in docs/assets/img/blades/
// without .svg.
//
//   node scripts/video/render_card.mjs --year 2026 --event "Women's Final" \
//     --date "Sat 28 Nov 2026" --towpath "St Antony's:SAY" --city "Wolfson:WOO" \
//     --out anim/womens-final
//   node scripts/video/render_card.mjs --year 2026 --event "Women's Final" \
//     --date "Sat 28 Nov 2026" --winner "Wolfson:WOO" --out anim/womens-final-end
//
// --out <path> writes <path>-still.png and <path>/frame_0000.png onwards.
// The start card puts the Towpath Station on the left and the City Station on
// the right, as the crews appear in the videos.
import { mkdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(join(repo, 'briefings', 'package.json'));
const { chromium } = require('playwright-chromium');

const { values: opt } = parseArgs({
  options: {
    year: { type: 'string' }, event: { type: 'string' }, date: { type: 'string' },
    towpath: { type: 'string' }, city: { type: 'string' }, winner: { type: 'string' },
    out: { type: 'string' }, 'still-only': { type: 'boolean', default: false },
  },
});
const isEnd = Boolean(opt.winner);
if (!opt.year || !opt.event || !opt.date || !opt.out || (isEnd ? opt.towpath || opt.city : !(opt.towpath && opt.city))) {
  console.error('Usage: render_card.mjs --year Y --event E --date D (--towpath NAME:BADGE --city NAME:BADGE | --winner NAME:BADGE) --out PATH [--still-only]');
  process.exit(1);
}

const FPS = 25;
const DURATION = 6000; // ms; the last frame is the finished card

const svgUrl = (path, edit = (s) => s) => `data:image/svg+xml;base64,${Buffer.from(edit(readFileSync(path, 'utf8'))).toString('base64')}`;
const crewOpt = (value, station) => {
  const i = value.lastIndexOf(':');
  if (i < 1) throw new Error(`expected NAME:BADGE, got ${JSON.stringify(value)}`);
  return { name: value.slice(0, i), station, badge: svgUrl(join(repo, 'docs/assets/img/blades', `${value.slice(i + 1)}.svg`)) };
};
const card = {
  year: opt.year, event: opt.event, date: opt.date,
  ...(isEnd
    ? { winner: crewOpt(opt.winner) }
    : { left: crewOpt(opt.towpath, 'Towpath Station'), right: crewOpt(opt.city, 'City Station') }),
};

// The logo's square black background would show on the card's gradient.
const logo = svgUrl(join(repo, 'docs/assets/img/tamesis_logo.svg'), (s) => s.replace(/<rect x="-37\.5"[^>]*\/>/, ''));
const font = readFileSync(join(repo, 'docs/assets/fonts/noto-sans-latin-wght-normal.woff2')).toString('base64');

const badge = (c) => `<div class="bw"><img class="badge" src="${c.badge}" alt=""><div class="clip"><div class="sheen"></div></div></div>`;
const crew = (c, side) => `
  <div class="crew ${side}">
    ${badge(c)}
    <div class="label"><div class="name">${c.name}</div><div class="station">${c.station}</div></div>
  </div>`;

const html = `<!doctype html><html><head><style>
@font-face { font-family: Noto; src: url(data:font/woff2;base64,${font}) format('woff2'); font-weight: 100 900; }
* { margin: 0; box-sizing: border-box; }
html, body { width: 3840px; height: 2160px; overflow: hidden; }
/* The padding keeps everything inside the 5% action-safe area. */
body {
  font-family: Noto; color: #fff;
  background: radial-gradient(ellipse 70% 60% at 50% 62%, #262626 0%, #0d0d0d 60%, #000 100%);
  display: flex; flex-direction: column; align-items: center;
  padding: 150px 192px 130px;
}
.logo { width: 480px; height: 480px; margin: -50px 0 -50px; }
h1 { font-size: 230px; font-weight: 850; line-height: 1; text-transform: uppercase; letter-spacing: .01em; margin-top: 50px; }
.year { color: #fbc117; }
.crews { flex: 1; width: 100%; display: grid; grid-template-columns: 1fr 260px 1fr; align-items: center; }
.crew { display: flex; flex-direction: column; align-items: center; }
.bw { position: relative; width: 1100px; height: 550px; border-radius: 48px; box-shadow: 0 40px 120px rgba(0,0,0,.85), 0 0 0 6px rgba(255,255,255,.12); }
.badge { display: block; width: 100%; height: 100%; border-radius: 48px; }
.clip { position: absolute; inset: 0; border-radius: 48px; overflow: hidden; }
.sheen { position: absolute; top: -50%; left: 0; width: 260px; height: 200%; background: linear-gradient(90deg, transparent, rgba(255,255,255,.28), transparent); }
.label { display: flex; flex-direction: column; align-items: center; }
/* 140px fits the longest club name, "Lady Margaret Hall", with a crew letter. */
.name { font-size: 140px; font-weight: 800; margin-top: 70px; line-height: 1; }
.station, .vs { color: #fbc117; font-size: 64px; font-weight: 600; letter-spacing: .25em; text-transform: uppercase; }
.station { margin-top: 34px; }
/* Centred on the badges; the trailing letter-spacing is cancelled so "vs" sits on the centre line. */
.vs { text-align: center; margin: -320px -.25em 0 0; }
.foot { color: #9a9a9a; font-size: 60px; font-weight: 500; letter-spacing: .12em; text-transform: uppercase; }
/* End card: one winner, centred and larger. */
.winner { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.winner .station { margin: 0 -.25em 50px 0; }
.winner .bw { width: 1300px; height: 650px; }
</style></head><body>
  <img class="logo" src="${logo}" alt="">
  <h1><span class="year">${card.year}</span> ${card.event}</h1>
  ${isEnd
    ? `<div class="winner"><div class="station tag">Winner</div>${badge(card.winner)}<div class="label"><div class="name">${card.winner.name}</div></div></div>`
    : `<div class="crews">${crew(card.left, 'left')}<div class="vs">vs</div>${crew(card.right, 'right')}</div>`}
  <div class="foot">${card.date} &nbsp;|&nbsp; The Isis, Oxford</div>
</body></html>`;

// The timeline, in ms: each step is [selector, keyframes, start, duration, easing].
// Three calm beats, each a fade with at most a small drift, then one shine and a hold:
// the header (logo, title, footer), the badges, then the names and stations.
const ease = 'cubic-bezier(.4, 0, .2, 1)';
const fade = [{ opacity: 0 }, { opacity: 1 }];
const drift = (from) => [{ opacity: 0, transform: from }, { opacity: 1, transform: 'none' }];
const sweep = (to) => [{ transform: 'translateX(-500px) rotate(20deg)' }, { transform: `translateX(${to}px) rotate(20deg)` }];
const header = [['.logo, h1, .foot', fade, 0, 1200, ease]];
const timeline = isEnd ? [
  ...header,
  ['.tag, .winner .bw', drift('scale(.97)'), 1300, 1200, ease],
  ['.label', fade, 2500, 1000, ease],
  ['.sheen', sweep(1700), 3800, 1400, ease],
] : [
  ...header,
  ['.left .bw', drift('translateX(-80px)'), 1300, 1200, ease],
  ['.right .bw', drift('translateX(80px)'), 1300, 1200, ease],
  ['.label, .vs', fade, 2500, 1000, ease],
  ['.sheen', sweep(1400), 3800, 1400, ease],
];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 3840, height: 2160 } });
await page.setContent(html, { waitUntil: 'load' });
await page.evaluate(() => document.fonts.ready);
await page.evaluate((steps) => {
  for (const [sel, frames, delay, duration, easing] of steps)
    for (const el of document.querySelectorAll(sel))
      el.animate(frames, { delay, duration, easing, fill: 'both' }).pause();
}, timeline);
const seek = (t) => page.evaluate((t) => { for (const a of document.getAnimations()) a.currentTime = t; }, t);

const out = resolve(opt.out);
mkdirSync(dirname(out), { recursive: true });
await seek(DURATION);
await page.screenshot({ path: `${out}-still.png` });
if (!opt['still-only']) {
  mkdirSync(out, { recursive: true });
  for (let i = 0; i < DURATION / 1000 * FPS; i++) {
    await seek(i * 1000 / FPS);
    await page.screenshot({ path: join(out, `frame_${String(i).padStart(4, '0')}.png`) });
  }
}
await browser.close();

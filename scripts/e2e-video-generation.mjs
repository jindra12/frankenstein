// E2E test: video generation in the Oracle WebUI chat (https://oracle-prague.tail07fa76.ts.net/).
// Drives a real browser conversation with qwen4, asks it to produce a short video via the
// built-in generate_video tool (wan-a14b-distill ComfyUI connection), then proves the result
// is a real rendered clip and not random noise:
//   - downloads the attached video file and probes duration/codec with ffprobe
//   - extracts frames at start/middle/end with ffmpeg and computes pixel statistics
//     (global std, adjacent-pixel MAD ratio -> high for iid noise, low for real content,
//      histogram entropy, first-vs-last frame motion)
//   - saves the frames + a page screenshot as evidence
// Usage: WEBUI_TOKEN=sk-... node scripts/e2e-video-generation.mjs [prompt]
import { chromium } from '/home/jan/frankenstein/.oracle/runtimes/mcp-browser/node_modules/playwright/index.mjs';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';

const BASE = 'https://oracle-prague.tail07fa76.ts.net';
const OUT = process.env.E2E_VIDEO_OUT || '/home/jan/frankenstein/benchmarks/2026-12-13-video-e2e';
fs.mkdirSync(OUT, { recursive: true });
const FFMPEG = '/home/jan/.local/bin/ffmpeg';

const token = process.env.WEBUI_TOKEN;
if (!token) { console.error('WEBUI_TOKEN required'); process.exit(1); }

const prompt = process.argv[2] ||
  'Please create a short video of an orange tabby cat walking across a wooden floor toward the camera, with sunlight from a window. Use the built-in generate_video tool (Wan2.2 A14B) to produce an mp4 — do NOT use draw_svg.';

const browser = await chromium.launch({
  executablePath: '/home/jan/frankenstein/.oracle/cache/playwright/chromium-1255/chrome-linux64/chrome',
  headless: true,
});
const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1400, height: 900 } });
await ctx.addInitScript((t) => { localStorage.setItem('token', t); }, token);
const page = await ctx.newPage();

// --- 1. deterministic fresh chat on qwen4 ---------------------------------
if (!(await page.url()).startsWith(BASE)) await page.goto(BASE, { waitUntil: 'domcontentloaded' });
const chatId = await page.evaluate(async (t) => {
  const r = await fetch('/api/v1/chats/new', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat: { models: ['qwen4'] } }),
  });
  const j = await r.json();
  return j && j.id ? j.id : null;
}, token);
if (!chatId) throw new Error('could not create chat');
await page.goto(`${BASE}/c/${chatId}`, { waitUntil: 'domcontentloaded' });
const bar = page.locator('[contenteditable="true"]').first();
await bar.waitFor({ state: 'visible', timeout: 90000 });
await page.waitForTimeout(2000);

// --- 2. send the request ---------------------------------------------------
for (let attempt = 0; attempt < 3; attempt++) {
  await bar.click();
  await page.waitForTimeout(500);
  await page.keyboard.type(prompt, { delay: 10 });
  await page.keyboard.press('Enter');
  await page.waitForTimeout(4000);
  if (await page.evaluate((tail) => document.body.innerText.includes(tail), prompt.slice(-40))) break;
  console.log('send not confirmed, retrying', attempt);
}

// --- 3. wait for generation to settle -------------------------------------
async function waitResponseDone(timeoutMs = 25 * 60 * 1000) {
  const start = Date.now();
  let idleSince = 0;
  while (Date.now() - start < timeoutMs) {
    await page.waitForTimeout(4000);
    const state = await page.evaluate(() => {
      const stop = document.querySelector('button[aria-label*="Stop" i], [data-testid="stop-button"]');
      const streaming = !!document.querySelector('[class*="streaming"], .dot-pulse');
      const bubbles = [...document.querySelectorAll('.assistant-message, [data-role="assistant"], .prose')];
      const last = bubbles[bubbles.length - 1];
      return { busy: !!(stop && stop.offsetParent !== null) || streaming, len: last ? (last.innerText || '').length : 0 };
    });
    if (!state.busy && state.len > 0) {
      if (!idleSince) idleSince = Date.now();
      if (Date.now() - start > 30000 && Date.now() - idleSince > 12000) return true;
    } else {
      idleSince = 0;
    }
  }
  return false;
}
if (!(await waitResponseDone())) console.log('WARNING: response settle timed out');
await page.waitForTimeout(3000);

// --- 4. find the video, download it ---------------------------------------
const vidInfo = await page.evaluate(() => {
  const v = document.querySelector('video');
  return v ? { src: v.currentSrc || v.src || '', dur: v.duration } : null;
});
if (!vidInfo || !vidInfo.src) throw new Error('no <video> element appeared in the chat');
console.log('video element:', JSON.stringify(vidInfo));

const fileB64 = await page.evaluate(async ({ src, t }) => {
  const r = await fetch(src, { headers: { Authorization: 'Bearer ' + t } });
  const buf = new Uint8Array(await r.arrayBuffer());
  let s = '';
  const chunk = 0x8000;
  for (let i = 0; i < buf.length; i += chunk) s += String.fromCharCode.apply(null, buf.subarray(i, i + chunk));
  return btoa(s);
}, { src: vidInfo.src, t: token });
const videoPath = `${OUT}/video.mp4`;
fs.writeFileSync(videoPath, Buffer.from(fileB64, 'base64'));
console.log('saved', videoPath, fs.statSync(videoPath).size, 'bytes');

// --- 5. probe + extract frames --------------------------------------------
// No ffprobe on this host; parse `ffmpeg -i` stderr instead.
const probeTxt = (() => { try { return execFileSync(FFMPEG, ['-i', videoPath], { stdio: [null, null, 'pipe'] }).toString(); } catch (e) { return (e.stderr || e.stdout || '').toString(); } })();
console.log(probeTxt.split('\n').filter(l => /Stream|Duration/.test(l)).join('\n'));
const vline = probeTxt.match(/Stream #\d+:\d+.*Video: (\w+)[^,]*, .*?(\d{2,5})x(\d{2,5})/);
const durMatch = probeTxt.match(/Duration: (\d+):(\d+):(\d+\.\d+)/);
const codec = vline ? vline[1] : 'unknown';
const width = vline ? parseInt(vline[2]) : 0;
const height = vline ? parseInt(vline[3]) : 0;
const duration = durMatch ? (+durMatch[1]) * 3600 + (+durMatch[2]) * 60 + parseFloat(durMatch[3]) : 0;
console.log('codec:', codec, `${width}x${height}`, 'duration:', duration);

function extractFrame(atSec, name) {
  const ppm = `${OUT}/${name}.ppm`;
  execFileSync(FFMPEG, ['-y', '-v', 'error', '-ss', String(Math.min(atSec, Math.max(duration - 0.1, 0))),
    '-i', videoPath, '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'ppm', ppm]);
  execFileSync(FFMPEG, ['-y', '-v', 'error', '-i', ppm, `${OUT}/${name}.png`]);
  const raw = fs.readFileSync(ppm);
  // P6 header: "P6\n<w> <h>\n255\n"
  let i = 0; const fields = [];
  while (fields.length < 4) {
    while (raw[i] === 32 || raw[i] === 10 || raw[i] === 13 || raw[i] === 9) i++;
    if (raw[i] === 35) { while (raw[i] !== 10) i++; continue; }
    let v = '';
    while (i < raw.length && raw[i] > 32) v += String.fromCharCode(raw[i++]);
    fields.push(v);
  }
  i++; // consume single whitespace after maxval
  const w = parseInt(fields[1]), h = parseInt(fields[2]);
  return { w, h, rgb: raw.subarray(i) };
}

const frames = [0.05, duration / 2, Math.max(duration - 0.1, 0)].map((t, k) => extractFrame(t, ['frame-start', 'frame-mid', 'frame-end'][k]));

// --- 6. noise vs real-content statistics -----------------------------------
function stats(f) {
  const n = f.w * f.h;
  let sum = 0, sum2 = 0, adjSum = 0, adjCount = 0;
  const hist = new Array(32).fill(0); // coarse luminance histogram
  for (let p = 0; p < n; p++) {
    const o = p * 3;
    const lum = (f.rgb[o] * 77 + f.rgb[o + 1] * 150 + f.rgb[o + 2] * 29) >> 8;
    sum += lum; sum2 += lum * lum;
    hist[Math.min(31, lum >> 3)]++;
    if (p % f.w < f.w - 1) { // horizontal neighbour
      const q = o + 3;
      const l2 = (f.rgb[q] * 77 + f.rgb[q + 1] * 150 + f.rgb[q + 2] * 29) >> 8;
      adjSum += Math.abs(lum - l2); adjCount++;
    }
    if (p + f.w < n) { // vertical neighbour
      const q = o + f.w * 3;
      const l2 = (f.rgb[q] * 77 + f.rgb[q + 1] * 150 + f.rgb[q + 2] * 29) >> 8;
      adjSum += Math.abs(lum - l2); adjCount++;
    }
  }
  const mean = sum / n;
  const std = Math.sqrt(Math.max(sum2 / n - mean * mean, 0));
  const madRatio = (adjSum / adjCount) / (std + 1e-6); // ~1.1 for iid noise, <0.4 real scenes
  let ent = 0;
  for (const c of hist) if (c) { const p = c / n; ent -= p * Math.log2(p); }
  // mean channel separation (pure grey noise has all channels correlated; colorful renders differ)
  let chanDiff = 0;
  for (let p = 0; p < n; p += 7) {
    const o = p * 3;
    chanDiff += Math.abs(f.rgb[o] - f.rgb[o + 1]) + Math.abs(f.rgb[o + 1] - f.rgb[o + 2]);
  }
  return { std: +std.toFixed(2), madRatio: +madRatio.toFixed(3), entropy: +ent.toFixed(2), chanDiffAvg: +(chanDiff / (n / 7) / 2).toFixed(2) };
}

function frameDelta(a, b) {
  const n = Math.min(a.w * a.h, b.w * b.h);
  let d = 0;
  for (let p = 0; p < n; p += 3) {
    const o = p * 3;
    d += Math.abs(a.rgb[o] - b.rgb[o]) + Math.abs(a.rgb[o + 1] - b.rgb[o + 1]) + Math.abs(a.rgb[o + 2] - b.rgb[o + 2]);
  }
  return +(d / (n * 3) / 255).toFixed(4); // mean per-channel |delta| in [0,1]
}

const frameStats = frames.map(stats);
const motion = { startMid: frameDelta(frames[0], frames[1]), midEnd: frameDelta(frames[1], frames[2]), startEnd: frameDelta(frames[0], frames[2]) };

// Random noise verdict: adjacent-pixel independence (madRatio near/above ~0.8),
// full-range luminance spread with no structure, and near-total inter-frame decorrelation.
const noisy = frameStats.every(f => f.madRatio > 0.75 && f.std > 40) ||
  (motion.startEnd > 0.85 && motion.startMid > 0.5);

await page.screenshot({ path: `${OUT}/page.png`, fullPage: false });
const replyText = await page.evaluate(() => {
  const bubbles = [...document.querySelectorAll('.assistant-message, [data-role="assistant"], .prose')];
  return (bubbles[bubbles.length - 1]?.innerText || '').slice(0, 600);
});

const results = {
  ok: vidInfo.src && duration >= 1.5 && !noisy && frameStats[0].std > 8,
  chatId, prompt, videoPath,
  codec, resolution: `${width}x${height}`, duration: +duration.toFixed(2),
  bytes: fs.statSync(videoPath).size,
  frames: frameStats, motion, noisy, verdict: noisy ? 'RANDOM NOISE' : 'REAL CONTENT',
  replyExcerpt: replyText,
};
fs.writeFileSync(`${OUT}/results-video-generation.json`, JSON.stringify(results, null, 2));
console.log(JSON.stringify(results, null, 2));
await browser.close();
process.exit(results.ok ? 0 : 2);
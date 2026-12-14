// End-to-end chat media verification for the Oracle WebUI.
// Usage: WEBUI_TOKEN=... node e2e-chat-media.mjs [step ...]
// Steps: image video svg tts dub music urlimage
import { chromium } from '/home/jan/frankenstein/.oracle/runtimes/mcp-browser/node_modules/playwright/index.mjs';
import fs from 'node:fs';

const BASE = 'https://oracle-prague.tail07fa76.ts.net';
const OUT = '/home/jan/frankenstein/benchmarks/2026-12-13-chat-media-e2e';
fs.mkdirSync(OUT, { recursive: true });

const steps = process.argv.slice(2);
const runAll = steps.length === 0;
const want = (s) => runAll || steps.includes(s);

const token = process.env.WEBUI_TOKEN;
if (!token) { console.error('WEBUI_TOKEN required'); process.exit(1); }

const browser = await chromium.launch({
  executablePath: '/home/jan/frankenstein/.oracle/cache/playwright/chromium-1255/chrome-linux64/chrome',
  headless: true,
});
const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1400, height: 900 } });
await ctx.addInitScript((t) => { localStorage.setItem('token', t); }, token);
const page = await ctx.newPage();
page.on('request', (r) => {
  if (r.url().includes('/api/chat/completions') && r.method() === 'POST') {
    try {
      const b = r.postDataJSON();
      console.log('REQ features:', JSON.stringify(b.features), 'model:', b.model, 'tool_ids:', JSON.stringify(b.tool_ids));
    } catch (e) { /* ignore */ }
  }
});

async function openFreshChat() {
  // Deterministic: create a chat via API, then navigate to it.
  if (!page.url().startsWith(BASE)) await page.goto(BASE, { waitUntil: 'domcontentloaded' });
  const chatId = await page.evaluate(async (t) => {
    const r = await fetch('/api/v1/chats/new', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat: { models: ['qwen4'] } }),
    });
    const j = await r.json();
    return j && j.id ? j.id : null;
  }, token);
  currentChatId = chatId;
  if (chatId) {
    await page.goto(BASE + '/c/' + chatId, { waitUntil: 'domcontentloaded' });
  }
  await page.waitForTimeout(6000);
  const prompt = page.locator('[contenteditable="true"]').first();
  await prompt.waitFor({ state: 'visible', timeout: 90000 });
  await page.waitForTimeout(2000);
  // Default model is qwen4; do not touch the picker (it can reset per-chat features).
  const modelLabel = await page.evaluate(() => {
    const el = document.querySelector('[data-testid="model-name"], button[aria-label*="model" i]');
    return el ? el.textContent.trim() : '(unknown)';
  });
  console.log('selected model:', modelLabel);
}

async function waitResponseDone(timeoutMs = 1500000) {
  // Wait until an assistant reply exists and generation has settled.
  const start = Date.now();
  let idleSince = 0;
  while (Date.now() - start < timeoutMs) {
    await page.waitForTimeout(4000);
    const state = await page.evaluate(() => {
      const stop = document.querySelector('button[aria-label*="Stop" i], [data-testid="stop-button"]');
      const streaming = !!document.querySelector('[class*="streaming"], .dot-pulse');
      const runningTool = [...document.querySelectorAll('[class*="spin"], [class*="pulse"]')]
        .some(el => el.offsetParent !== null && /running|working|executing|generating/i.test(el.closest('[class*="chip"], [class*="tool"], button')?.textContent || ''));
      // Last assistant bubble content length (crude but effective).
      const bubbles = [...document.querySelectorAll('.assistant-message, [data-role="assistant"], .prose')];
      const last = bubbles[bubbles.length - 1];
      return { busy: !!(stop && stop.offsetParent !== null) || streaming || runningTool, len: last ? (last.innerText || '').length : 0 };
    });
    if (!state.busy && state.len > 0) {
      if (!idleSince) idleSince = Date.now();
      const elapsed = Date.now() - start;
      if (elapsed > 30000 && Date.now() - idleSince > 12000) return true;
    } else if (state.busy || state.len === 0) {
      idleSince = 0;
    }
  }
  return false;
}

async function ask(prompt, mediaSel) {
  const bar = page.locator('[contenteditable="true"]').first();
  for (let attempt = 0; attempt < 3; attempt++) {
    await bar.waitFor({ state: 'visible', timeout: 60000 });
    await bar.click();
    await page.waitForTimeout(500);
    await page.keyboard.type(prompt, { delay: 10 });
    const typed = await bar.innerText();
    if (!typed.includes(prompt.slice(-30))) { console.log('type mismatch, retrying'); continue; }
    await page.keyboard.press('Enter');
    await page.waitForTimeout(4000);
    const sent = await page.evaluate((tail) => document.body.innerText.includes(tail), prompt.slice(-40));
    if (sent) break;
    console.log('send not confirmed, retrying', attempt);
  }
  if (mediaSel === 'probe-audio') {
    // Poll the real probe until an audio attachment verifies (DOM <audio> srcs
    // are often empty in this WebUI build; the API fallback checks chat files).
    const start = Date.now();
    let found = [];
    while (Date.now() - start < 900000) {
      found = await probeAudios(/audio\/(wav|mpeg|mp3)/);
      if (found.length) break;
      await page.waitForTimeout(15000);
    }
    if (!found.length) console.log('WARNING: no verified audio attachment after 15 min');
    await page.waitForTimeout(8000); // let the turn finish and metadata settle
  } else {
    const ok = await waitResponseDone();
    if (!ok) console.log('WARNING: response settle timed out');
    await page.waitForTimeout(3000);
  }
}

async function waitForMedia(sel, timeoutMs = 420000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const n = await page.evaluate((s) => document.querySelectorAll(s).length, sel);
    if (n > 0) return true;
    await page.waitForTimeout(5000);
  }
  return false;
}

// Verify a media element really resolved to the expected payload (not a UI avatar).
async function probeImages(expectSvg) {
  return page.evaluate(async (wantSvg) => {
    const skip = /favicon|profile\/image|models\/model\/profile/;
    const imgs = [...document.querySelectorAll('img')].filter(i => !skip.test(i.src));
    const out = [];
    for (const i of imgs) {
      let type = '';
      try {
        const r = await fetch(i.src, { method: 'HEAD' });
        type = r.headers.get('content-type') || '';
      } catch (e) { /* ignore */ }
      out.push({ src: i.src.slice(0, 140), w: i.naturalWidth, h: i.naturalHeight, type });
    }
    if (wantSvg) return out.filter(i => i.type.startsWith('image/svg'));
    return out.filter(i => (i.w > 100 && i.h > 100) || i.type.startsWith('image/'));
  }, expectSvg);
}

let currentChatId = null;

async function probeAudios(expectType) {
  // Primary: DOM <audio> elements. This WebUI build often renders them with an
  // empty src, so also verify every audio attachment recorded on the chat via
  // the API (the same files the chat message carries).
  return page.evaluate(async ({ wantSrc, t, chatId, base }) => {
    const want = new RegExp(wantSrc);
    const out = [];
    const seen = new Set();
    for (const a of document.querySelectorAll('audio')) {
      const src = a.currentSrc || a.src || '';
      if (!src) continue;
      let type = '', len = 0;
      try {
        const r = await fetch(src, { headers: { Authorization: 'Bearer ' + t } });
        type = r.headers.get('content-type') || '';
        len = (await r.arrayBuffer()).byteLength;
      } catch (e) { /* ignore */ }
      seen.add(src.split('?')[0]);
      out.push({ via: 'dom', src: src.slice(0, 140), dur: a.duration, type, len });
    }
    if (chatId) {
      try {
        const r = await fetch(`${base}/api/v1/chats/${chatId}`, { headers: { Authorization: 'Bearer ' + t } });
        const j = await r.json();
        const raw = (j.chat && j.chat.history && j.chat.history.messages) || {};
        const msgs = Array.isArray(raw) ? raw : Object.values(raw); // id-keyed map in this build
        for (const m of msgs) {
          for (const f of (m.files || [])) {
            if (f.type !== 'audio') continue;
            const url = `${base}${f.url}`;
            if (seen.has(url)) continue;
            let type = '', len = 0;
            try {
              const fr = await fetch(url, { headers: { Authorization: 'Bearer ' + t } });
              type = fr.headers.get('content-type') || '';
              len = (await fr.arrayBuffer()).byteLength;
            } catch (e) { /* ignore */ }
            out.push({ via: 'api', name: f.name, src: url.slice(0, 140), type, len });
          }
        }
      } catch (e) { /* ignore */ }
    }
    return out.filter(a => want.test(a.type) && a.len > 20000);
  }, { wantSrc: expectType.source, t: token, chatId: currentChatId, base: BASE });
}

async function probeVideos() {
  return page.evaluate(() => [...document.querySelectorAll('video')]
    .map(v => ({ src: (v.currentSrc || v.src || '').slice(0, 140), dur: v.duration, ready: v.readyState }))
    .filter(v => v.src && v.dur >= 1.5));
}

async function shot(name) {
  const p = `${OUT}/${name}.png`;
  await page.screenshot({ path: p, fullPage: false });
  console.log('screenshot:', p);
}

const results = {};

if (want('image')) {
  await openFreshChat();
  await ask('Please generate an image of a red fox sitting in snow. Use the built-in generate_image tool for a raster photo-style picture — do NOT use draw_svg.');
  const info = await probeImages(false);
  results.image = { ok: info.some(i => i.w > 100), imgs: info };
  await shot('image');
}

if (want('video')) {
  await openFreshChat();
  await ask('Please create a short video of a bouncing blue ball. Use the built-in generate_video tool (Wan2.2) for an mp4 — do NOT use draw_svg.');
  const info = await probeVideos();
  results.video = { ok: info.length > 0, vids: info };
  await shot('video');
}

if (want('svg')) {
  await openFreshChat();
  await ask('Please draw an SVG image of a simple yellow sun with rays using the unlimited-svg model and the draw_svg function, and show it in the chat.');
  const info = await probeImages(true);
  results.svg = { ok: info.length > 0, imgs: info };
  await shot('svg');
}

if (want('tts')) {
  await openFreshChat();
  await ask('Please use the speak function to generate speech audio saying: Hello from the Oracle server, this is end to end voice verification.', 'probe-audio');
  const info = await probeAudios(/audio\/(wav|mpeg|mp3)/);
  results.tts = { ok: info.length > 0, audios: info };
  await shot('tts');
}

if (want('dub')) {
  await openFreshChat();
  await ask('Please use the dub_voice function to dub this line in a female British accent voice: The Oracle server is online and all systems are nominal.', 'probe-audio');
  const info = await probeAudios(/audio\/(wav|mpeg|mp3)/);
  results.dub = { ok: info.length > 0, audios: info };
  await shot('dub');
}

if (want('music')) {
  await openFreshChat();
  await ask('Please compose a short cheerful ukulele song about server racks using the compose_music function, about 15 seconds long.', 'probe-audio');
  const info = await probeAudios(/audio\/(mpeg|wav)/);
  results.music = { ok: info.length > 0, audios: info };
  await shot('music');
}

if (want('urlimage')) {
  await openFreshChat();
  await ask('Use the fetch_url tool with fetch_with_images on https://en.wikipedia.org/wiki/Red_fox and then embed the best extracted image inline in your reply as a markdown image, e.g. ![red fox](URL). I want to see the picture rendered inside this chat.');
  const info = await page.evaluate(async () => {
    const skip = /favicon|profile\/image|models\/model\/profile/;
    const imgs = [...document.querySelectorAll('img')].filter(i => !skip.test(i.src));
    const out = [];
    for (const i of imgs) {
      let type = '';
      try {
        const r = await fetch(i.src, { method: 'HEAD' });
        type = r.headers.get('content-type') || '';
      } catch (e) { /* ignore */ }
      out.push({ src: i.src.slice(0, 160), w: i.naturalWidth, h: i.naturalHeight, type });
    }
    return out.filter(i => i.src.startsWith('http') && i.w > 100);
  });
  results.urlimage = { ok: info.length > 0, imgs: info };
  await shot('urlimage');
}

console.log(JSON.stringify(results, null, 2));
fs.writeFileSync(`${OUT}/results-${steps.join('-') || 'all'}.json`, JSON.stringify(results, null, 2));
await browser.close();

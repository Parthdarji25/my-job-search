// Draws the app icons and the social preview from the one mark: node scripts/icons.mjs
import { chromium } from "@playwright/test";

const out = "apps/web/public";
const mark = (radius, scale = 1) => `<svg viewBox="0 0 32 32" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
  <rect width="32" height="32" rx="${radius}" fill="#1f4fd8"/>
  <g transform="translate(16 16) scale(${scale}) translate(-16 -16)"><path d="M8 20.5 24 8l-5.2 16-3.6-6.1z" fill="#fff"/></g></svg>`;
const browser = await chromium.launch({ channel: process.env.CI ? undefined : "chrome" });
const page = await browser.newPage();
const draw = async (name, width, height, html) => {
  await page.setViewportSize({ width, height });
  await page.setContent(`<body style="margin:0;width:${width}px;height:${height}px">${html}</body>`);
  await page.screenshot({ path: `${out}/${name}.png`, omitBackground: true });
};
await draw("icon-192", 192, 192, mark(7));
await draw("icon-512", 512, 512, mark(7));
await draw("icon-maskable", 512, 512, mark(0, 0.75));
await draw("apple-icon", 180, 180, mark(0));
await draw(
  "social",
  1200,
  630,
  `<div style="box-sizing:border-box;width:100%;height:100%;padding:90px;background:#f6f6f3;color:#1b1c1a;font-family:Inter,'Segoe UI',sans-serif;display:flex;flex-direction:column;justify-content:space-between">
    <div style="display:flex;align-items:center;gap:24px;font-size:48px;font-weight:600"><span style="width:72px;height:72px">${mark(7)}</span>JobPilot</div>
    <div style="font-size:76px;line-height:1.15;font-weight:600;max-width:950px">Know where every application stands.</div>
    <div style="display:flex;gap:12px">${["#3f6283", "#3f6283", "#3f6283", "#3f6283", "#dddcd6"].map((c) => `<span style="height:12px;flex:1;border-radius:6px;background:${c}"></span>`).join("")}</div></div>`,
);
await browser.close();

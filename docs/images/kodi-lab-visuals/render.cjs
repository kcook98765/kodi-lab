/* Render standalone SVG plates at their authored sizes using Playwright Chromium. */
const fs = require('node:fs/promises');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const folders = new Set(['brand', 'architecture']);
const [outputFolder, ...requested] = process.argv.slice(2);

async function render() {
  if (!outputFolder || requested.some((folder) => !folders.has(folder))) {
    throw new Error('Usage: node render.cjs OUTPUT_DIR [brand] [architecture]');
  }
  const browser = await chromium.launch({
    executablePath: process.env.KODI_LAB_VISUAL_CHROMIUM,
  });
  const failures = [];
  try {
    const page = await browser.newPage();
    for (const folder of requested.length ? requested : folders) {
      const source = path.join(__dirname, folder);
      const destination = path.join(outputFolder, folder);
      await fs.mkdir(destination, { recursive: true });
      for (const file of (await fs.readdir(source)).sort()) {
        if (!file.endsWith('.svg')) continue;
        await page.goto(pathToFileURL(path.join(source, file)).href);
        const {width, height, issues} = await page.evaluate(async () => {
          await document.fonts.ready;
          const svg = document.documentElement;
          const { width, height } = svg.viewBox.baseVal;
          const issues = [];
          for (const text of svg.querySelectorAll('text')) {
            const bounds = text.getBBox();
            const card = text.closest('[data-box]');
            const [x, y, w, h] = card
              ? card.getAttribute('data-box').split(' ').map(Number)
              : [0, 0, width, height];
            if (bounds.x < x + 5 || bounds.x + bounds.width > x + w - 5 ||
                bounds.y < y + 5 || bounds.y + bounds.height > y + h - 5) {
              issues.push(text.textContent.trim());
            }
          }
          return {width, height, issues};
        });
        await page.setViewportSize({width, height});
        await page.screenshot({
          path: path.join(destination, file.replace(/\.svg$/, '.png')),
          omitBackground: true,
          animations: 'disabled',
        });
        failures.push(...issues.map((issue) => `${file}: ${issue}`));
        console.log(`${folder}/${file} ${width}×${height} · ${issues.length} text bounds issues`);
      }
    }
  } finally {
    await browser.close();
  }
  if (failures.length) throw new Error(failures.join('\n'));
}

render().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});

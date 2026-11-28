const { chromium } = require('playwright');
(async () => {
  const [,, url, out, w, h, hover] = process.argv;
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: +w || 1280, height: +h || 800 }, deviceScaleFactor: 1 });
  const logs = [];
  p.on('console', m => logs.push(m.type() + ': ' + m.text()));
  p.on('pageerror', e => logs.push('pageerror: ' + e.message));
  await p.goto(url);
  await p.waitForTimeout(6000);
  if (hover) { const [x, y] = hover.split(',').map(Number); await p.mouse.move(x, y); await p.waitForTimeout(800); }
  await p.screenshot({ path: out });
  console.log(logs.slice(0, 15).join('\n'));
  await b.close();
})();

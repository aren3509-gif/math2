const { readFileSync, writeFileSync, existsSync } = require('node:fs');
const { chromium } = require('playwright');
const katex = require('katex');
const path = require('node:path');
const { marked } = require('marked');

const katexCssPath = require.resolve('katex/dist/katex.min.css');
const katexCss = readFileSync(katexCssPath, 'utf8').replace(/url\((fonts\/[^)]+)\)/g, (_, filename) => {
  const data = readFileSync(path.join(path.dirname(katexCssPath), filename));
  return `url(data:font/${path.extname(filename).slice(1)};base64,${data.toString('base64')})`;
});

function renderPage({text, formulas}) {
  const renderer = new marked.Renderer();
  renderer.html = token => token.raw.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const markdown = marked.parse(text, {renderer});
  const content = markdown.replace(/MATHSLOT(\d+)END/g, (_, index) => {
    const {tex, display} = formulas[Number(index)];
    return katex.renderToString(tex, {displayMode: display, output: 'html', strict: 'error', throwOnError: true, trust: false});
  });
  return `<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>${katexCss}
    body { margin: 0; padding: 0; color: #161616; background: white; font: 18px/1.6 "Noto Sans CJK SC",sans-serif; }
    main { box-sizing: border-box; padding: 14px 16px; }
    p, li { overflow-wrap: anywhere; }
    main > :first-child { margin-top: 0; }
    main > :last-child { margin-bottom: 0; }
    h1,h2,h3,h4 { font-size: 1.15em; line-height: 1.5; }
    .katex-display { margin: .65em 0; }
    .katex-display > .katex { display: inline-block; }
    </style><main>${content}</main></html>`;
}

async function check(page, mathCount, viewportWidth) {
  return page.evaluate(({mathCount, viewportWidth}) => {
    const main = document.querySelector('main');
    const boxes = [...main.querySelectorAll('.katex')];
    const styles = getComputedStyle(main);
    const left = parseFloat(styles.paddingLeft);
    const right = viewportWidth - parseFloat(styles.paddingRight);
    if (boxes.length !== mathCount || /MATHSLOT\d+END|\\begin\{|\\d?frac\{/.test(main.innerText)) return '公式数量不符或有源码露出';
    for (const box of boxes) {
      const size = parseFloat(getComputedStyle(box).fontSize);
      const width = box.getBoundingClientRect().width;
      if (width > right - left) {
        box.style.fontSize = `${Math.max(16, size * (right - left - 1) / width)}px`;
      }
    }
    if (document.documentElement.scrollWidth > viewportWidth || boxes.some(box => {
      const r = box.getBoundingClientRect();
      return r.left < left - 1 || r.right > right + 1;
    })) return '内容横向超宽';
    if (main.getBoundingClientRect().height > 7000) return '图文过长，请分段';
    return null;
  },{mathCount, viewportWidth});
}

async function renderWidePreview(page, inputPath, outputPath) {
  if (!inputPath || !outputPath) throw new Error('宽图排版需要源 PNG 和新的输出 PNG 路径');
  const source = readFileSync(inputPath);
  const pngHeader = Buffer.from('89504e470d0a1a0a', 'hex');
  if (!source.subarray(0, 8).equals(pngHeader)) throw new Error('输入须为 PNG');
  const width = source.readUInt32BE(16);
  const height = source.readUInt32BE(20);
  if (width <= 2 * height) throw new Error('这张图没有超过 2:1，沿用原件即可');
  const margin = Math.max(16, Math.ceil(width / 30));
  const canvasWidth = 2 * Math.ceil((width + 2 * margin) / 2);
  const canvasHeight = canvasWidth / 2;
  await page.setViewportSize({width: canvasWidth, height: canvasHeight});
  const left = Math.floor((canvasWidth - width) / 2);
  const top = Math.floor((canvasHeight - height) / 2);
  await page.setContent(`<style>body{margin:0;background:white}img{position:absolute;left:${left}px;top:${top}px}</style><img alt="" src="data:image/png;base64,${source.toString('base64')}">`);
  await page.locator('img').evaluate(image => image.decode());
  const screenshot = await page.screenshot({type: 'png'});
  writeFileSync(outputPath, screenshot, {flag: 'wx'});
}

async function main() {
  const wide = process.argv[2] === '--宽图排版';
  const input = wide ? null : JSON.parse(readFileSync(0, 'utf8'));
  const executable = process.env.MATH2_CHROMIUM || (wide && ['/usr/bin/chromium', '/usr/bin/chromium-browser'].find(existsSync));
  const launchOptions = executable ? {executablePath: executable} : {};
  const browser = await chromium.launch(launchOptions);
  try {
    const page = await browser.newPage({deviceScaleFactor: wide ? 1 : 2, viewport:{width:390,height:844}});
    await page.route('**/*', route => route.abort());
    if (wide) {
      await renderWidePreview(page, process.argv[3], process.argv[4]);
      return;
    }
    for (const segment of input.segments) {
      const html = renderPage(segment);
      for (const width of [320, 360, 390, 430]) {
        await page.setViewportSize({width, height:844});
        await page.setContent(html);
        await page.evaluate(() => document.fonts.ready);
        const failure = await check(page, segment.formulas.length, width);
        if (failure) throw new Error(`${width} 像素：${failure}`);
        if (width === 390) {
          await page.locator('main').screenshot({path: segment.path, animations:'disabled'});
        }
      }
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});

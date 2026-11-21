const { readFileSync } = require('node:fs');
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

async function main() {
  const input = JSON.parse(readFileSync(0, 'utf8'));
  const launchOptions = process.env.MATH2_CHROMIUM ? {executablePath: process.env.MATH2_CHROMIUM} : {};
  const browser = await chromium.launch(launchOptions);
  try {
    const page = await browser.newPage({deviceScaleFactor: 2, viewport:{width:390,height:844}});
    await page.route('**/*', route => route.abort());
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

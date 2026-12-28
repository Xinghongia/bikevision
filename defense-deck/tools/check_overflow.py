"""检查 slides/*.html 在 1920×1080 画布上有没有元素超出画布或文字横向溢出。"""
import glob, json, os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = sorted(glob.glob(os.path.join(ROOT, 'slides', '*.html')))

JS = r"""
() => {
  const out = [];
  const vw = 1920, vh = 1080;
  const all = [...document.body.querySelectorAll('*')].filter(e => !['SCRIPT','STYLE','BR'].includes(e.tagName));
  for (const e of all) {
    const r = e.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.left < -1 || r.top < -1 || r.right > vw + 1 || r.bottom > vh + 1) {
      out.push({k:'out-of-canvas', tag:e.tagName, cls:(e.className||'').toString().slice(0,40), txt:(e.textContent||'').trim().slice(0,40), l:Math.round(r.left), t:Math.round(r.top), r:Math.round(r.right), b:Math.round(r.bottom)});
    }
    const cs = getComputedStyle(e);
    if (cs.whiteSpace === 'nowrap' && e.children.length === 0 && e.scrollWidth > e.clientWidth + 1) {
      out.push({k:'text-overflow', tag:e.tagName, cls:(e.className||'').toString().slice(0,40), txt:(e.textContent||'').trim().slice(0,40), sw:e.scrollWidth, cw:e.clientWidth});
    }
  }
  for (const e of all) {
    const cs = getComputedStyle(e);
    if (cs.whiteSpace === 'nowrap' && e.children.length > 0 && e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0) {
      out.push({k:'box-overflow', tag:e.tagName, cls:(e.className||'').toString().slice(0,40), txt:(e.textContent||'').trim().slice(0,40), sw:e.scrollWidth, cw:e.clientWidth});
    }
  }
  return out;
}
"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1920, 'height': 1080})
    for f in files:
        pg.goto('file:///' + f.replace('\\', '/'))
        pg.wait_for_timeout(350)
        res = pg.evaluate(JS)
        if res:
            print('==', os.path.basename(f))
            seen = set()
            for x in res:
                key = (x['k'], x.get('txt', ''), x.get('sw'), x.get('cw'), x.get('r'), x.get('b'))
                if key in seen:
                    continue
                seen.add(key)
                print('  ', json.dumps(x, ensure_ascii=False))
        else:
            print('OK', os.path.basename(f))
    b.close()

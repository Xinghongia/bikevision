"""找出会在 PPTX 里出问题的“隐形换行”：块级 span 分行、以及靠容器宽度自然折行的文字。"""
import glob, os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = sorted(glob.glob(os.path.join(ROOT, 'slides', '*.html')))

JS = r"""
() => {
  const out = {block: [], wrap: []};
  // 1) 一个容器里的直接子元素是块级、各自带文字（HTML 里靠 display:block 分行，PPTX 会并成一行）
  const blockSet = new Set();
  for (const e of document.body.querySelectorAll('*')) {
    const kids = [...e.children].filter(k => k.tagName !== 'BR' && (k.textContent || '').trim());
    if (kids.length >= 2) {
      const styles = kids.map(k => getComputedStyle(k).display);
      if (styles.every(d => d === 'block' || d === 'flex' || d === 'grid') && kids.every(k => !k.querySelector('div,section,ul,ol,figure,img'))) {
        const key = e.tagName + '.' + (e.className || '');
        if (!blockSet.has(key)) {
          blockSet.add(key);
          out.block.push({el: key, n: kids.length, txt: (e.textContent || '').trim().slice(0, 40)});
        }
      }
    }
  }
  // 2) 文本节点在渲染时占了多行（自然折行）
  const seen = new Set();
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = w.nextNode())) {
    const t = node.textContent.trim();
    if (!t) continue;
    const p = node.parentElement;
    if (!p) continue;
    const cs = getComputedStyle(p);
    if (cs.whiteSpace === 'nowrap') continue;
    const r = document.createRange();
    r.selectNodeContents(node);
    const rects = [...r.getClientRects()].filter(x => x.width > 1 && x.height > 1);
    const tops = new Set(rects.map(x => Math.round(x.top)));
    if (tops.size > 1) {
      const key = p.tagName + '.' + (p.className || '') + '|' + t.slice(0, 24);
      if (!seen.has(key)) {
        seen.add(key);
        out.wrap.push({el: p.tagName + '.' + (p.className || ''), lines: tops.size, txt: t.slice(0, 50)});
      }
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
        pg.wait_for_timeout(250)
        res = pg.evaluate(JS)
        if res['block'] or res['wrap']:
            print('==', os.path.basename(f))
            for x in res['block']:
                print('  BLOCK', x['el'], '×', x['n'], '|', x['txt'])
            for x in res['wrap']:
                print('  WRAP ', x['el'], f"({x['lines']} lines)", '|', x['txt'])
    b.close()

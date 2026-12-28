"""粗略体检 PPTX：文本框是否超出画布、带字形状是否互相压叠、备注是否写入。"""
import sys
from pptx import Presentation
from pptx.util import Emu

path = sys.argv[1] if len(sys.argv) > 1 else "BikeVision-课程设计答辩.pptx"
prs = Presentation(path)
W, H = prs.slide_width, prs.slide_height
print("size:", round(W / 914400, 2), "x", round(H / 914400, 2), "inch; slides:", len(prs.slides))

def box(sh):
    return (sh.left or 0, sh.top or 0, (sh.left or 0) + (sh.width or 0), (sh.top or 0) + (sh.height or 0))

def text_of(sh):
    if not sh.has_text_frame:
        return ""
    return " ".join(p.text for p in sh.text_frame.paragraphs).strip()

for i, s in enumerate(prs.slides, 1):
    issues = []
    texts = []
    for sh in s.shapes:
        l, t, r, b = box(sh)
        if l < -10000 or t < -10000 or r > W + 10000 or b > H + 10000:
            issues.append(f"OUT {sh.shape_type} {text_of(sh)[:24]!r} l={l/914400:.2f} t={t/914400:.2f} r={r/914400:.2f} b={b/914400:.2f}")
        tx = text_of(sh)
        if tx:
            texts.append((sh, tx))
    # 文本框两两压叠（重叠面积超过较小框 18% 才报）
    for a in range(len(texts)):
        sa, ta = texts[a]
        la, tpa, ra, ba = box(sa)
        for c in range(a + 1, len(texts)):
            sb, tb = texts[c]
            lb, tpb, rb, bb = box(sb)
            ix = max(0, min(ra, rb) - max(la, lb))
            iy = max(0, min(ba, bb) - max(tpa, tpb))
            if ix <= 0 or iy <= 0:
                continue
            inter = ix * iy
            small = min((ra - la) * (ba - tpa), (rb - lb) * (bb - tpb))
            if small and inter / small > 0.18:
                issues.append(f"OVERLAP {ta[:26]!r} <-> {tb[:26]!r} ({inter/small:.0%})")
    notes = ""
    if s.has_notes_slide:
        notes = s.notes_slide.notes_text_frame.text if s.notes_slide.notes_text_frame else ""
    if not notes.strip():
        issues.append("NO NOTES")
    if issues:
        print(f"-- slide {i}:")
        for x in issues[:12]:
            print("   ", x)
    else:
        print(f"OK slide {i}")

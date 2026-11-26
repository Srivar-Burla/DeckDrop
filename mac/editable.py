"""Editable mode for html2pptx: rebuild each slide from native PowerPoint objects.

Chrome renders the HTML as usual. Then, for each slide, the page reports every
element's position and computed style, and the slide is rebuilt from:
  * text boxes (font, size, weight, italic, colour, spacing, alignment, links),
  * shapes for boxes with a solid fill and/or border (rounded corners kept),
  * pictures for <img>, <svg>, <canvas> and <video> (charts stay pictures),
  * one background picture, only for what PowerPoint can't rebuild: gradients,
    background images, shadows, pseudo-element glyphs, rotated content.
"""
import io
import os
import re
import sys

from lxml import etree
from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

# Reads the slide (or the page, for pages without sections) and tags elements.
# Returns geometry in CSS px relative to the root's box.
EXTRACT_JS = r"""
(rootSel) => {
  const root = rootSel ? document.querySelector(rootSel) : document.body;
  const R = rootSel ? root.getBoundingClientRect()
                    : { left: -window.scrollX, top: -window.scrollY, width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight };
  const scale = rootSel && root.offsetWidth ? R.width / root.offsetWidth : 1;
  const rgba = c => { const m = (c || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const rel = r => ({ x: r.left - R.left, y: r.top - R.top, w: r.width, h: r.height });
  const skipEl = el => el.closest('aside.notes, [data-h2p-hide], script, style, noscript, template, head');
  const visible = el => el.checkVisibility ? el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : true;
  const opacityOf = el => { let o = 1; for (let e = el; e && e !== document.documentElement; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; };
  const tilted = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const t = getComputedStyle(e).transform; if (t && t !== 'none') { const m = new DOMMatrix(t); if (Math.abs(m.b) > 1e-3 || Math.abs(m.c) > 1e-3) return true; } } return false; };
  const inSvg = el => !!el.closest('svg');
  const id = el => el.dataset.h2pId || (el.dataset.h2pId = String(window.__h2pUid = (window.__h2pUid || 0) + 1));
  const rules = [];

  // ---- ::before / ::after with text or a visible box (bullets, arrows, dots):
  // turn them into real elements with the same computed style, so they become
  // native text and shapes too (left in a picture they'd sit under the boxes).
  for (const el of [...root.querySelectorAll('*')]) {
    if (skipEl(el) || inSvg(el) || el.dataset.h2pPx) continue;
    for (const ps of ['::before', '::after']) {
      const s = getComputedStyle(el, ps);
      const m = s.content && s.content.match(/^"((?:[^"\\]|\\.)*)"$/);
      if (!m || s.display === 'none') continue;
      const text = m[1].replace(/\\(.)/g, '$1');
      const boxy = (rgba(s.backgroundColor) || [0, 0, 0, 0])[3] > 0.01 || parseFloat(s.borderTopWidth) > 0 || parseFloat(s.borderLeftWidth) > 0;
      if (!text.trim() && !boxy) continue;
      const span = document.createElement('span');
      for (let k = 0; k < s.length; k++) { const p = s[k]; span.style.setProperty(p, s.getPropertyValue(p)); }
      span.style.setProperty('content', 'normal');
      span.textContent = text;
      span.dataset.h2pPseudo = '';
      if (ps === '::before') el.insertBefore(span, el.firstChild); else el.appendChild(span);
      el.dataset.h2pPx = (el.dataset.h2pPx || '') + ps;
    }
  }
  // List markers (bullets, numbers) become real text too.
  const MARK = { disc: '•', circle: '◦', square: '▪' };
  for (const li of [...root.querySelectorAll('li')]) {
    const s = getComputedStyle(li);
    if (s.display !== 'list-item' || s.listStyleType === 'none' || li.dataset.h2pLi || skipEl(li) || !visible(li)) continue;
    let m = MARK[s.listStyleType];
    if (!m && /decimal|roman|alpha|latin/.test(s.listStyleType)) {
      const ol = li.parentElement, kids = [...ol.children].filter(x => x.tagName === 'LI');
      const n = (parseInt(ol.getAttribute('start')) || 1) + kids.indexOf(li);
      m = /roman/.test(s.listStyleType) ? ['i','ii','iii','iv','v','vi','vii','viii','ix','x'][n - 1] || n
        : /alpha|latin/.test(s.listStyleType) ? String.fromCharCode(96 + n) : n;
      if (/upper/.test(s.listStyleType)) m = String(m).toUpperCase();
      m += '.';
    }
    if (!m) continue;
    const span = document.createElement('span');
    span.textContent = m;
    span.dataset.h2pPseudo = '';
    const out = s.listStylePosition !== 'inside';
    span.style.cssText = out ? 'position:absolute;right:100%;top:0;padding-right:.45em;white-space:nowrap;display:block;text-align:right' : 'padding-right:.35em';
    if (out && s.position === 'static') li.style.position = 'relative';
    li.insertBefore(span, li.firstChild);
    li.style.setProperty('list-style-type', 'none', 'important');
    li.dataset.h2pLi = '1';
  }
  if (!document.getElementById('h2p-px')) {
    const st = document.createElement('style'); st.id = 'h2p-px';
    st.textContent = '[data-h2p-px*="::before"]::before{content:none!important}[data-h2p-px*="::after"]::after{content:none!important}';
    document.head.appendChild(st);
  }

  // ---- shapes and pictures, in document order (roughly paint order) ----
  const items = [];
  const PIC = 'img, svg, canvas, video, picture, iframe, object, embed';
  // The deck's position indicators (dots, counter, progress bar) sit outside the
  // slide; html2pptx tags them data-h2p-ind and they are rebuilt on every slide.
  const extras = rootSel ? [...document.querySelectorAll('[data-h2p-ind]')].filter(x => !root.contains(x)) : [];
  const everything = [...root.querySelectorAll('*')];
  extras.forEach(x => everything.push(x, ...x.querySelectorAll('*')));
  for (const el of everything) {
    if (skipEl(el) || !visible(el)) continue;
    if (inSvg(el) && el.tagName.toLowerCase() !== 'svg') continue;
    if (el.closest('svg') && el.closest('svg') !== el) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 0.5 || r.height < 0.5) continue;
    const isPic = el.matches(PIC) && !(el.parentElement && el.parentElement.closest(PIC));
    if (isPic) { items.push(Object.assign({ kind: 'pic', id: id(el) }, rel(r))); continue; }
    if (el === root) continue;
    const cs = getComputedStyle(el);
    if (tilted(el)) continue;                              // stays in the background picture
    if (cs.backgroundImage && cs.backgroundImage !== 'none') continue;
    const bg = rgba(cs.backgroundColor);
    const sides = ['Top', 'Right', 'Bottom', 'Left'].map(s => ({
      w: cs['border' + s + 'Style'] === 'none' || cs['border' + s + 'Style'] === 'hidden' ? 0 : parseFloat(cs['border' + s + 'Width']) || 0,
      c: rgba(cs['border' + s + 'Color']), st: cs['border' + s + 'Style'] }));
    const hasBg = bg && bg[3] > 0.01;
    const shown = sides.filter(s => s.w > 0 && s.c && s.c[3] > 0.01);
    if (!hasBg && !shown.length) continue;
    const same = shown.length === 4 && shown.every(s => s.w === shown[0].w && s.c.join() === shown[0].c.join() && s.st === shown[0].st);
    const rad = ['borderTopLeftRadius', 'borderTopRightRadius', 'borderBottomRightRadius', 'borderBottomLeftRadius']
      .map(k => { const v = cs[k].split(' ')[0]; return v.endsWith('%') ? parseFloat(v) / 100 * Math.min(r.width, r.height) : parseFloat(v) || 0; });
    items.push(Object.assign({ kind: 'box', id: id(el), name: (el.className && el.className.baseVal === undefined ? String(el.className) : el.tagName).trim().split(/\s+/)[0] || el.tagName.toLowerCase(),
      fill: hasBg ? bg : null, border: same ? { w: shown[0].w, c: shown[0].c, dash: shown[0].st } : null,
      edges: same ? [] : shown.map(s => ({ side: sides.indexOf(s), w: s.w, c: s.c })),
      radius: rad, opacity: opacityOf(el) }, rel(r)));
    el.dataset.h2pBox = '';
  }

  // ---- text: group text nodes by their block (nearest non-inline box) ----
  const blockOf = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const d = getComputedStyle(e).display; if (d !== 'inline' && d !== 'contents') return e; } return root; };
  const groups = new Map(); const order = [];
  for (const r0 of [root, ...extras]) {
  const walker = document.createTreeWalker(r0, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = walker.currentNode; n; n = walker.nextNode()) {
    if (n.nodeType === 1) {
      if (n.tagName === 'BR' && !skipEl(n)) { const b = blockOf(n.parentElement); if (groups.has(b)) groups.get(b).push({ br: true }); }
      continue;
    }
    const el = n.parentElement;
    if (!el || skipEl(el) || inSvg(el) || el.closest('select, textarea, input, button[hidden]')) continue;
    if (!n.data.trim() && !/pre/.test(getComputedStyle(el).whiteSpace)) { const b = blockOf(el); if (groups.has(b)) groups.get(b).push({ space: true, el }); continue; }
    if (!visible(el)) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    const rects = [...range.getClientRects()].filter(q => q.width > 0 && q.height > 0);
    if (!rects.length) continue;
    const cs = getComputedStyle(el);
    const fill = cs.webkitTextFillColor && rgba(cs.webkitTextFillColor);
    const gradientText = (cs.webkitBackgroundClip === 'text' || cs.backgroundClip === 'text');
    if (tilted(el) || gradientText || (fill && fill[3] === 0 && rgba(cs.color)[3] > 0)) {
      rules.push(`[data-h2p-id="${id(el)}"]{color:${cs.color}!important;-webkit-text-fill-color:${cs.webkitTextFillColor || cs.color}!important}`);
      continue;                                            // kept in the background picture
    }
    const b = blockOf(el);
    if (!groups.has(b)) { groups.set(b, []); order.push(b); }
    groups.get(b).push({ node: n, el, rects });
    el.dataset.h2pT = id(el);
  }
  }

  const texts = [];
  for (const b of order) {
    const parts = groups.get(b); const bcs = getComputedStyle(b);
    const pre = /pre/.test(bcs.whiteSpace);
    const runs = []; let all = []; let lastSpace = true;
    for (const p of parts) {
      if (p.br) { runs.push({ br: true }); lastSpace = true; continue; }
      if (p.space) { if (!lastSpace && runs.length) { runs[runs.length - 1].t += ' '; lastSpace = true; } continue; }
      const cs = getComputedStyle(p.el);
      let t = p.node.data;
      if (!pre) { t = t.replace(/[\t\n\r ]+/g, ' '); if (lastSpace) t = t.replace(/^ /, ''); }
      if (!t) continue;
      const tt = cs.textTransform;
      if (tt === 'uppercase') t = t.toUpperCase(); else if (tt === 'lowercase') t = t.toLowerCase();
      else if (tt === 'capitalize') t = t.replace(/(^|\s)(\S)/g, (m, a, c) => a + c.toUpperCase());
      lastSpace = /\s$/.test(t);
      const col = rgba(cs.color) || [0, 0, 0, 1];
      const a = p.el.closest('a[href]');
      runs.push({ t, font: cs.fontFamily, size: parseFloat(cs.fontSize) * scale, weight: parseInt(cs.fontWeight) || 400,
        italic: cs.fontStyle !== 'normal', underline: /underline/.test(cs.textDecorationLine), strike: /line-through/.test(cs.textDecorationLine),
        color: [col[0], col[1], col[2], col[3] * opacityOf(p.el)], spacing: (parseFloat(cs.letterSpacing) || 0) * scale,
        href: a && /^(https?:|mailto:)/.test(a.href) ? a.href : null, vsup: cs.verticalAlign === 'super' ? 1 : cs.verticalAlign === 'sub' ? -1 : 0 });
      all = all.concat(p.rects);
    }
    while (runs.length && runs[runs.length - 1].br) runs.pop();
    if (runs.length && !runs[runs.length - 1].br) runs[runs.length - 1].t = runs[runs.length - 1].t.replace(/ $/, '');
    if (!runs.some(r => r.t && r.t.trim())) continue;
    const L = Math.min(...all.map(q => q.left)), T = Math.min(...all.map(q => q.top));
    const Rt = Math.max(...all.map(q => q.right)), B = Math.max(...all.map(q => q.bottom));
    const tops = [...new Set(all.map(q => Math.round(q.top / 4)))];
    const fs = parseFloat(bcs.fontSize);
    const lines = Math.round((B - T) / ((parseFloat(bcs.lineHeight) || fs * 1.2) * scale)) || 1;
    // The block's own content box, when this text is all it holds.
    const br = b.getBoundingClientRect();
    const pad = k => parseFloat(bcs['padding' + k]) * scale + parseFloat(bcs['border' + k + 'Width']) * scale;
    const cb = { left: br.left + pad('Left'), right: br.right - pad('Right') };
    const own = ![...b.querySelectorAll('*')].some(e => e !== b && groups.has(e));
    let align = bcs.textAlign; if (align === 'start') align = bcs.direction === 'rtl' ? 'right' : 'left'; if (align === 'end') align = 'right';
    const x0 = own && cb.right - cb.left > 4 ? cb.left : L, x1 = own && cb.right - cb.left > 4 ? cb.right : Rt;
    texts.push({ x: x0 - R.left, y: T - R.top, w: x1 - x0, h: B - T, inkL: L - R.left, inkR: Rt - R.left,
      align, oneLine: lines <= 1 && tops.length <= 2, lineHeight: (bcs.lineHeight === 'normal' ? fs * 1.2 : parseFloat(bcs.lineHeight)) * scale,
      runs, name: (typeof b.className === 'string' && b.className.trim().split(/\s+/)[0]) || b.tagName.toLowerCase() });
  }

  return { W: R.width, H: R.height, items, texts, rules };
}
"""

# Passes used to take the pictures: text hidden (for <svg>/<img> pictures), then
# also native boxes and pictures hidden (for the background picture).
PASS_CSS = """
html.h2p-notext [data-h2p-t]{color:transparent!important;-webkit-text-fill-color:transparent!important;
  text-shadow:none!important;text-decoration-color:transparent!important}
html.h2p-nobox [data-h2p-box]{background-color:transparent!important;border-color:transparent!important}
html.h2p-nopic [data-h2p-pic]{visibility:hidden!important}
"""

GENERIC = {"helvetica": "Arial", "helvetica neue": "Arial", "sans-serif": "Arial", "serif": "Georgia", "monospace": "Consolas", "system-ui": "Segoe UI",
           "ui-sans-serif": "Arial", "ui-serif": "Georgia", "ui-monospace": "Consolas", "cursive": "Comic Sans MS",
           "-apple-system": "Segoe UI", "blinkmacsystemfont": "Segoe UI", "fantasy": "Impact"}
if sys.platform == "darwin":
    GENERIC.update({"helvetica": "Helvetica", "helvetica neue": "Helvetica Neue", "sans-serif": "Helvetica Neue", "system-ui": "Helvetica Neue", "-apple-system": "Helvetica Neue",
                    "blinkmacsystemfont": "Helvetica Neue", "monospace": "Menlo", "ui-monospace": "Menlo"})

_installed = None


def installed_fonts():
    """Lower-case names of fonts installed on this computer (best effort, may be empty)."""
    global _installed
    if _installed is not None:
        return _installed
    names = set()
    try:
        if sys.platform == "win32":
            import winreg
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    k = winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
                except OSError:
                    continue
                for i in range(winreg.QueryInfoKey(k)[1]):
                    n = winreg.EnumValue(k, i)[0]
                    names.add(re.sub(r"\s*\(.*\)$", "", n).lower())
        else:
            for d in ("/System/Library/Fonts", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
                      "/usr/share/fonts", os.path.expanduser("~/.fonts")):
                for root, _, files in os.walk(d):
                    for f in files:
                        names.add(os.path.splitext(f)[0].replace("-", " ").lower())
    except Exception:
        pass
    _installed = names
    return names


def pick_font(css_family, missing):
    """First family in the CSS list that this computer has, else a sensible stand-in."""
    fams = [f.strip().strip("'\"") for f in css_family.split(",") if f.strip()]
    have = installed_fonts()
    for f in fams:
        g = GENERIC.get(f.lower())
        if g:
            return g
        if not have or any(n == f.lower() or n.startswith(f.lower() + " ") for n in have):
            return f
        missing.add(f)
    return GENERIC["sans-serif"]


def _alpha(color_el, a):
    if a < 0.999:
        el = color_el.makeelement(qn("a:alpha"), {"val": str(int(max(0, a) * 100000))})
        color_el.append(el)


def _solid(fill, rgba, opacity=1.0):
    fill.solid()
    fill.fore_color.rgb = RGBColor(*[int(round(v)) for v in rgba[:3]])
    clr = fill._xPr.find(qn("a:solidFill"))[0]
    _alpha(clr, rgba[3] * opacity)


class Mapper:
    """CSS px in the slide's box -> EMU on the PowerPoint slide."""

    def __init__(self, prs, W, H, top_align):
        SW, SH = prs.slide_width, prs.slide_height
        self.k = min(SW / W, SH / H)
        self.ox = (SW - W * self.k) / 2
        self.oy = 0 if top_align else (SH - H * self.k) / 2

    def box(self, x, y, w, h):
        return (Emu(int(self.ox + x * self.k)), Emu(int(self.oy + y * self.k)),
                Emu(max(1, int(w * self.k))), Emu(max(1, int(h * self.k))))

    def pt(self, px):
        return Pt(px * self.k / 12700)


def _add_box(slide, m, it):
    x, y, w, h = it["x"], it["y"], it["w"], it["h"]
    r = it["radius"]
    short = max(1.0, min(w, h))
    if it["fill"] or it["border"]:
        if all(v > 0.5 for v in r) and max(r) - min(r) < 1:
            kind, adj = MSO_SHAPE.ROUNDED_RECTANGLE, min(0.5, r[0] / short)
        elif r[0] > 0.5 and abs(r[0] - r[1]) < 1 and r[2] < 0.5 and r[3] < 0.5:
            kind, adj = MSO_SHAPE.ROUND_2_SAME_RECTANGLE, min(0.5, r[0] / short)
        else:
            kind, adj = MSO_SHAPE.RECTANGLE, None
        shp = slide.shapes.add_shape(kind, *m.box(x, y, w, h))
        shp.name = it["name"][:40]
        shp.shadow.inherit = False
        if adj is not None:
            shp.adjustments[0] = adj
        if it["fill"]:
            _solid(shp.fill, it["fill"], it["opacity"])
        else:
            shp.fill.background()
        b = it["border"]
        if b:
            shp.line.width = Emu(max(1, int(b["w"] * m.k)))
            _solid(shp.line.fill, b["c"], it["opacity"])
            if b["dash"] in ("dashed", "dotted"):
                from pptx.enum.dml import MSO_LINE
                shp.line.dash_style = MSO_LINE.DASH if b["dash"] == "dashed" else MSO_LINE.ROUND_DOT
        else:
            shp.line.fill.background()
    for e in it["edges"]:  # borders that differ per side: one thin bar per side
        bw = e["w"]
        side = [(x, y, w, bw), (x + w - bw, y, bw, h), (x, y + h - bw, w, bw), (x, y, bw, h)][e["side"]]
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *m.box(*side))
        bar.name = it["name"][:30] + " border"
        bar.shadow.inherit = False
        _solid(bar.fill, e["c"], it["opacity"])
        bar.line.fill.background()


def _add_text(slide, m, t, missing, slide_w):
    x, w = t["x"], t["w"]
    if t["oneLine"]:
        # One line: size to the ink and never wrap, so a wider font can't push it onto two lines.
        x, w = t["inkL"], t["inkR"] - t["inkL"]
    pad = max(2.0, w * 0.02)  # a little room for font differences, away from the alignment edge
    if t["align"] == "center":
        x, w = x - pad, w + 2 * pad
    elif t["align"] == "right":
        x, w = x - pad, w + pad
    else:
        w = w + pad
    x = max(0.0, x)
    w = min(w, max(4.0, slide_w - x))
    tb = slide.shapes.add_textbox(*m.box(x, t["y"], w, t["h"]))
    tb.name = t["name"][:40]
    tf = tb.text_frame
    tf.word_wrap = not t["oneLine"]
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    p.alignment = {"center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT, "justify": PP_ALIGN.JUSTIFY}.get(t["align"], PP_ALIGN.LEFT)
    p.line_spacing = m.pt(t["lineHeight"])
    p.space_before = p.space_after = Pt(0)
    for r in t["runs"]:
        if r.get("br"):
            p.add_line_break()
            continue
        run = p.add_run()
        run.text = r["t"]
        f = run.font
        f.name = pick_font(r["font"], missing)
        f.size = m.pt(r["size"])
        f.bold = r["weight"] >= 600
        f.italic = r["italic"]
        f.underline = r["underline"]
        rgb = RGBColor(*[int(round(v)) for v in r["color"][:3]])
        f.color.rgb = rgb
        rPr = run._r.get_or_add_rPr()
        _alpha(rPr.find(qn("a:solidFill"))[0], r["color"][3])
        if r["spacing"]:
            rPr.set("spc", str(int(round(r["spacing"] * m.k / 12700 * 100))))
        if r["strike"]:
            rPr.set("strike", "sngStrike")
        if r["vsup"]:
            rPr.set("baseline", "30000" if r["vsup"] > 0 else "-25000")
        if r["href"]:
            run.hyperlink.address = r["href"]
            # Keep the run's own colour (PowerPoint 2019+) instead of the theme's link blue.
            h = rPr.find(qn("a:hlinkClick"))
            ext = etree.SubElement(etree.SubElement(h, qn("a:extLst")), qn("a:ext"),
                                   uri="{A12FA001-AC4F-418D-AE19-62706E023703}")
            etree.SubElement(ext, "{http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor}hlinkClr",
                             nsmap={"ahyp": "http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor"}, val="tx")


def _uniform(png):
    img = Image.open(io.BytesIO(png)).convert("RGB")
    return all(lo == hi for lo, hi in img.getextrema())


def capture(page, root_sel, scale):
    """Extract the slide at root_sel (None = whole page) and take its pictures.

    Returns (data, background_png_or_None, {pic_id: png}).
    """
    data = page.evaluate(EXTRACT_JS, root_sel)
    if data["rules"]:
        page.add_style_tag(content="\n".join(data["rules"]))
    for it in data["items"]:
        if it["kind"] == "pic":
            page.evaluate("(i) => document.querySelector(`[data-h2p-id=\"${i}\"]`).setAttribute('data-h2p-pic','')", it["id"])
    page.evaluate("document.documentElement.classList.add('h2p-notext')")
    pics = {}
    for it in data["items"]:
        if it["kind"] == "pic":
            try:
                pics[it["id"]] = page.locator(f'[data-h2p-id="{it["id"]}"]').screenshot(animations="disabled")
            except Exception:
                pass
    page.evaluate("document.documentElement.classList.add('h2p-nobox','h2p-nopic')")
    if root_sel:
        bgpng = page.locator(root_sel).screenshot(animations="disabled")
    else:
        bgpng = page.screenshot(full_page=True, animations="disabled")
    page.evaluate("document.documentElement.classList.remove('h2p-notext','h2p-nobox','h2p-nopic')")
    return data, bgpng, pics


def build_slide(prs, data, bgpng, pics, bg_rgb, notes, top_align, missing, region=None, scale=2):
    """Add one editable slide. region = (top, bottom, slide_height) in px, for
    pages cut into pieces: things whose top part is in [top, bottom) go on it."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = bg_rgb
    W, H = data["W"], data["H"]
    y0, y1 = 0, H
    if region:
        y0, y1, H = region
    m = Mapper(prs, W, H, top_align)

    def inside(o):
        cy = o["y"] + min(o["h"], 40) / 2
        return y0 <= cy < y1 and o["x"] + o["w"] > 0 and o["x"] < W

    if bgpng is not None:
        img = Image.open(io.BytesIO(bgpng))
        if region:
            piece = img.crop((0, int(y0 * scale), img.width, int(min(img.height, y1 * scale))))
            img = Image.new("RGB", (img.width, int(H * scale)), tuple(bg_rgb))
            img.paste(piece, (0, 0))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        if not _uniform(buf.getvalue()):
            pic = slide.shapes.add_picture(io.BytesIO(buf.getvalue()), *m.box(0, 0, W, H))
            pic.name = "Background (gradients, shadows)"
    for it in data["items"]:
        if not inside(it):
            continue
        it = dict(it, y=it["y"] - y0)
        if it["kind"] == "pic":
            png = pics.get(it["id"])
            if png:
                pic = slide.shapes.add_picture(io.BytesIO(png), *m.box(it["x"], it["y"], it["w"], it["h"]))
                pic.name = "Picture"
        else:
            _add_box(slide, m, it)
    for t in data["texts"]:
        if inside(t):
            _add_text(slide, m, dict(t, y=t["y"] - y0), missing, W)
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    return slide

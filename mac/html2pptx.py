#!/usr/bin/env python3
"""html2pptx — turn an HTML file into a .pptx whose slides look exactly like
the HTML does in a browser.

How it works:
  The HTML is opened in Chromium (your installed Chrome if it has one,
  otherwise Playwright's bundled Chromium) and each slide is captured as a
  high-resolution picture of what the browser renders: fonts, CSS, colours,
  layout, SVG and images all come through as-is.

Slides:
  * Each outermost <section> (or element with class="slide") becomes one slide.
    Decks that show one slide at a time (hidden sections) are handled too.
  * With no sections, the whole page is cut into slide-sized pieces, cutting
    between elements rather than through them where possible.
  * <aside class="notes"> is hidden from the picture and kept as speaker notes.
  * The slide size matches your sections' shape by default.

Usage:
  python html2pptx.py deck.html [-o deck.pptx] [--size auto|16:9|4:3] [--scale 2] [--editable]

Setup:
  pip install python-pptx playwright pillow
  playwright install chromium   # not needed if Google Chrome is installed
"""
import argparse
import io
import os
import pathlib
import tempfile

from PIL import Image
from playwright.sync_api import sync_playwright
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches

import editable as E

MAX_SLIDES = 300
SLIDE_W_IN = 13.333

# Finds the slides, tags them, and reports size, background and notes for each,
# plus the deck's slide transition and its position indicators (dots, counter, bar).
SCAN_JS = r"""
(keepInd) => {
  // Slides: reveal.js decks are read through their own API (vertical stacks
  // included); anything else uses each outermost <section> or .slide.
  const RV = window.Reveal && typeof window.Reveal.getSlides === 'function' && window.Reveal.isReady && window.Reveal.isReady() ? window.Reveal : null;
  let outer;
  if (RV) outer = RV.getSlides().filter(s => !s.querySelector('section'));
  else {
    const all = [...document.querySelectorAll('section, .slide')];
    outer = all.filter(el => !all.some(o => o !== el && o.contains(el)));
  }
  const bgOf = el => {
    for (let e = el; e; e = e.parentElement) {
      const c = getComputedStyle(e).backgroundColor;
      if (c && c !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(c)) return c;
    }
    return 'rgb(255, 255, 255)';
  };
  // For decks that show one slide at a time: the class that marks the visible
  // slide (e.g. "active"), and how a visible slide is displayed. A slide hidden
  // with opacity:0 or visibility:hidden still has a size, so check those too.
  const isShown = el => {
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) return false;
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (parseFloat(cs.opacity) < 0.01) return false;
    }
    return getComputedStyle(el).visibility !== 'hidden';
  };
  // Slides stacked on top of each other (same spot on the page) can't be
  // captured in place: each one has to be shown on its own.
  const overlap = (a, b) => {
    const r = a.getBoundingClientRect(), s = b.getBoundingClientRect();
    const w = Math.min(r.right, s.right) - Math.max(r.left, s.left);
    const h = Math.min(r.bottom, s.bottom) - Math.max(r.top, s.top);
    return w > 0 && h > 0 && w * h > 0.5 * Math.min(r.width * r.height, s.width * s.height);
  };
  let stacked = !!RV;
  for (let i = 1; i < outer.length && !stacked; i++) stacked = overlap(outer[i - 1], outer[i]);
  const shown = outer.filter(isShown), hidden = outer.filter(el => !isShown(el));
  if (hidden.length) stacked = true;
  let activeClass = null, shownDisplay = 'block';
  if (shown.length) shownDisplay = getComputedStyle(shown[0]).display;
  if (!RV && shown.length && hidden.length) {
    activeClass = [...shown[0].classList].find(c => !hidden.some(h => h.classList.contains(c))) || null;
  }

  // ---- Transitions: what the deck does when it changes slide ----
  const KW = { fade: 'fade', dissolve: 'fade', crossfade: 'fade', slide: 'push', push: 'push', convex: 'push',
               concave: 'push', cube: 'push', page: 'push', zoom: 'zoom', scale: 'zoom', none: 'none' };
  const kw = v => { if (!v) return null; const k = String(v).toLowerCase().split(/[-\s]/)[0]; return KW[k] || null; };
  const ms = list => Math.max(0, ...String(list).split(',').map(s => parseFloat(s) * (/ms/.test(s) ? 1 : 1000)).filter(isFinite));
  const fromTransform = (t, scaleOk) => {
    if (!t || t === 'none') return null;
    const m = new DOMMatrix(t);
    if (Math.abs(m.e) > 1 || Math.abs(m.f) > 1)
      return { kind: 'push', dir: Math.abs(m.e) >= Math.abs(m.f) ? (m.e > 0 ? 'l' : 'r') : (m.f > 0 ? 'u' : 'd') };
    if (scaleOk && Math.abs(m.a - 1) > 0.01) return { kind: 'zoom' };
    return null;
  };
  const keyframes = name => {
    for (const sh of document.styleSheets) {
      let rules; try { rules = sh.cssRules; } catch (e) { continue; }
      for (const r of rules || []) if (r.type === CSSRule.KEYFRAMES_RULE && r.name === name) return r;
    }
    return null;
  };
  const fromCss = (a, b) => {
    const s = getComputedStyle(a);
    // CSS animation on the shown slide (e.g. @keyframes slideIn).
    if (s.animationName && s.animationName !== 'none') {
      const kf = keyframes(s.animationName.split(',')[0].trim());
      const first = kf && [...kf.cssRules].find(r => /^(from|0%)$/.test(r.keyText.trim()));
      if (first) {
        const t = fromTransform(first.style.transform, true);
        return Object.assign({ kind: 'fade', dur: ms(s.animationDuration) || 400, source: 'CSS animation @' + kf.name }, t || {});
      }
    }
    // CSS transition between the hidden and shown states.
    const props = s.transitionProperty.split(',').map(x => x.trim());
    const has = p => props.includes('all') || props.includes(p);
    const dur = ms(s.transitionDuration);
    if (dur > 0 && (has('opacity') || has('transform') || has('visibility') || has('left') || has('top'))) {
      const t = b && has('transform') ? fromTransform(getComputedStyle(b).transform, true) : null;
      return Object.assign({ kind: 'fade', dur, source: 'CSS transition' }, t || {});
    }
    return null;
  };
  let base = null;
  if (RV) {
    const cfg = RV.getConfig();
    const sp = { default: 800, fast: 400, slow: 1200 };
    base = { kind: kw(cfg.transition) || 'push', dir: 'l', dur: sp[cfg.transitionSpeed] || 800, source: 'reveal.js config (' + cfg.transition + ')' };
  } else if (stacked && shown.length && hidden.length) {
    base = fromCss(shown[0], hidden[0]);
  }
  if (!base && stacked) {
    const k = kw(document.documentElement.dataset.transition || document.body.dataset.transition);
    base = k ? { kind: k, dur: 500, source: 'data-transition' } : null;
  }
  if (!base && stacked) base = { kind: 'fade', dur: 400, source: 'none found, fade used' };
  const trans = outer.map(el => {
    if (!base) return null;
    const own = kw(el.dataset.transition);
    if (!own) return base;
    const spd = { fast: 400, slow: 1200, default: 800 }[el.dataset.transitionSpeed] || base.dur;
    return { kind: own, dir: own === 'push' ? 'l' : null, dur: spd, source: 'data-transition on the slide' };
  });

  // ---- Overlays outside the slides: keep position indicators, hide controls ----
  const inSlide = e => outer.some(o => o.contains(e) || e.contains(o));
  const posOk = p => p === 'fixed' || p === 'sticky' || (stacked && p === 'absolute');
  const cands = [...document.body.querySelectorAll('*')].filter(e => !inSlide(e) && posOk(getComputedStyle(e).position));
  const tops = cands.filter(e => !cands.some(o => o !== e && o.contains(e)));
  const inds = [];
  let dots = null, dotClass = null;
  const VA = window.innerWidth * window.innerHeight;
  for (const e of tops) {
    let kind = 'hide';
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (r.width * r.height > 0.4 * VA) continue;          // a backdrop, not a control: leave it as it is
    const vis = r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
    if (keepInd && stacked && vis) {
      const txt = (e.innerText || '').trim();
      const kidsOf = el => [...el.children];
      // a dots row may sit one level down (e.g. <nav><div class="dots">...)
      // ...in one straight row or column (arrow buttons for left/right/up/down are not).
      const inLine = k => { const c = k.map(x => x.getBoundingClientRect()).map(q => [q.left + q.width / 2, q.top + q.height / 2]);
        return c.every(p => Math.abs(p[1] - c[0][1]) < 3) || c.every(p => Math.abs(p[0] - c[0][0]) < 3); };
      const row = [e, ...e.querySelectorAll('*')].find(x => { const k = kidsOf(x); return k.length === outer.length && k.length >= 2
        && k.every(c => c.tagName === k[0].tagName) && inLine(k) && !(x.innerText || '').replace(/\d|\s/g, '').length; });
      if (row) { kind = 'dots'; dots = row; }
      else if (/^\d+(\s*(\/|of|·|\||-)\s*\d+)?$/i.test(txt)) kind = 'counter';
      else if (!txt && r.height <= 12 && !e.querySelector('button, a, input')) kind = 'progress';
    }
    if (kind === 'hide') e.setAttribute('data-h2p-hide', '');
    else { e.setAttribute('data-h2p-ind', kind); inds.push(kind); }
  }
  if (dots) {
    dots.setAttribute('data-h2p-dots', '');
    const counts = {}; [...dots.children].forEach(c => c.classList.forEach(n => counts[n] = (counts[n] || 0) + 1));
    dotClass = Object.keys(counts).find(n => counts[n] === 1) || null;
  }
  const nav = RV ? 'reveal' : dots && [...dots.children].every(c => c.tagName === 'BUTTON') ? 'dots' : inds.length ? 'keys' : null;

  // reveal.js: a slide is only as tall as its content, and its background lives
  // elsewhere, so each slide is captured as the whole .reveal viewport.
  const rootEl = RV ? document.querySelector('.reveal') : null;
  if (rootEl) rootEl.setAttribute('data-h2p-root', '');
  const rvBg = el => { try { const b = RV.getSlideBackground(el); const c = b && getComputedStyle(b).backgroundColor;
    if (c && c !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(c)) return c; } catch (e) {} return bgOf(rootEl); };
  return {
    pageBg: bgOf(document.body), activeClass, shownDisplay, stacked, trans, inds, dotClass, nav,
    root: rootEl ? '[data-h2p-root]' : null,
    slides: outer.map((el, i) => {
      el.setAttribute('data-h2p', i);
      const r = (rootEl || el).getBoundingClientRect();
      return {
        w: r.width, h: r.height, bg: rootEl ? rvBg(el) : bgOf(el),
        notes: [...el.querySelectorAll('aside.notes')].map(a => a.innerText.trim()).filter(Boolean).join('\n\n'),
        text: el.innerText.replace(/\s+/g, ' ').trim().slice(0, 1000),
      };
    }),
  };
}
"""

# For pages with no sections: y-positions (CSS px) where it's safe to cut.
CUTS_JS = r"""
() => {
  const ys = new Set([0]);
  const walk = (el, depth) => {
    for (const c of el.children) {
      const cs = getComputedStyle(c);
      if (cs.display === 'none' || cs.position === 'fixed') continue;
      const r = c.getBoundingClientRect();
      ys.add(Math.round(r.bottom + window.scrollY));
      ys.add(Math.round(r.top + window.scrollY));
      if (depth < 3 && r.height > window.innerHeight * 0.5) walk(c, depth + 1);
    }
  };
  walk(document.body, 0);
  return [...ys].sort((a, b) => a - b);
}
"""

SOLO_CSS = """
[data-h2p]{display:none !important}
[data-h2p].h2p-on{display:%s !important; visibility:visible !important;
  opacity:1 !important; transform:none !important;}
"""


def _rgb(css):
    nums = [int(float(x)) for x in css[css.find("(") + 1:css.find(")")].split(",")[:3]]
    return RGBColor(*nums)


def _set_transition(slide, kind, dir_, dur_ms):
    """Give a slide a PowerPoint transition (fade, push or zoom) of about dur_ms."""
    spd = "fast" if dur_ms < 500 else "med" if dur_ms < 1000 else "slow"
    effect = {"fade": "<p:fade/>", "push": f'<p:push dir="{dir_ or "l"}"/>', "zoom": "<p:zoom/>"}.get(kind, "<p:fade/>")
    ns = ('xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
          'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
          'xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"')
    xml = (f'<mc:AlternateContent {ns}><mc:Choice Requires="p14">'
           f'<p:transition spd="{spd}" p14:dur="{int(dur_ms)}">{effect}</p:transition></mc:Choice>'
           f'<mc:Fallback><p:transition spd="{spd}">{effect}</p:transition></mc:Fallback></mc:AlternateContent>')
    el = parse_xml(xml)
    sld = slide._element
    anchor = sld.find(qn("p:clrMapOvr"))
    if anchor is None:
        anchor = sld.find(qn("p:cSld"))
    anchor.addnext(el)


def _goto(page, info, i):
    """Move the deck to slide i its own way, so its dots, counter and progress
    bar show the right state (reveal.js API, a click on dot i, or arrow keys)."""
    nav = info.get("nav")
    try:
        if nav == "reveal":
            page.evaluate("""(i) => { const s = Reveal.getSlides().filter(s => !s.querySelector('section'))[i];
                const x = Reveal.getIndices(s); Reveal.slide(x.h, x.v || 0, 0); }""", i)
        elif nav == "dots":
            page.evaluate("(i) => { const d = document.querySelector('[data-h2p-dots]'); d && d.children[i] && d.children[i].click(); }", i)
        elif nav == "keys":
            page.keyboard.press("Home" if i == 0 else "ArrowRight")
        if info.get("dotClass"):
            page.evaluate("""([i, c]) => { const d = document.querySelector('[data-h2p-dots]');
                d && [...d.children].forEach((k, j) => k.classList.toggle(c, j === i)); }""", [i, info["dotClass"]])
    except Exception:
        pass


def _launch(p):
    try:
        return p.chromium.launch(channel="chrome")  # the user's own Chrome
    except Exception:
        return p.chromium.launch()  # Playwright's Chromium


def _pick_cuts(cuts, total_h, page_h):
    """Choose slide boundaries no more than page_h apart, preferring element edges."""
    out, y = [0], 0
    while total_h - y > page_h:
        limit = y + page_h
        good = [c for c in cuts if y + page_h * 0.5 < c <= limit]
        y = max(good) if good else limit
        out.append(y)
    out.append(total_h)
    return list(zip(out, out[1:]))


def _add_picture_slide(prs, png, bg, notes="", alt="", top_align=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = bg
    img = Image.open(io.BytesIO(png))
    W, H = prs.slide_width, prs.slide_height
    scale = min(W / img.width, H / img.height)
    w, h = int(img.width * scale), int(img.height * scale)
    top = 0 if top_align else (H - h) // 2
    pic = slide.shapes.add_picture(io.BytesIO(png), (W - w) // 2, top, w, h)
    if alt:
        pic._element.nvPicPr.cNvPr.set("descr", alt)
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    return slide


def convert(html=None, path=None, out="slides.pptx", size="auto", scale=2, editable=False, report=None,
            progress=None, transitions=True, indicators=True):
    """Render HTML (a string, or a file at `path`) to a .pptx.

    `out` is a file path or a writable binary file object.
    editable=False: each slide is one picture of the page (exact).
    editable=True: slides are rebuilt from text boxes, shapes and pictures
    (see editable.py). `report`, a dict, gets "missing_fonts" filled in.
    `progress(done, total)` is called as slides are made (total 0 = still loading).
    transitions: copy the deck's slide transition (CSS, reveal.js...) to PowerPoint.
    indicators: keep the deck's position dots / slide counter / progress bar,
    set to each slide's state. `report` also gets "transition" and "indicators".
    Returns the number of slides.
    """
    missing = set()
    tick = progress or (lambda done, total: None)
    tick(0, 0)
    if not html and not path:
        raise ValueError("No HTML provided")
    vw, vh = (960, 720) if size == "4:3" else (1280, 720)

    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        if path:
            url = pathlib.Path(path).resolve().as_uri()
        else:
            f = pathlib.Path(tmp, "index.html")
            f.write_text(html, encoding="utf-8")
            url = f.as_uri()

        browser = _launch(p)
        page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=scale)
        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception:
            page.goto(url, wait_until="load", timeout=30000)
        page.evaluate("document.fonts.ready")
        page.add_style_tag(content="aside.notes{display:none !important}")
        page.wait_for_timeout(300)
        info = page.evaluate(SCAN_JS, bool(indicators))
        if info["nav"] == "reveal":
            page.evaluate("Reveal.configure({transition: 'none', backgroundTransition: 'none'})")
            page.add_style_tag(content=".reveal .slides section,.reveal .backgrounds *{transition-duration:0s!important}")
        if info["stacked"]:
            page.add_style_tag(content="[data-h2p]{transition-duration:0s!important}")
        settle = int(min(1500, max([x["dur"] for x in info["trans"] if x] or [0]))) + 120
        if info["inds"]:
            page.add_style_tag(content="[data-h2p-ind],[data-h2p-ind] *{transition:none!important;animation:none!important}")
        slides = info["slides"][:MAX_SLIDES]

        # Slide shape: if the sections have a fixed, shared size (a real deck),
        # match it exactly. Otherwise use the chosen size and pin content to the top.
        aspect, top_align = vw / vh, False
        sized = [s for s in slides if s["w"] > 1 and s["h"] > 1]
        if sized:
            ratios = [s["w"] / s["h"] for s in sized]
            uniform = max(ratios) / min(ratios) < 1.02 and 0.5 <= ratios[0] <= 3.0
            if uniform and size == "auto":
                aspect = ratios[0]
            elif not uniform:
                top_align = True
        prs = Presentation()
        prs.slide_width = Inches(SLIDE_W_IN)
        prs.slide_height = Emu(int(prs.slide_width / aspect))

        if editable:
            page.add_style_tag(content=E.PASS_CSS)
        if slides:
            page.add_style_tag(content="[data-h2p-hide],[data-h2p-hide] *{visibility:hidden !important;opacity:0 !important}")
            solo = False
            for i, s in enumerate(slides):
                tick(i, len(slides))
                _goto(page, info, i)
                sel = info["root"] or f'[data-h2p="{i}"]'
                loc = page.locator(sel)
                box = loc.bounding_box()
                if info["nav"] == "reveal":
                    page.wait_for_timeout(settle)
                elif info["stacked"] or not box or box["width"] < 2 or box["height"] < 2:
                    # Deck shows one slide at a time (hidden, or stacked in one
                    # spot). Switch slides the way the deck does (its "active"
                    # class) and force that one slide visible.
                    # Also show only this slide, so stacked slides can't cover it.
                    active = info["activeClass"]
                    if active:
                        page.evaluate("""([i, c]) => document.querySelectorAll('[data-h2p]').forEach(
                            e => e.classList.toggle(c, e.getAttribute('data-h2p') == i))""", [str(i), active])
                    if not solo:
                        page.add_style_tag(content=SOLO_CSS % info["shownDisplay"])
                        solo = True
                    page.evaluate("""(i) => document.querySelectorAll('[data-h2p]').forEach(
                        e => e.classList.toggle('h2p-on', e.getAttribute('data-h2p') == i))""", str(i))
                    page.wait_for_timeout(settle)
                    s["bg"] = page.evaluate(
                        """(i) => { for (let e = document.querySelector(`[data-h2p="${i}"]`); e; e = e.parentElement) {
                            const c = getComputedStyle(e).backgroundColor;
                            if (c && c !== 'transparent' && !/rgba\\(.*,\\s*0\\)$/.test(c)) return c; }
                          return 'rgb(255, 255, 255)'; }""", str(i))
                if editable:
                    data, bgpng, pics = E.capture(page, sel, scale)
                    sl = E.build_slide(prs, data, bgpng, pics, _rgb(s["bg"]), s["notes"], top_align, missing, scale=scale)
                else:
                    png = loc.screenshot(animations="disabled")
                    sl = _add_picture_slide(prs, png, _rgb(s["bg"]), s["notes"], s["text"], top_align)
                tr = info["trans"][i] if transitions and i < len(info["trans"]) else None
                if tr and tr["kind"] != "none":
                    _set_transition(sl, tr["kind"], tr.get("dir"), tr["dur"])
        elif editable:
            # No sections, editable: read the whole page once, then split it.
            page.add_style_tag(content="[data-h2p-hide],[data-h2p-hide] *{visibility:hidden !important;opacity:0 !important}")
            data, bgpng, pics = E.capture(page, None, scale)
            page_h = round(vw / aspect)
            cuts = _pick_cuts(page.evaluate(CUTS_JS), round(data["H"]), page_h)[:MAX_SLIDES]
            for k, (top, bottom) in enumerate(cuts):
                tick(k, len(cuts))
                if bottom - top < 4:
                    continue
                E.build_slide(prs, data, bgpng, pics, _rgb(info["pageBg"]), "", True, missing,
                              region=(top, bottom, page_h), scale=scale)
        else:
            # No sections: cut the full page into slide-sized pieces.
            png = page.screenshot(full_page=True, animations="disabled")
            img = Image.open(io.BytesIO(png))
            total_h = round(img.height / scale)
            page_h = round(vw / aspect)
            bg = _rgb(info["pageBg"])
            cuts = _pick_cuts(page.evaluate(CUTS_JS), total_h, page_h)[:MAX_SLIDES]
            for k, (top, bottom) in enumerate(cuts):
                tick(k, len(cuts))
                if bottom - top < 4:
                    continue
                piece = img.crop((0, top * scale, img.width, bottom * scale))
                canvas = Image.new("RGB", (img.width, page_h * scale), tuple(bg))
                canvas.paste(piece, (0, 0))
                buf = io.BytesIO()
                canvas.save(buf, "PNG")
                _add_picture_slide(prs, buf.getvalue(), bg)
        tick(len(prs.slides), len(prs.slides))
        browser.close()

    if not len(prs.slides):
        raise ValueError("Nothing to render in this HTML")
    if report is not None:
        report["missing_fonts"] = sorted(missing)
        first = next((x for x in info["trans"] if x), None) if transitions else None
        report["transition"] = (f'{first["kind"]}{" " + first["dir"] if first.get("dir") and first["kind"] == "push" else ""} '
                                f'{first["dur"] / 1000:.2f}s ({first["source"]})') if first else "none"
        report["indicators"] = info["inds"]
    prs.save(out)
    return len(prs.slides)


def main():
    ap = argparse.ArgumentParser(description="Convert HTML to a .pptx that looks exactly like the HTML.")
    ap.add_argument("input", help="HTML file")
    ap.add_argument("-o", "--output", help="output .pptx (default: input name + .pptx)")
    ap.add_argument("--size", choices=["auto", "16:9", "4:3"], default="auto",
                    help="slide shape; auto matches your sections")
    ap.add_argument("--scale", type=int, default=2, choices=[1, 2, 3], help="image sharpness (default 2)")
    ap.add_argument("--no-transitions", action="store_true", help="don't copy the deck's slide transition")
    ap.add_argument("--no-indicators", action="store_true", help="drop the deck's position dots / counter / progress bar")
    ap.add_argument("--editable", action="store_true",
                    help="rebuild slides from editable text boxes and shapes instead of pictures")
    a = ap.parse_args()
    out = a.output or os.path.splitext(a.input)[0] + ".pptx"
    rep = {}
    n = convert(path=a.input, out=out, size=a.size, scale=a.scale, editable=a.editable, report=rep,
                transitions=not a.no_transitions, indicators=not a.no_indicators)
    print(f"Wrote {out} ({n} slides)")
    print(f"Transition: {rep.get('transition')}; indicators kept: {', '.join(rep.get('indicators') or []) or 'none'}")
    if rep.get("missing_fonts"):
        print("Fonts not on this computer, replaced: " + ", ".join(rep["missing_fonts"]))


if __name__ == "__main__":
    main()

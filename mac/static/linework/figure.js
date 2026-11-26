/* Linework Figure without React: the same isometric line drawings, shapes and
   spring as Linework.Figure in components/bundle.js, for pages with no React.

   var fig = LineworkFigure.mount(el, { name: 'stack', intensity: 0.7, label: '' });
   fig.hold(pose)   springs to a pose and keeps it (pointer is ignored meanwhile)
   fig.release()    hands control back to the pointer, springing to rest
   fig.set(pose)    jumps to a pose with no spring (for frame-by-frame animation)
   fig.react(p, v)  aim at a floor point p = {x, y} (or null), v = height fraction

   The figure listens on its nearest [data-lw-track], .lw-card or .lw-empty. */
(function () {
  var SVGNS = 'http://www.w3.org/2000/svg';
  var C30 = Math.cos(Math.PI / 6);
  function P(x, y, z) { return [(x - y) * C30, (x + y) * 0.5 - z]; }
  function pts(list) { return list.map(function (p) { var q = P(p[0], p[1], p[2]); return q[0].toFixed(2) + ',' + q[1].toFixed(2); }).join(' '); }
  function box(x, y, z, w, d, t, hot) {
    return { kind: 'box', hot: hot, faces: [
      ['left', [[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + t], [x, y + d, z + t]]],
      ['right', [[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + t], [x + w, y, z + t]]],
      ['top', [[x, y, z + t], [x + w, y, z + t], [x + w, y + d, z + t], [x, y + d, z + t]]]
    ] };
  }
  function line(a, b) { return { kind: 'line', a: a, b: b }; }
  function ghost(x, y, z, w, d, t) {
    var c = [[x, y, z], [x + w, y, z], [x + w, y + d, z], [x, y + d, z]];
    var u = c.map(function (p) { return [p[0], p[1], p[2] + t]; });
    var out = [];
    for (var i = 0; i < 4; i++) { out.push({ kind: 'ghost', a: c[i], b: c[(i + 1) % 4] }); out.push({ kind: 'ghost', a: u[i], b: u[(i + 1) % 4] }); out.push({ kind: 'ghost', a: c[i], b: u[i] }); }
    return out;
  }
  function rows(x, y, z, lens, gap) { return lens.map(function (l, i) { return line([x, y + i * gap, z], [x + l, y + i * gap, z]); }); }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function near(px, py, cx, cy, reach) { if (px == null) return 0; var d = Math.hypot(px - cx, py - cy); return clamp(1 - d / reach, 0, 1); }

  var SHAPES = {
    stack: {
      rest: { a: 0, b: 0, c: 0 },
      aim: function (p, k, v) { if (!p) return { a: 0, b: 0, c: 0 }; var i = v < 0.36 ? 2 : v < 0.62 ? 1 : 0;
        return { a: k * (i === 0 ? 1 : i === 1 ? 0.22 : 0), b: k * (i === 1 ? 1 : 0.22), c: k * (i === 2 ? 1 : i === 1 ? 0.22 : 0) }; },
      draw: function (s) {
        var o = [s.a, s.b, s.c], g = [];
        o.forEach(function (m, i) { var dx = 26 * m; g.push(box(dx, 0, i * 20 + 3 * m, 104, 72, 6, m > 0.6)); if (i === 2) g = g.concat(rows(14 + dx, 16, 46 + 3 * m, [60, 44, 72, 30], 13)); });
        return g;
      },
      reach: [{ a: 1, b: 1, c: 1 }]
    },
    panel: {
      blocks: [[10, 10, 42, 32, 5], [60, 10, 54, 14, 3], [60, 30, 54, 12, 3], [10, 52, 104, 26, 2]],
      rest: { b0: 0, b1: 0, b2: 0, b3: 0 },
      aim: function (p, k) { var r = {}; this.blocks.forEach(function (b, i) { r['b' + i] = k * near(p && p.x, p && p.y, b[0] + b[2] / 2, b[1] + b[3] / 2, 70); }); return r; },
      draw: function (s) {
        var g = [box(0, 0, 0, 124, 88, 5)];
        this.blocks.forEach(function (b, i) { var z = 5 + 14 * s['b' + i]; g.push(box(b[0], b[1], z, b[2], b[3], b[4], s['b' + i] > 0.6)); });
        return g.concat(rows(68, 16, 8 + 14 * s.b1, [30], 6)).concat(rows(18, 60, 7 + 14 * s.b3, [70, 48], 9));
      },
      reach: [{ b0: 1, b1: 1, b2: 1, b3: 1 }]
    },
    box: {
      rest: { lid: 0, hop: 0 }, lag: { hop: 0.45 },
      aim: function (p, k) { var n = p ? clamp(near(p.x, p.y, 40, 40, 150) * 1.4, 0, 1) : 0; return { lid: k * n, hop: k * n }; },
      draw: function (s) { return [box(0, 0, 0, 64, 64, 44), box(-3 - 4 * s.lid, -3, 60 + 22 * s.lid, 70, 70, 5, s.lid > 0.6), box(78, 22, 10 * s.hop, 26, 26, 26)]; },
      reach: [{ lid: 1, hop: 1 }]
    },
    tray: { /* DeckDrop addition: hold({ solid: 1, land: 1 }) drops a solid block onto the tray;
               the spring's overshoot reads as a small bounce. */
      rest: { drop: 0, land: 0, solid: 0 },
      aim: function (p, k) { return { drop: p ? k * clamp(near(p.x, p.y, 58, 42, 140) * 1.5, 0, 1) : 0 }; },
      draw: function (s) {
        var g = [box(0, 0, 0, 116, 84, 4, s.drop > 0.85 && s.solid < 0.5)];
        if (s.solid >= 0.5) return g.concat([box(34, 22, 4 + 70 * Math.abs(1 - s.land), 48, 40, 24, s.land > 0.9)]);
        return g.concat(ghost(34, 22, 26 - 22 * s.drop, 48, 40, 34 - 10 * s.drop));
      },
      reach: [{ drop: 0 }, { drop: 1 }, { solid: 1, land: 0 }]
    },
    line: { /* DeckDrop: an assembly line. p = where the piece is (0..1), phase = belt travel.
               A block rides in, the press comes down on it, and a deck rides out. */
      rest: { p: 0.12, phase: 0 },
      press: 150,
      draw: function (s) {
        var L = 300, D = 40, T = 8, g = [], P0 = this.press;
        var x = -6 + s.p * (L - 28), cx = x + 16;
        var press = clamp(1 - Math.abs(cx - P0) / 22, 0, 1);
        g.push(box(P0 - 14, -10, T, 6, 6, 62));                          // back post
        g.push(box(0, 0, 0, L, D, T));                                    // belt
        for (var k = 0; k < 11; k++) { var tx = ((k + s.phase) % 11) * (L / 11); g.push(line([tx, 3, T], [tx, D - 3, T])); }
        if (cx < P0) g.push(box(x, 6, T, 32, 28, 20, press > 0.5));       // the block
        else {                                                            // the deck
          for (var i = 0; i < 3; i++) g.push(box(x, 6, T + i * 6, 32, 28, 3, press > 0.5 && i === 2));
          g = g.concat(rows(x + 5, 12, T + 15, [18, 12, 22], 6));
        }
        g.push(box(P0 - 14, D + 4, T, 6, 6, 62));                         // front post
        g.push(box(P0 - 16, -10, T + 62, 10, D + 20, 6));                 // crossbar
        g.push(box(P0 - 15, 6, T + 52 - 22 * press, 8, 28, 6, press > 0.5)); // press head
        return g;
      },
      reach: [{ p: 0 }, { p: 1 }]
    },
    sieve: {
      rest: { x: 30, y: 30 },
      aim: function (p) { if (!p) return { x: 30, y: 30 }; return { x: Math.round(clamp(p.x - 20, 0, 60) / 20) * 20, y: Math.round(clamp(p.y - 20, 0, 60) / 20) * 20 }; },
      draw: function (s) {
        var g = [box(0, 0, 0, 100, 100, 6)];
        for (var i = 1; i < 5; i++) { g.push(line([i * 20, 0, 6], [i * 20, 100, 6])); g.push(line([0, i * 20, 6], [100, i * 20, 6])); }
        return g.concat([box(s.x, s.y, 24, 40, 40, 14, true)]);
      },
      reach: [{ x: 0, y: 0 }, { x: 60, y: 60 }]
    }
  };

  function assign(a, b, c) { var r = {}, k; for (k in a) r[k] = a[k]; for (k in b || {}) r[k] = b[k]; for (k in c || {}) r[k] = c[k]; return r; }

  function bounds(shape) {
    var all = [];
    [shape.rest].concat(shape.reach || []).forEach(function (pose) {
      shape.draw(assign(shape.rest, pose)).forEach(function (p) {
        if (p.kind === 'box') p.faces.forEach(function (f) { f[1].forEach(function (q) { all.push(P(q[0], q[1], q[2])); }); });
        else { all.push(P(p.a[0], p.a[1], p.a[2])); all.push(P(p.b[0], p.b[1], p.b[2])); }
      });
    });
    var xs = all.map(function (q) { return q[0]; }), ys = all.map(function (q) { return q[1]; }), pad = 4;
    var x0 = Math.min.apply(0, xs) - pad, y0 = Math.min.apply(0, ys) - pad;
    return [x0, y0, Math.max.apply(0, xs) - x0 + pad, Math.max.apply(0, ys) - y0 + pad];
  }
  function reduced() { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } }

  function mount(host, opts) {
    opts = opts || {};
    var name = SHAPES[opts.name] ? opts.name : 'stack', shape = SHAPES[name];
    var k = opts.intensity == null ? 0.7 : clamp(opts.intensity, 0, 1);
    var svg = document.createElementNS(SVGNS, 'svg');
    svg.setAttribute('class', 'lw-figure');
    svg.setAttribute('viewBox', bounds(shape).map(function (v) { return v.toFixed(1); }).join(' '));
    if (opts.label) { svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', opts.label); }
    else svg.setAttribute('aria-hidden', 'true');
    host.appendChild(svg);

    var S = { x: assign(shape.rest), v: {}, t: assign(shape.rest), raf: 0, last: 0, held: false };

    function render() {
      var parts = shape.draw(S.x), html = '';
      parts.forEach(function (p) {
        if (p.kind === 'box') p.faces.forEach(function (f) { html += '<polygon class="' + (p.hot ? 'e hot ' : 'e ') + f[0] + '" points="' + pts(f[1]) + '"/>'; });
        else { var a = P(p.a[0], p.a[1], p.a[2]), b = P(p.b[0], p.b[1], p.b[2]);
          html += '<line class="' + (p.kind === 'ghost' ? 'ghost' : 'd') + '" x1="' + a[0].toFixed(2) + '" y1="' + a[1].toFixed(2) + '" x2="' + b[0].toFixed(2) + '" y2="' + b[1].toFixed(2) + '"/>'; }
      });
      svg.innerHTML = html;
    }
    function step(now) {
      var dt = Math.min(0.032, (now - (S.last || now)) / 1000 || 0.016), moving = false; S.last = now;
      for (var key in S.t) {
        var lag = (shape.lag && shape.lag[key]) || 1, kk = 190 * lag, c = 2 * Math.sqrt(kk) * 0.72;
        var x = S.x[key], v = S.v[key] || 0, a = kk * (S.t[key] - x) - c * v;
        v += a * dt; x += v * dt; S.x[key] = x; S.v[key] = v;
        if (Math.abs(S.t[key] - x) > 0.002 || Math.abs(v) > 0.002) moving = true; else { S.x[key] = S.t[key]; S.v[key] = 0; }
      }
      render();
      S.raf = moving ? requestAnimationFrame(step) : 0; if (!moving) S.last = 0;
    }
    function go(target) {
      S.t = assign(shape.rest, target);
      if (reduced()) { S.x = assign(S.t); S.v = {}; render(); return; }
      if (!S.raf) S.raf = requestAnimationFrame(step);
    }
    function react(p, vfrac) { if (!S.held) go(shape.aim(p, k, vfrac || 0)); }

    if (!opts.still && shape.aim) {
      var zone = host.closest('[data-lw-track], .lw-card, .lw-empty') || host;
      zone.addEventListener('pointermove', function (e) {
        var m = svg.getScreenCTM(); if (!m) return;
        var pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY; var q = pt.matrixTransform(m.inverse());
        var a = q.x / C30, b = 2 * q.y, r = svg.getBoundingClientRect();
        react({ x: (a + b) / 2, y: (b - a) / 2 }, clamp((e.clientY - r.top) / (r.height || 1), 0, 1));
      });
      zone.addEventListener('pointerleave', function () { react(null, 0); });
    }
    render();
    return {
      svg: svg,
      react: react,
      hold: function (pose) { S.held = true; go(pose); },
      set: function (pose) { S.held = true; S.t = assign(shape.rest, pose); S.x = assign(S.t); S.v = {}; render(); },
      release: function () { S.held = false; go(shape.rest); }
    };
  }

  window.LineworkFigure = { mount: mount, shapes: Object.keys(SHAPES) };
})();

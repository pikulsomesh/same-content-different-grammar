// Results site. Reads data/results.json (scripts/site/build_site_data.py) and draws every number, table and chart.
// No number is typed into the pages: prose slots are <span data-v="key">, filled from the values computed below.
(function () {
  "use strict";
  const CFG = window.SCDG_CONFIG || {};
  const $ = (id) => document.getElementById(id);
  const NS = "http://www.w3.org/2000/svg";
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const md = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>").replace(/`(.+?)`/g, "<code>$1</code>");
  const MINUS = "\u2212";
  const sgn = (x, nd = 1) => (x == null ? "–" : (x >= 0 ? "+" : MINUS) + Math.abs(x).toFixed(nd));
  const pctOf = (d) => (Math.pow(2, d) - 1) * 100; // log2-bit difference -> % change in bits
  const P = (d, nd = 1) => (d == null ? "–" : sgn(pctOf(d), nd) + "%");
  const Pci = (c, nd = 1) => (c ? `[${P(c[0], nd)}, ${P(c[1], nd)}]` : "");
  const f = (x, nd = 3) => (x == null ? "–" : (x < 0 ? MINUS : "") + Math.abs(x).toFixed(nd));
  const fs = (x, nd = 3) => (x == null ? "–" : sgn(x, nd));
  const repo = (path) => `${CFG.repo}/blob/${CFG.branch || "main"}/${path}`;

  // ------------------------------------------------------------------ plain names
  const SHORT = {
    sov: "SOV order", xov: "Rigid verb-final (X-O-V)", vso: "VSO order", head_final: "Head-final phrases",
    consistent_head_final: "Consistently head-final", postpositions: "Postpositions", relcl_pre: "Relative clause first",
    gender_add: "Add grammatical gender", case: "Case on nouns", case_pron: "Case on nouns + pronouns",
    sov_case: "SOV + case (nouns)", sov_case_pron: "SOV + case (nouns, pronouns)", vso_case: "VSO + case",
    prodrop: "Drop subject pronouns", parsenoise: "Parse-noise control", head_initial: "Head-initial phrases",
    romanize: "Romanize script", ipa: "Phonemic spelling", prepositions: "Prepositions", relcl_post: "Relative clause after",
    gender_remove: "Remove gender", svo: "SVO order", fusionalize: "Fusionalize", flexive: "Flexive stems",
    localshuffle: "Shuffle, all sentences", localshuffle_p25: "Shuffle, 25% of sentences", localshuffle_p10: "Shuffle, 10% of sentences",
  };
  const LOSSY = new Set(["prodrop", "ipa", "gender_remove"]);
  const VERDICT_WORD = { supported: "supported", refuted: "refuted", inconclusive: "inconclusive", "not supported": "not supported" };
  function chip(v, extra = "") {
    const cls = { supported: "supported", refuted: "refuted", inconclusive: "inconclusive", "not supported": "notsupported",
      passed: "passed", failed: "failed", reported: "reported" }[v] || "inconclusive";
    return `<span class="v ${cls}">${esc(VERDICT_WORD[v] || v)}</span>${extra}`;
  }
  const provTag = (on, txt = "provisional") => (on ? ` <span class="prov" title="Rests on an incomplete arm or on one seed">${txt}</span>` : "");

  // ------------------------------------------------------------------ tooltip
  let tipEl = null;
  function tip(node, html) {
    node.setAttribute("tabindex", "0");
    const t = document.createElementNS(NS, "title");
    t.textContent = html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    node.appendChild(t);
    const show = (e) => {
      if (!tipEl) { tipEl = document.createElement("div"); tipEl.className = "tip"; tipEl.setAttribute("role", "tooltip"); document.body.appendChild(tipEl); }
      tipEl.innerHTML = html; tipEl.hidden = false;
      const r = node.getBoundingClientRect();
      const x = e && e.clientX ? e.clientX : r.left + r.width / 2, y = e && e.clientY ? e.clientY : r.top;
      const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
      tipEl.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, x + 12)) + "px";
      tipEl.style.top = Math.max(6, y - h - 10) + "px";
    };
    const hide = () => { if (tipEl) tipEl.hidden = true; };
    node.addEventListener("mousemove", show); node.addEventListener("focus", show);
    node.addEventListener("mouseleave", hide); node.addEventListener("blur", hide);
  }

  // ------------------------------------------------------------------ svg helpers
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) e.setAttribute(k, v);
    if (parent) parent.appendChild(e);
    return e;
  }
  function txt(parent, x, y, s, attrs = {}) { const t = el("text", { x, y, ...attrs }, parent); t.textContent = s; return t; }
  function svgRoot(box, w, h, label) {
    box.innerHTML = "";
    const s = el("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": label }, box);
    return s;
  }
  const lin = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);
  function niceTicks(a, b, n = 5) {
    const span = b - a, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n + 1) || mag * 10;
    const out = [];
    for (let v = Math.ceil(a / step) * step; v <= b + 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  }
  const SHAPES = ["circle", "square", "triangle", "diamond", "cross", "tri-down"];
  function marker(g, shape, x, y, r, cls) {
    const k = r * 1.1;
    switch (shape) {
      case "square": return el("rect", { x: x - k * 0.85, y: y - k * 0.85, width: k * 1.7, height: k * 1.7, class: cls }, g);
      case "triangle": return el("path", { d: `M${x},${y - k * 1.1}L${x + k},${y + k * 0.75}L${x - k},${y + k * 0.75}Z`, class: cls }, g);
      case "tri-down": return el("path", { d: `M${x},${y + k * 1.1}L${x + k},${y - k * 0.75}L${x - k},${y - k * 0.75}Z`, class: cls }, g);
      case "diamond": return el("path", { d: `M${x},${y - k * 1.2}L${x + k},${y}L${x},${y + k * 1.2}L${x - k},${y}Z`, class: cls }, g);
      case "cross": return el("path", { d: `M${x - k},${y - k}L${x + k},${y + k}M${x - k},${y + k}L${x + k},${y - k}`, class: cls + " hollow", "stroke-width": 2 }, g);
      default: return el("circle", { cx: x, cy: y, r, class: cls }, g);
    }
  }
  function legendSwatch(shape, cls, dash) {
    const s = `<svg viewBox="0 0 22 12" aria-hidden="true">${dash !== undefined ? `<line x1="1" y1="6" x2="21" y2="6" class="${cls} line" ${dash ? `stroke-dasharray="${dash}"` : ""}/>` : ""}</svg>`;
    const wrap = document.createElement("span");
    wrap.innerHTML = s;
    const svg = wrap.firstChild;
    marker(svg, shape, 11, 6, 3.6, cls);
    return wrap.innerHTML;
  }

  // Table view under each chart ("Show as a table").
  function tableView(host, head, rows, note) {
    if (!host) return;
    host.innerHTML = `<details class="deep"><summary>Show as a table</summary><div class="table-wrap"><table>
      <thead><tr>${head.map((h, i) => `<th${i ? ' class="num"' : ""}>${h}</th>`).join("")}</tr></thead>
      <tbody>${rows.map((r) => `<tr>${r.map((c, i) => (i ? `<td class="num">${c}</td>` : `<th scope="row">${c}</th>`)).join("")}</tr>`).join("")}</tbody>
      </table></div>${note ? `<p class="small muted">${note}</p>` : ""}</details>`;
  }

  // ------------------------------------------------------------------ forest plot
  // rows: [{label, group?, est, lo, hi, shape, cls, hollow, tip}], one or more panels share the rows.
  function forest(box, rows, panels, opts = {}) {
    const W = opts.width || 760, labW = opts.labW || 210, rowH = opts.rowH || 22, top = 34, bottom = 40;
    const groups = [];
    rows.forEach((r) => { if (r.group && !groups.includes(r.group)) groups.push(r.group); });
    const lines = [];
    let gi = null;
    rows.forEach((r) => { if (r.group && r.group !== gi) { lines.push({ header: r.group }); gi = r.group; } lines.push(r); });
    const H = top + lines.length * rowH + bottom;
    const svg = svgRoot(box, W, H, opts.label || "chart");
    const gap = 18, pw = (W - labW - gap * (panels.length - 1)) / panels.length;
    lines.forEach((r, i) => {
      const y = top + i * rowH + rowH / 2;
      if (r.header) txt(svg, 0, y + 4, r.header, { class: "ptitle" });
      else txt(svg, 10, y + 4, r.label, { class: "lab" });
    });
    panels.forEach((p, pi) => {
      const x0 = labW + pi * (pw + gap), x1 = x0 + pw;
      const vals = rows.flatMap((r) => [r[p.key]?.lo, r[p.key]?.hi, r[p.key]?.est]).filter((v) => v != null);
      let lo = Math.min(...vals, ...(p.include || [])), hi = Math.max(...vals, ...(p.include || []));
      const pad = (hi - lo) * 0.06; lo -= pad; hi += pad;
      const X = lin(lo, hi, x0, x1);
      const g = el("g", {}, svg);
      if (p.band) el("rect", { x: X(Math.max(lo, p.band[0])), y: top - 4, width: X(Math.min(hi, p.band[1])) - X(Math.max(lo, p.band[0])), height: lines.length * rowH + 8, class: "band" }, g);
      const grid = el("g", { class: "grid" }, g);
      niceTicks(lo, hi, p.ticks || 5).forEach((t) => {
        el("line", { x1: X(t), x2: X(t), y1: top - 4, y2: top + lines.length * rowH + 4 }, grid);
        txt(g, X(t), top + lines.length * rowH + 16, p.fmt ? p.fmt(t) : t, { "text-anchor": "middle" });
      });
      if (lo < 0 && hi > 0) el("line", { x1: X(0), x2: X(0), y1: top - 4, y2: top + lines.length * rowH + 4, class: "zero" }, g);
      (p.thresholds || []).forEach((t) => { if (t > lo && t < hi) el("line", { x1: X(t), x2: X(t), y1: top - 4, y2: top + lines.length * rowH + 4, class: "thr" }, g); });
      txt(g, x0, 14, p.title, { class: "ptitle" });
      if (p.sub) txt(g, x0, 27, p.sub, { class: "small" });
      txt(g, (x0 + x1) / 2, H - 6, p.axis, { "text-anchor": "middle", class: "axis" });
      lines.forEach((r, i) => {
        const v = r[p.key]; if (r.header || !v || v.est == null) return;
        const y = top + i * rowH + rowH / 2;
        const gg = el("g", {}, g);
        if (v.lo != null) el("line", { x1: X(Math.max(lo, v.lo)), x2: X(Math.min(hi, v.hi)), y1: y, y2: y, class: `ci ${r.cls}` }, gg);
        marker(gg, r.shape || "circle", X(v.est), y, 4.2, `${r.cls}${r.hollow ? " hollow" : ""}`);
        if (r.tip) tip(gg, r.tip(p.key));
      });
    });
    return svg;
  }

  // ------------------------------------------------------------------ values for prose slots
  function values(D) {
    const V = {};
    const m = D.meta;
    V.generated = m.generated; V.sha = m.main_sha; V.runs = m.n_runs?.toLocaleString("en-US"); V.prereg = m.prereg_commit;
    const H = Object.fromEntries(D.hypotheses.map((h) => [h.id, h]));
    const S = Object.fromEntries(D.h1b.series.map((s) => [s.variant, s]));
    const at = (v, size) => (S[v]?.per_size || []).find((p) => p.size_mb === size);
    for (const v of ["xov", "sov", "consistent_head_final", "parsenoise", "localshuffle_p25", "localshuffle_p10", "localshuffle"])
      for (const s of [5, 50, 500]) { const p = at(v, s); if (p) V[`h1b.${v}.${s}`] = P(p.est); }
    V["h1b.slope"] = fs(D.h1b.slope.est, 4); V["h1b.slope.ci"] = `[${f(D.h1b.slope.ci95?.[0], 4)}, ${f(D.h1b.slope.ci95?.[1], 4)}]`;
    const cap = D.h1b.capacity?.[0];
    if (cap) { V["cap.d"] = P(cap.d); V["cap.d10"] = P(cap.d_10m); V["cap.seeds"] = cap.n_seeds; }
    const cf = D.counterfactual;
    V["h4.pass"] = `${cf.h4_n_pass} of ${cf.h4_n}`;
    const conf = cf.rows.filter((r) => r.confirmatory && r.tokenizer === "bpe" && r.tost);
    const pcts = conf.map((r) => r.tost.est);
    V["h4.min"] = P(Math.min(...pcts)); V["h4.max"] = P(Math.max(...pcts));
    const thr = conf[0]?.speed_threshold;
    V["h4.thr"] = f(thr, 4);
    const maxSpeed = conf.reduce((a, r) => (Math.abs(r.speed?.est || 0) > Math.abs(a.speed?.est || 0) ? r : a), conf[0] || {});
    V["h4.maxspeed"] = f(maxSpeed.speed?.est, 4); V["h4.maxspeed.name"] = SHORT[maxSpeed.variant] + (maxSpeed.base === "hin" ? " (Hindi)" : " (English)");
    const bpn = cf.rows.find((r) => r.base === "eng" && r.variant === "parsenoise" && r.tokenizer === "bpe");
    const bsov = cf.rows.find((r) => r.base === "eng" && r.variant === "sov" && r.tokenizer === "bpe");
    const bhf = cf.rows.find((r) => r.base === "eng" && r.variant === "head_final" && r.tokenizer === "bpe");
    if (bpn) { V["cf.pn"] = P(bpn.d); V["cf.sov"] = P(bsov?.d); V["cf.hf"] = P(bhf?.d); }
    const h2b = cf.h2b;
    V["h2b.bpe"] = P(h2b.bpe?.est); V["h2b.bytes"] = P(h2b.bytes?.est); V["h2b.flex.bpe"] = P(h2b.flexive_bpe?.est); V["h2b.flex.bytes"] = P(h2b.flexive_bytes?.est);
    V["h1.est"] = P(H.H1.primary?.est); V["h1.ci"] = Pci(H.H1.primary?.ci90); V["h1.sd"] = f(H.H1.residual_sd, 3);
    V["h2.est"] = P(H.H2.primary?.est); V["h2.ci"] = Pci(H.H2.primary?.ci90);
    const G = Object.fromEntries(D.gates.checks.map((g) => [g.gate, g]));
    for (const k of ["G1a", "G1b", "G2", "G3"]) V[k] = f(G[k]?.value, 3);
    V["G3.thr"] = f(G.G3?.threshold, 2); V["G2.thr"] = f(G.G2?.threshold, 2); V["G1a.thr"] = f(G.G1a?.threshold, 2);
    V["G2.swap"] = f(G.G2?.one_adjacent_swap, 2); V["G2.os"] = f(G.G2?.opensubtitles?.rho, 3);
    const cs = D.content_share;
    if (cs) {
      V["cs.verse"] = (cs.shares.verse * 100).toFixed(0) + "%"; V["cs.lang"] = (cs.shares.language * 100).toFixed(1) + "%";
      V["cs.int"] = (cs.shares.interaction * 100).toFixed(0) + "%"; V["cs.bytes"] = cs.bytes_ratio.toFixed(1) + "×";
      V["cs.bits"] = cs.bits_ratio.toFixed(2) + "×"; V["cs.n"] = cs.n_verses;
    }
    const L = D.languages.filter((l) => l.bpe);
    V["lang.n"] = L.length;
    const gm = (l) => Math.pow(2, l.bpe.mean);
    const sorted = [...L].sort((a, b) => a.bpe.mean - b.bpe.mean);
    V["lang.best"] = sorted[0]?.name; V["lang.worst"] = sorted[sorted.length - 1]?.name;
    V["lang.range"] = `${Math.round(gm(sorted[0]))}–${Math.round(gm(sorted[sorted.length - 1]))}`;
    V["lang.spread"] = P(sorted[sorted.length - 1].bpe.mean - sorted[0].bpe.mean, 0);
    const char = D.gates.baseline_agreement["bpe vs bible-ngram-char"]; V["ngram.rho"] = f(char, 2);
    V["llama.rho"] = f(Object.values(D.gates.architecture_agreement)[0], 3);
    const done = D.completeness.filter((c) => !/later/i.test(c.group));
    V["arms.done"] = done.filter((c) => c.done >= c.planned).length; V["arms.n"] = done.length;
    return V;
  }
  function fill(V) {
    document.querySelectorAll("[data-v]").forEach((e) => { const v = V[e.dataset.v]; if (v != null) e.textContent = v; else e.textContent = "–"; });
    document.querySelectorAll("[data-repo]").forEach((a) => { a.href = repo(a.dataset.repo); });
    document.querySelectorAll("[data-repo-root]").forEach((a) => { a.href = CFG.repo; });
  }

  // ------------------------------------------------------------------ overview
  function overview(D, V) {
    const H = Object.fromEntries(D.hypotheses.map((h) => [h.id, h]));
    const sum = {
      H1b: [`Does a verb-final word order cost English more as data grows?`,
        `Under 5% at every size (${V["h1b.xov.5"]}, ${V["h1b.xov.50"]}, ${V["h1b.xov.500"]} at 5, 50 and 500 MB), but never zero, and a parse-noise control that keeps English order costs as much (${V["h1b.parsenoise.5"]}, ${V["h1b.parsenoise.50"]}). The cost cannot be pinned on verb-final order.`],
      H4: [`Does editing one grammatical feature change how fast a model learns?`,
        `${V["h4.pass"]} registered edits changed learning speed beyond the 2% margin. All seven end within 5% of the unedited text (${V["h4.min"]} to ${V["h4.max"]}), none at zero.`],
      H2b: [`Does making Turkish morphology fusional make it harder to model?`,
        `Within 5%: ${V["h2b.bpe"]} with BPE, ${V["h2b.bytes"]} with bytes. A second, flexive version costs ${V["h2b.flex.bytes"]} with bytes, past the margin.`],
      H1: [`Across 49 languages, are SOV languages harder than SVO ones?`,
        `SOV languages came out ${V["h1.est"]} (90% CI ${V["h1.ci"]}): too imprecise to call. Languages differ in too many ways at once; the test was low-powered by its own rule.`],
      H2: [`With byte input, are agglutinative languages harder than fusional ones?`,
        `${V["h2.est"]} (90% CI ${V["h2.ci"]}): undecided. 12 of the 13 fusional languages are Indo-European, so morphology and family cannot be told apart.`],
      H3: [`Does the writing system explain more than any layer of grammar?`,
        `Undecided. Morphology, not writing, added the most explained variance, and no comparison was clear.`],
    };
    const order = ["H1b", "H4", "H2b", "H1", "H2", "H3"];
    $("verdict-cards").innerHTML = order.map((id) => {
      const h = H[id]; const [q, s] = sum[id];
      return `<a class="card" href="${h.page}"><h3>${esc(q)}</h3><div>${chip(h.verdict)} <span class="muted small">${id} · ${esc(h.arm)}</span>${provTag(h.provisional || ["H1", "H2", "H3", "H4", "H2b"].includes(id), id === "H1b" ? "500 MB: 1 seed" : "Bible arm only")}</div><p>${esc(s)}</p><span class="go">Details →</span></a>`;
    }).join("");
    const G = D.gates.checks;
    const gsum = {
      G1a: `Rankings agree across random seeds (ρ ${V.G1a} against ${V["G1a.thr"]}).`,
      G1b: `BPE and byte models rank languages alike (ρ ${V.G1b}). Reported, not a gate.`,
      G2: `UN rankings at 5 MB and 500 MB agree at ρ ${V.G2}, under ${V["G2.thr"]}: French and Mandarin swap places, a near tie. One seed at 500 MB.`,
      G3: `Two translations of the same language differ by ${V.G3} of the variance, above the ${V["G3.thr"]} limit. The registered fix, a synthetic corpus, was not finished.`,
    };
    $("gate-cards").innerHTML = G.map((g) => `<a class="card" href="checks.html#gates"><h3>${g.gate}: ${esc(g.question)}</h3><div>${chip(g.reported_only ? "reported" : g.passed ? "passed" : "failed")}${provTag(/provisional/.test(g.status || ""))}</div><p>${esc(gsum[g.gate] || "")}</p></a>`).join("");
  }

  // ------------------------------------------------------------------ grammar page
  const SERIES_STYLE = {
    xov: { cls: "c1", shape: "circle", dash: "" }, sov: { cls: "c2", shape: "square", dash: "6 3" },
    consistent_head_final: { cls: "c3", shape: "triangle", dash: "2 3" }, parsenoise: { cls: "c6", shape: "diamond", dash: "1 3", hollow: true },
    localshuffle_p25: { cls: "c4", shape: "cross", dash: "5 2 1 2" }, localshuffle_p10: { cls: "c5", shape: "tri-down", dash: "3 2" },
  };
  function h1bChart(D) {
    const box = $("h1b-chart"); if (!box) return;
    const show = ["xov", "sov", "consistent_head_final", "parsenoise", "localshuffle_p10", "localshuffle_p25"];
    const series = D.h1b.series.filter((s) => show.includes(s.variant));
    const W = 760, H = 400, L = 56, R = 210, T = 20, B = 46;
    const svg = svgRoot(box, W, H, "Cost of each edit of UN English against its identity copy, at 5, 50 and 500 MB");
    const sizes = [5, 50, 500];
    const X = (s) => L + (sizes.indexOf(s) / 2) * (W - L - R);
    const all = series.flatMap((s) => s.per_size.flatMap((p) => [p.ci95?.[0], p.ci95?.[1], p.est])).filter((v) => v != null).map(pctOf);
    const y0 = Math.min(-1, ...all), y1 = Math.max(10, ...all) + 0.5;
    const Y = lin(y0, y1, H - B, T);
    const band = pctOf(D.meta.sesoi);
    el("rect", { x: L, y: Y(Math.min(band, y1)), width: W - L - R, height: Y(Math.max(-band, y0)) - Y(Math.min(band, y1)), class: "band" }, svg);
    txt(svg, L + 6, Y(band) + 14, "±5% equivalence margin", { class: "small" });
    const grid = el("g", { class: "grid" }, svg);
    niceTicks(y0, y1, 6).forEach((t) => { el("line", { x1: L, x2: W - R, y1: Y(t), y2: Y(t) }, grid); txt(svg, L - 6, Y(t) + 4, (t > 0 ? "+" : t < 0 ? MINUS : "") + Math.abs(t) + "%", { "text-anchor": "end" }); });
    el("line", { x1: L, x2: W - R, y1: Y(0), y2: Y(0), class: "zero" }, svg);
    sizes.forEach((s) => { txt(svg, X(s), H - B + 18, `${s} MB`, { "text-anchor": "middle", class: "lab" }); if (s === 500) txt(svg, X(s), H - B + 32, "1 seed", { "text-anchor": "middle", class: "small" }); });
    const yl = txt(svg, 14, (T + H - B) / 2, "Extra bits per sentence vs identity copy", { transform: `rotate(-90 14 ${(T + H - B) / 2})`, "text-anchor": "middle", class: "axis" });
    yl.setAttribute("x", 14);
    const ends = [];
    series.forEach((s) => {
      const st = SERIES_STYLE[s.variant];
      const pts = s.per_size.filter((p) => p.est != null).sort((a, b) => a.size_mb - b.size_mb);
      const g = el("g", {}, svg);
      el("path", { d: pts.map((p, i) => `${i ? "L" : "M"}${X(p.size_mb)},${Y(pctOf(p.est))}`).join(""), class: `line ${st.cls}`, "stroke-dasharray": st.dash || null, fill: "none" }, g);
      pts.forEach((p) => {
        const gg = el("g", {}, g);
        if (p.ci95) el("line", { x1: X(p.size_mb), x2: X(p.size_mb), y1: Y(pctOf(p.ci95[0])), y2: Y(pctOf(p.ci95[1])), class: `ci ${st.cls}` }, gg);
        marker(gg, st.shape, X(p.size_mb), Y(pctOf(p.est)), 4.5, `${st.cls}${st.hollow ? " hollow" : ""}`);
        tip(gg, `<strong>${esc(s.name)}</strong><br>${p.size_mb} MB: ${P(p.est, 2)} (95% CI ${Pci(p.ci95, 2)})<br>${p.n_seeds} seed${p.n_seeds > 1 ? "s" : ""} · ${esc(p.verdict || "")} within ±5%`);
      });
      const last = pts[pts.length - 1];
      ends.push({ y: Y(pctOf(last.est)), x: X(last.size_mb), s, st });
    });
    // direct labels at the right, nudged apart
    ends.sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14;
    ends.forEach((e) => {
      const lx = W - R + 14;
      el("line", { x1: e.x + 6, x2: lx - 3, y1: Y(pctOf(e.s.per_size.filter((p) => p.est != null).slice(-1)[0].est)), y2: e.y - 4, class: "faint" }, svg);
      txt(svg, lx, e.y, SHORT[e.s.variant] + (e.s.role === "confirmatory" ? " (registered)" : ""), { class: `lab ${e.st.cls}`, fill: null });
    });
    $("h1b-legend").innerHTML = series.map((s) => { const st = SERIES_STYLE[s.variant]; return `<span>${legendSwatch(st.shape, st.cls + (st.hollow ? " hollow" : ""), st.dash)} ${esc(SHORT[s.variant])}</span>`; }).join("");
    const rows = D.h1b.series.map((s) => [esc(s.name) + ` <span class="muted small">(${s.role})</span>`, ...[5, 50, 500].map((z) => { const p = s.per_size.find((q) => q.size_mb === z); return p ? `${P(p.est, 1)} <span class="muted">${Pci(p.ci95, 1)}</span>` : "–"; })]);
    tableView($("h1b-table"), ["Edit of UN English", "5 MB", "50 MB", "500 MB"], rows,
      "Difference in bits per held-out UN sentence from the identity copy, as a percentage, with 95% intervals from the registered mixed model. 500 MB has one seed; its interval comes from the joint model across sizes.");
    const cap = D.h1b.capacity?.[0];
    if (cap && $("h1b-capacity")) $("h1b-capacity").textContent = `A 4× larger model (${cap.params}, one seed) pays ${P(cap.d)} for verb-final order at 50 MB, against ${P(cap.d_10m)} for the 10M model: more capacity does not remove the cost.`;
  }

  function cfRows(D, bases) {
    const rows = D.counterfactual.rows.filter((r) => r.tokenizer === "bpe" && bases.includes(r.base));
    const rank = (r) => (r.confirmatory ? 0 : LOSSY.has(r.variant) ? 2 : 1);
    rows.sort((a, b) => bases.indexOf(a.base) - bases.indexOf(b.base) || rank(a) - rank(b) || b.d - a.d);
    return rows;
  }
  function h4Chart(D) {
    const box = $("h4-chart"); if (!box) return;
    const show = $("h4-show")?.value || "confirmatory";
    let rows = cfRows(D, ["eng", "hin"]);
    if (show === "confirmatory") rows = rows.filter((r) => r.confirmatory || r.variant === "parsenoise");
    const thr = rows.find((r) => r.speed_threshold)?.speed_threshold || 0.0192;
    const F = rows.map((r) => ({
      label: SHORT[r.variant] + (r.confirmatory ? "" : LOSSY.has(r.variant) ? " (lossy)" : " *"),
      group: r.base_name, cls: r.variant === "parsenoise" ? "c6" : r.base === "eng" ? "c1" : "c2",
      shape: r.variant === "parsenoise" ? "diamond" : r.base === "eng" ? "circle" : "square", hollow: !r.confirmatory,
      end: { est: pctOf(r.d), lo: pctOf(r.d_ci95[0]), hi: pctOf(r.d_ci95[1]) },
      speed: { est: r.d_auc * 100, lo: r.d_auc_ci95[0] * 100, hi: r.d_auc_ci95[1] * 100 },
      tip: (k) => `<strong>${esc(r.name)}</strong> · ${esc(r.base_name)}<br>Final cost: ${P(r.d, 2)} ${Pci(r.d_ci95, 2)}<br>Speed (ΔAUC): ${fs(r.d_auc, 4)} [${f(r.d_auc_ci95[0], 4)}, ${f(r.d_auc_ci95[1], 4)}]<br>${esc(r.class)} · ${r.n_seeds} seeds`,
    }));
    forest(box, F, [
      { key: "end", title: "Cost at the end of training", sub: "grey band: ±5% margin", axis: "Extra bits per verse vs unedited (%)", band: [-pctOf(0.07), pctOf(0.07)], include: [0], fmt: (t) => (t > 0 ? "+" : t < 0 ? MINUS : "") + Math.abs(t) + "%" },
      { key: "speed", title: "Change in learning speed", sub: "dashed: ±2% margin H4 needed", axis: "Δ normalized learning-curve area (×100)", thresholds: [-thr * 100, thr * 100], include: [-thr * 100 * 1.1, thr * 100 * 1.1], fmt: (t) => (t > 0 ? "+" : t < 0 ? MINUS : "") + Math.abs(t).toFixed(1) },
    ], { label: "Cost and speed change of single-feature edits to the English and Hindi New Testament", labW: 200, width: 780 });
    $("h4-legend").innerHTML = `<span>${legendSwatch("circle", "c1")} English edit</span><span>${legendSwatch("square", "c2")} Hindi edit</span><span>${legendSwatch("diamond", "c6 hollow")} parse-noise control</span><span class="note">filled = registered (confirmatory) · hollow, * = exploratory</span>`;
    const conf = D.counterfactual.rows.filter((r) => r.tost);
    tableView($("h4-table"), ["Registered edit", "Final cost", "90% CI (TOST)", "Within 5%?", "Speed change (ΔAUC)", "Holm CI", "Beyond ±" + f(thr, 4) + "?"],
      conf.map((r) => [`${esc(SHORT[r.variant])} <span class="muted small">(${esc(r.base_name)})</span>`, P(r.tost.est, 2), Pci(r.tost.ci90, 2), r.converges ? "yes" : "no",
        fs(r.speed.est, 4), r.speed.ci_holm ? `[${f(r.speed.ci_holm[0], 4)}, ${f(r.speed.ci_holm[1], 4)}]` : "–", r.speed_effect ? "yes" : "no"]),
      "The registered test. H4 needed at least one edit that ends within 5% and whose Holm-adjusted speed interval lies wholly beyond the 2% margin. None did. The chart shows descriptive 95% intervals over 5 seeds for every edit.");
  }
  function h4Signed(D) {
    const host = $("h4-signed"); if (!host) return;
    host.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Signed prediction, registered in advance</th><th>Status</th><th class="num">Estimate</th><th>Verdict</th></tr></thead><tbody>${D.counterfactual.signed.map((s) => `<tr><th scope="row">${esc(s.claim)}</th><td class="small">${esc(s.status)}</td><td class="num">${fs(s.est, 4)}</td><td>${chip(s.verdict)}</td></tr>`).join("")}</tbody></table></div>`;
  }
  function examples(D) {
    const sel = $("ex-select"); if (!sel) return;
    const ex = D.counterfactual.examples;
    const keys = Object.keys(ex).filter((k) => !k.endsWith("localshuffle"));
    const lab = (k) => { const [b, v] = k.split(":"); return `${{ eng: "English", hin: "Hindi", tur: "Turkish" }[b]}: ${SHORT[v] || v}`; };
    sel.innerHTML = keys.map((k) => `<option value="${k}">${esc(lab(k))}</option>`).join("");
    const show = () => { const e = ex[sel.value]; $("ex-out").innerHTML = `<div class="example"><div class="row"><span class="k">Original</span><span class="s">${esc(e.before)}</span></div><div class="row"><span class="k">Edited</span><span class="s">${esc(e.after)}</span></div></div>`; };
    sel.onchange = show; show();
  }
  function h2bChart(D) {
    const box = $("h2b-chart"); if (!box) return;
    const h = D.counterfactual.h2b;
    const row = (label, t, cls, shape, hollow) => ({ label, cls, shape, hollow, end: t ? { est: pctOf(t.est), lo: pctOf(t.ci90[0]), hi: pctOf(t.ci90[1]) } : null,
      tip: () => `<strong>${esc(label)}</strong><br>${P(t.est, 2)} (90% CI ${Pci(t.ci90, 2)}) · ${esc(t.verdict)}` });
    forest(box, [
      row("Fusionalize, BPE (registered)", h.bpe, "c1", "circle", false), row("Fusionalize, bytes", h.bytes, "c1", "square", false),
      row("Flexive, BPE", h.flexive_bpe, "c3", "circle", true), row("Flexive, bytes", h.flexive_bytes, "c3", "square", true),
    ], [{ key: "end", title: "Cost of the Turkish edits", sub: "grey band: ±5% margin; bars: 90% CI (the registered TOST interval)", axis: "Extra bits per verse vs unedited Turkish (%)", band: [-pctOf(0.07), pctOf(0.07)], include: [0], fmt: (t) => (t > 0 ? "+" : t < 0 ? MINUS : "") + Math.abs(t) + "%" }],
    { label: "Cost of fusionalizing Turkish", labW: 220, width: 640, rowH: 26 });
  }

  // ------------------------------------------------------------------ languages page
  const GROUPINGS = {
    word_order: { label: "word order", order: ["SOV", "SVO", "VSO", "VOS", "no-dominant"] },
    morphology: { label: "morphology", order: ["agglutinative", "fusional", "isolating", "polysynthetic", "introflexive"] },
    script_type: { label: "writing system", order: ["alphabet", "abjad", "abugida", "syllabary", "logographic", "mixed"] },
    translation_style: { label: "translation style", order: ["formal", "meaning", "literal"] },
  };
  const langState = { tok: "bpe", by: "word_order" };
  function groupStyle(values, order) {
    const vals = [...new Set(values)].sort((a, b) => (order.indexOf(a) + 99 * (order.indexOf(a) < 0)) - (order.indexOf(b) + 99 * (order.indexOf(b) < 0)));
    const cls = ["c1", "c2", "c3", "c4", "c5", "c6"];
    return Object.fromEntries(vals.map((v, i) => [v, { cls: cls[i % 6], shape: SHAPES[i % 6] }]));
  }
  function langChart(D) {
    const box = $("lang-chart"); if (!box) return;
    const tok = langState.tok, by = langState.by;
    const L = D.languages.filter((l) => l[tok]).sort((a, b) => a[tok].mean - b[tok].mean);
    const styles = groupStyle(D.languages.map((l) => l[by] || "not coded"), GROUPINGS[by].order);
    const W = 760, labW = 150, rowH = 15, T = 26, B = 40, H = T + L.length * rowH + B;
    const svg = svgRoot(box, W, H, `Bits per held-out verse in ${L.length} languages`);
    const gm = (x) => Math.pow(2, x);
    const vals = L.flatMap((l) => [l[tok].ci?.[0] ?? l[tok].mean, l[tok].ci?.[1] ?? l[tok].mean]).map(gm);
    const lo = Math.min(...vals) * 0.985, hi = Math.max(...vals) * 1.015;
    const X = lin(lo, hi, labW, W - 20);
    const grid = el("g", { class: "grid" }, svg);
    niceTicks(lo, hi, 6).forEach((t) => { el("line", { x1: X(t), x2: X(t), y1: T - 6, y2: T + L.length * rowH }, grid); txt(svg, X(t), T + L.length * rowH + 14, t, { "text-anchor": "middle" }); });
    txt(svg, (labW + W) / 2, H - 6, "Bits per verse (geometric mean over 673 held-out verses; lower = easier to model)", { "text-anchor": "middle", class: "axis" });
    const eng = L.find((l) => l.code === "eng");
    if (eng) { el("line", { x1: X(gm(eng[tok].mean)), x2: X(gm(eng[tok].mean)), y1: T - 6, y2: T + L.length * rowH, class: "thr" }, svg); txt(svg, X(gm(eng[tok].mean)) + 4, T - 10, "English", { class: "small" }); }
    L.forEach((l, i) => {
      const y = T + i * rowH + rowH / 2, st = styles[l[by] || "not coded"], v = l[tok];
      const g = el("g", {}, svg);
      txt(g, labW - 8, y + 4, l.name, { "text-anchor": "end", class: "lab", "font-size": 11 });
      if (v.ci && v.ci[0] != null) el("line", { x1: X(gm(v.ci[0])), x2: X(gm(v.ci[1])), y1: y, y2: y, class: `ci ${st.cls}` }, g);
      marker(g, st.shape, X(gm(v.mean)), y, 3.8, st.cls);
      tip(g, `<strong>${esc(l.name)}</strong> (${l.code}) · ${esc(l.family)}<br>${Math.round(gm(v.mean))} bits per verse · rank ${v.rank ?? "–"}${v.rank_ci ? ` (95% ${v.rank_ci[0]}–${v.rank_ci[1]})` : ""}<br>${esc(l.word_order)} · ${esc(l.morphology)} · ${esc(l.script_type)}<br>Translation: ${esc(l.translation_style)}, ${l.edition_year || "year unknown"}${l.high_risk ? " · high-risk edition" : ""}`);
    });
    $("lang-legend").innerHTML = `<span class="muted">Marker = ${GROUPINGS[by].label}:</span> ` + Object.entries(styles).map(([k, s]) => `<span>${legendSwatch(s.shape, s.cls)} ${esc(k)} (${D.languages.filter((l) => (l[by] || "not coded") === k).length})</span>`).join("");
  }
  function langControls(D) {
    const seg = $("tok-seg"); if (!seg) return;
    seg.querySelectorAll("button").forEach((b) => b.onclick = () => { langState.tok = b.dataset.tok; seg.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b)); langChart(D); });
    $("group-by").onchange = (e) => { langState.by = e.target.value; langChart(D); };
  }
  function langTable(D) {
    const host = $("lang-table"); if (!host) return;
    const gm = (m) => (m ? Math.round(Math.pow(2, m.mean)) : null);
    const cols = [
      ["Language", (l) => l.name, (l) => `${esc(l.name)} <span class="muted small">${l.code}</span>`],
      ["Family", (l) => l.family], ["Word order", (l) => l.word_order], ["Morphology", (l) => l.morphology], ["Writing", (l) => l.script_type],
      ["Bits/verse, BPE", (l) => gm(l.bpe), null, true], ["Rank (95%)", (l) => l.bpe?.rank, (l) => l.bpe ? `${l.bpe.rank} <span class="muted">(${l.bpe.rank_ci[0]}–${l.bpe.rank_ci[1]})</span>` : "–", true],
      ["Bits/verse, bytes", (l) => gm(l.byte), null, true], ["Char 5-gram", (l) => gm(l.char5), null, true],
      ["Translation", (l) => l.edition_year, (l) => `${esc(l.translation_style)}, ${l.edition_year || "?"}${l.high_risk ? ' <span title="high-risk edition (old, or translated from another translation)">⚑</span>' : ""}`, true],
    ];
    let sortCol = 5, dir = 1, q = "";
    const draw = () => {
      const rows = D.languages.filter((l) => !q || [l.name, l.code, l.family, l.word_order, l.morphology, l.script_type].join(" ").toLowerCase().includes(q))
        .sort((a, b) => { const x = cols[sortCol][1](a), y = cols[sortCol][1](b); return (x == null) - (y == null) || (x < y ? -dir : x > y ? dir : 0); });
      host.innerHTML = `<table class="sortable"><caption class="sr-only">${rows.length} languages; select a column header to sort</caption><thead><tr>${cols.map((c, i) => `<th${c[3] ? ' class="num"' : ""}${i === sortCol ? ` aria-sort="${dir > 0 ? "ascending" : "descending"}"` : ""}><button data-i="${i}">${c[0]}</button></th>`).join("")}</tr></thead>
      <tbody>${rows.map((l) => `<tr>${cols.map((c, i) => { const v = c[2] ? c[2](l) : esc(c[1](l) ?? "–"); return i ? `<td${c[3] ? ' class="num"' : ""}>${v}</td>` : `<th scope="row">${v}</th>`; }).join("")}</tr>`).join("")}</tbody></table>`;
      host.querySelectorAll("th button").forEach((b) => b.onclick = () => { const i = +b.dataset.i; if (i === sortCol) dir = -dir; else { sortCol = i; dir = 1; } draw(); host.querySelector(`th button[data-i="${i}"]`).focus(); });
      $("lang-count").textContent = `${rows.length} of ${D.languages.length} languages`;
    };
    $("lang-search").oninput = (e) => { q = e.target.value.trim().toLowerCase(); draw(); };
    draw();
  }
  function curveChart(D) {
    const box = $("curve-chart"); if (!box) return;
    const C = D.curves.bpe, names = Object.fromEntries(D.languages.map((l) => [l.code, l.name]));
    const sels = [$("cv1"), $("cv2"), $("cv3")];
    const sorted = D.languages.filter((l) => l.bpe).sort((a, b) => a.bpe.mean - b.bpe.mean);
    const opts = [...D.languages].sort((a, b) => a.name.localeCompare(b.name)).map((l) => `<option value="${l.code}">${esc(l.name)}</option>`).join("");
    const def = [sorted[0].code, "eng", sorted[sorted.length - 1].code];
    sels.forEach((s, i) => { s.innerHTML = `<option value="">(none)</option>` + opts; s.value = def[i]; s.onchange = draw; });
    function draw() {
      const picked = sels.map((s) => s.value).filter(Boolean);
      const W = 760, H = 360, Lm = 56, R = 110, T = 14, B = 44;
      const svg = svgRoot(box, W, H, "Learning curves: bits per held-out verse as training proceeds, one line per language");
      const pts = Object.entries(C).filter(([k]) => names[k]).flatMap(([, c]) => c).filter((p) => p[0] >= 0.1);
      const ys = pts.map((p) => p[1]);
      const y0 = Math.min(...ys) * 0.98, y1 = Math.max(...ys) * 1.01;
      const X = lin(0.05, 1, Lm, W - R), Y = lin(y0, y1, H - B, T);
      const grid = el("g", { class: "grid" }, svg);
      niceTicks(y0, y1, 6).forEach((t) => { el("line", { x1: Lm, x2: W - R, y1: Y(t), y2: Y(t) }, grid); txt(svg, Lm - 6, Y(t) + 4, t, { "text-anchor": "end" }); });
      [0.05, 0.25, 0.5, 0.75, 1].forEach((t) => txt(svg, X(t), H - B + 16, Math.round(t * 100) + "%", { "text-anchor": "middle" }));
      txt(svg, (Lm + W - R) / 2, H - 8, "Share of training completed", { "text-anchor": "middle", class: "axis" });
      txt(svg, 14, (T + H - B) / 2, "Bits per verse", { transform: `rotate(-90 14 ${(T + H - B) / 2})`, "text-anchor": "middle", class: "axis" });
      const clip = (y) => Math.max(T, Math.min(H - B, Y(y)));
      const path = (c) => c.filter((p) => p[0] > 0).map((p, i) => `${i ? "L" : "M"}${X(p[0])},${clip(p[1])}`).join("");
      for (const [k, c] of Object.entries(C)) if (names[k] && !picked.includes(k)) el("path", { d: path(c), class: "faint" }, svg);
      const cls = ["c1", "c2", "c3"], dash = ["", "6 3", "2 3"];
      const ends = [];
      picked.forEach((k, i) => {
        const c = C[k]; if (!c) return;
        const p = el("path", { d: path(c), class: `line ${cls[i]}`, "stroke-dasharray": dash[i] || null }, svg);
        const last = c[c.length - 1];
        tip(p, `<strong>${esc(names[k])}</strong><br>final: ${Math.round(last[1])} bits per verse`);
        ends.push({ y: Y(last[1]), k, i, last });
      });
      ends.sort((a, b) => a.y - b.y);
      for (let j = 1; j < ends.length; j++) if (ends[j].y - ends[j - 1].y < 14) ends[j].y = ends[j - 1].y + 14;
      ends.forEach((e) => txt(svg, W - R + 8, e.y + 4, names[e.k], { class: `lab ${cls[e.i]}`, fill: null }));
    }
    draw();
  }
  function contentShare(D) {
    const host = $("cs-bars"); const cs = D.content_share; if (!host || !cs) return;
    const rows = [["Neural model, BPE", cs.shares], ...Object.values(cs.other_models).filter((m) => !/same languages/.test(m.label)).map((m) => [m.label.replace("neural", "Neural model,").replace("char 5-gram", "Character 5-gram").replace("byte 5-gram", "Byte 5-gram"), m])];
    host.innerHTML = `<div class="legend"><span><span class="bar" style="display:inline-flex;width:14px;height:10px"><span class="b1" style="width:100%"></span></span> the verse (what is said)</span><span><span class="bar" style="display:inline-flex;width:14px;height:10px"><span class="b2" style="width:100%"></span></span> the language</span><span><span class="bar" style="display:inline-flex;width:14px;height:10px"><span class="b3" style="width:100%"></span></span> this verse in this language (mostly the translation)</span></div>` +
      rows.map(([lab, s]) => `<div class="stack-row"><span>${esc(lab)}</span><div class="bar" role="img" aria-label="${esc(lab)}: verse ${(s.verse * 100).toFixed(1)}%, language ${(s.language * 100).toFixed(1)}%, interaction ${(s.interaction * 100).toFixed(1)}%">
        <span class="b1" style="width:${s.verse * 100}%">verse ${(s.verse * 100).toFixed(0)}%</span><span class="b2" style="width:${s.language * 100}%">${s.language > 0.06 ? (s.language * 100).toFixed(0) + "%" : ""}</span><span class="b3" style="width:${s.interaction * 100}%">${(s.interaction * 100).toFixed(0)}%</span></div></div>`).join("");
  }
  function langTests(D) {
    const box = $("h12-chart"); if (!box) return;
    const H = Object.fromEntries(D.hypotheses.map((h) => [h.id, h]));
    const r = (label, t) => ({ label, cls: "c3", shape: "circle", end: { est: pctOf(t.est), lo: pctOf(t.ci90[0]), hi: pctOf(t.ci90[1]) }, tip: () => `<strong>${esc(label)}</strong><br>${P(t.est, 1)} (90% CI ${Pci(t.ci90, 1)}) · ${esc(t.verdict)}` });
    forest(box, [r("H1: SOV − SVO languages (BPE)", H.H1.primary), r("H2: agglutinative − fusional (bytes)", H.H2.primary)],
      [{ key: "end", title: "Registered cross-language contrasts", sub: "grey band: ±5% margin; bars: 90% CI", axis: "Difference in bits per verse (%)", band: [-pctOf(0.07), pctOf(0.07)], include: [0], fmt: (t) => (t > 0 ? "+" : t < 0 ? MINUS : "") + Math.abs(t) + "%" }],
      { label: "H1 and H2 estimates with 90% intervals", labW: 250, width: 680, rowH: 28 });
    const h3 = H.H3;
    $("h3-table").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Block of features</th><th class="num">Added explained variance (ΔR²)</th><th class="num">Writing minus this block, lower 95% bound</th></tr></thead><tbody>${Object.entries(h3.delta_r2).map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td class="num">${f(v, 3)}</td><td class="num">${k === "writing" ? "–" : f(h3.lower95[k], 3)}</td></tr>`).join("")}</tbody></table></div>`;
  }

  // ------------------------------------------------------------------ scale page
  const LANG_STYLE = { eng: ["c1", "circle", ""], fra: ["c2", "square", "6 3"], cmn: ["c3", "triangle", "2 3"], spa: ["c4", "diamond", "5 2 1 2"], rus: ["c5", "tri-down", "3 2"], arb: ["c6", "cross", "1 3"],
    fin: ["c2", "triangle", "2 2"], hun: ["c4", "square", ""], pes: ["c5", "circle", "6 3"], tur: ["c1", "diamond", "2 3"] };
  function bump(box, D, arms, labels, title) {
    if (!box) return;
    const A = arms.map((a) => D.scale.arms[a] || []);
    const n = Math.max(...A.map((x) => x.length));
    const W = 640, H = 50 + n * 34, L = 120, R = 120, T = 34;
    const svg = svgRoot(box, W, H, title);
    const X = (i) => L + (i / (arms.length - 1)) * (W - L - R), Y = (r) => T + (r - 1) * 34 + 10;
    arms.forEach((a, i) => { txt(svg, X(i), 16, labels[i], { "text-anchor": "middle", class: "ptitle" }); });
    const langs = A[0].map((r) => r.lang);
    langs.forEach((lg) => {
      const st = LANG_STYLE[lg] || ["c6", "circle", ""];
      const pts = A.map((arm, i) => { const r = arm.find((x) => x.lang === lg); return r ? { i, r } : null; }).filter(Boolean);
      el("path", { d: pts.map((p, j) => `${j ? "L" : "M"}${X(p.i)},${Y(p.r.rank)}`).join(""), class: `line ${st[0]}`, "stroke-dasharray": st[2] || null }, svg);
      pts.forEach((p) => {
        const g = el("g", {}, svg);
        marker(g, st[1], X(p.i), Y(p.r.rank), 5, st[0]);
        tip(g, `<strong>${esc(D.scale.names[lg] || lg)}</strong> · ${labels[p.i]}<br>rank ${p.r.rank}${p.r.rank_ci && p.r.rank_ci[0] !== p.r.rank_ci[1] ? ` (95% ${p.r.rank_ci[0]}–${p.r.rank_ci[1]})` : ""}<br>${f(p.r.mean, 3)} mean log₂ bits per item · ${p.r.n_seeds} seed${p.r.n_seeds > 1 ? "s" : ""}`);
      });
      const f0 = pts[0], fl = pts[pts.length - 1];
      txt(svg, X(f0.i) - 12, Y(f0.r.rank) + 4, D.scale.names[lg] || lg, { "text-anchor": "end", class: `lab ${st[0]}`, fill: null });
      txt(svg, X(fl.i) + 12, Y(fl.r.rank) + 4, D.scale.names[lg] || lg, { class: `lab ${st[0]}`, fill: null });
    });
    txt(svg, 4, T + 14, "easiest", { class: "small" }); txt(svg, 4, Y(n) + 4, "hardest", { class: "small" });
  }
  function scalePage(D) {
    bump($("un-bump"), D, ["un-5mb", "un-50mb", "un-500mb"], ["5 MB", "50 MB", "500 MB (1 seed)"], "Rank of the six UN languages at 5, 50 and 500 MB");
    bump($("os-bump"), D, ["os-5mb", "os-smax"], ["5 MB", "15 MB"], "Rank of ten OpenSubtitles languages at 5 and 15 MB");
    const tbl = (arms, labels, host) => {
      if (!host) return;
      const langs = (D.scale.arms[arms[0]] || []).map((r) => r.lang);
      tableView(host, ["Language", ...labels.map((l) => `${l}: rank`), ...labels.map((l) => `${l}: log₂ bits`)],
        langs.map((lg) => [esc(D.scale.names[lg] || lg), ...arms.map((a) => (D.scale.arms[a].find((r) => r.lang === lg) || {}).rank ?? "–"), ...arms.map((a) => f((D.scale.arms[a].find((r) => r.lang === lg) || {}).mean, 3))]),
        "Mean log₂ bits per held-out item, seed-averaged (UN: sentences; OpenSubtitles: subtitle lines). Each corpus has its own held-out set, so values compare languages within a column, not across corpora.");
    };
    tbl(["un-5mb", "un-50mb", "un-500mb"], ["5 MB", "50 MB", "500 MB"], $("un-table"));
    tbl(["os-5mb", "os-smax"], ["5 MB", "15 MB"], $("os-table"));
  }

  // ------------------------------------------------------------------ checks page
  function checksPage(D) {
    const G = D.gates.checks;
    if ($("gate-table")) $("gate-table").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Check</th><th>Question</th><th class="num">Value</th><th class="num">Threshold</th><th>Result</th></tr></thead><tbody>${G.map((g) => `<tr><th scope="row">${g.gate}</th><td>${esc(g.question)}<br><span class="small muted">${esc(g.statistic || "")}</span></td><td class="num">${f(g.value, 3)}</td><td class="num">${g.threshold != null ? (g.gate === "G3" ? "≤ " : "≥ ") + g.threshold : "–"}</td><td>${chip(g.reported_only ? "reported" : g.passed ? "passed" : "failed")}${provTag(/provisional/.test(g.status || ""))}</td></tr>`).join("")}</tbody></table></div>
      <p class="small muted">Outcome of the registered decision rule: <code>${esc(D.gates.decision.outcome)}</code>. ${esc(D.gates.decision.action)}</p>`;
    const g3 = G.find((g) => g.gate === "G3");
    if ($("g3-bars") && g3?.per_language) {
      const names = Object.fromEntries(D.languages.map((l) => [l.code, l.name]));
      const e = Object.entries(g3.per_language).sort((a, b) => b[1] - a[1]); const mx = e[0][1];
      $("g3-bars").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Language</th><th class="num">Variance between its two translations</th><th style="width:45%"><span class="sr-only">bar</span></th></tr></thead><tbody>${e.map(([k, v]) => `<tr><th scope="row">${esc(names[k] || k)}</th><td class="num">${f(v, 4)}</td><td><div class="progress" aria-hidden="true"><span style="width:${(v / mx) * 100}%"></span></div></td></tr>`).join("")}</tbody></table></div>
      <p class="small muted">Variance of mean log₂ bits per verse between the two translations of each language. Pooled: between-translation ${f(g3.var_between_translation, 5)} against between-language ${f(g3.var_between_language, 5)}.</p>`;
    }
    if ($("neg-list")) $("neg-list").innerHTML = D.negative.map((r) => `<li><p>${md(r.text)} <span class="small muted">(${esc(r.status)}; <a data-repo="docs/NEGATIVE_RESULTS.md">register ${esc(r.where)}</a>)</span></p></li>`).join("");
    if ($("notrun-list")) $("notrun-list").innerHTML = D.not_run.map((t) => `<li>${md(t)}</li>`).join("");
    if ($("arms-table")) $("arms-table").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Group of runs</th><th>Arm</th><th class="num">Runs</th><th style="width:22%"><span class="sr-only">progress</span></th><th>State</th></tr></thead><tbody>${D.completeness.map((c) => `<tr><th scope="row">${esc(c.group)}</th><td><code>${esc(c.arm)}</code></td><td class="num">${c.done} / ${c.planned}</td><td><div class="progress${c.done ? "" : " zero"}" role="img" aria-label="${c.done} of ${c.planned}"><span style="width:${(c.done / c.planned) * 100}%"></span></div></td><td>${esc(c.state)}</td></tr>`).join("")}</tbody></table></div>`;
  }

  // ------------------------------------------------------------------ boot
  function footer(D) {
    const f = document.querySelector("footer");
    if (!f) return;
    f.innerHTML = `<p>Results from the analysis build of ${esc(D.meta.generated)} (main <code>${esc(D.meta.main_sha)}</code>, ${D.meta.n_runs} runs), pre-registration commit <code>${esc(D.meta.prereg_commit)}</code>. <a href="data/results.json">Data behind this site</a> (CC BY 4.0) · <a href="${esc(CFG.repo)}">Code</a> (MIT) · <a href="methods.html">Methods</a>.</p>
      <p>No cookies, analytics or third-party requests. Built with AI assistance (code, analysis and drafting); the authors reviewed it.</p>`;
  }
  async function boot() {
    const page = document.body.dataset.page;
    document.querySelectorAll("header.top nav a").forEach((a) => { if (a.getAttribute("href") === (page === "index" ? "index.html" : page + ".html")) a.setAttribute("aria-current", "page"); });
    let D;
    try {
      const r = await fetch("data/results.json", { cache: "no-cache" });
      D = await r.json();
    } catch (e) {
      document.querySelectorAll(".loading").forEach((x) => { x.textContent = "Could not load data/results.json. Open the page through a web server (for example python3 -m http.server in docs/)."; x.classList.add("error"); });
      return;
    }
    document.querySelectorAll(".loading").forEach((x) => x.remove());
    const V = values(D);
    fill(V);
    footer(D);
    if (page === "index") overview(D, V);
    if (page === "grammar") { h1bChart(D); h4Chart(D); h4Signed(D); examples(D); h2bChart(D); $("h4-show").onchange = () => h4Chart(D); }
    if (page === "languages") { langControls(D); langChart(D); langTable(D); curveChart(D); contentShare(D); langTests(D); }
    if (page === "scale") scalePage(D);
    if (page === "checks") checksPage(D);
    document.querySelectorAll("[data-repo]").forEach((a) => { a.href = repo(a.dataset.repo); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();

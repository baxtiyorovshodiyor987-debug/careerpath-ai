// The recommendation engine for the stand-alone page, which has no server to call.
// Port of prediction/{interests,skills,sources,ai_engine,services}.py; it answers the same API calls.
// All data and constants come from Python (`manage.py build_app`). prediction/test_webapp.py checks that both agree.
function CPEngine(D, store) {
  const C = D.const, DIM = C.DIM, TYPES = "RIASEC", range = n => [...Array(n).keys()];
  const sum = a => a.reduce((x, y) => x + y, 0), dot = (a, b) => sum(a.map((x, i) => x * b[i]));
  const norm = v => Math.sqrt(dot(v, v)), centred = v => { const m = sum(v) / v.length; return v.map(x => x - m); };
  const clamp = x => Math.max(0, Math.min(10, x)), r1 = x => Math.round(x * 10) / 10;
  const bad = m => { throw { data: [m] }; };

  // --- interests.py
  const byId = Object.fromEntries(D.items.map(i => [i.id, i]));
  const load = i => { const h = [0, 0, 0, 0, 0, 0, 1]; h[TYPES.indexOf(i.dim)] = i.key; for (const d in i.also) h[TYPES.indexOf(d)] = i.also[d] * i.key; return h; };
  const H = Object.fromEntries(D.items.map(i => [i.id, load(i)]));
  const prior = () => range(7).map(i => range(7).map(j => i == 6 || j == 6 ? (i == j ? C.BIAS_VAR : 0) : C.HEX[Math.min((i - j + 6) % 6, (j - i + 6) % 6)]));
  const gain = (cov, h) => { const ph = cov.map(r => dot(r, h)); return [ph, dot(ph, h) + C.NOISE]; };
  function update(mean, cov, h, y) {
    const [ph, s] = gain(cov, h), err = y - dot(mean, h);
    return [mean.map((m, i) => m + ph[i] / s * err), cov.map((r, i) => r.map((c, j) => c - ph[i] * ph[j] / s))];
  }
  function quality(ans, mean) {
    const v = Object.values(ans), n = v.length;
    if (n >= 8 && new Set(v).size == 1) return "same";
    if (n >= 15) {
      const avg = sum(v) / n, rss = sum(Object.entries(ans).map(([k, x]) => (x - 3 - dot(mean, H[k])) ** 2)) / n;
      if (rss > 1.18 && rss > 0.6 * sum(v.map(x => (x - avg) ** 2)) / n) return "noisy";
    }
    return "ok";
  }
  function posterior(ans) {
    let mean = Array(7).fill(0), cov = prior();
    for (const k in ans) [mean, cov] = update(mean, cov, H[k], ans[k] - 3);
    const q = quality(ans, mean), w = { ok: 1, noisy: 0.5, same: 0 }[q], b = prior();
    return [mean.slice(0, 6).map(m => m * w), cov.slice(0, 6).map((r, i) => r.slice(0, 6).map((c, j) => w * c + (1 - w) * b[i][j])), q];
  }
  function nextItem(ans, contrasts) {
    const left = D.items.filter(i => !(i.id in ans));
    if (!left.length) return null;
    if (Object.keys(ans).length < C.MIN_ITEMS) {
      const seen = new Set(Object.keys(ans).map(k => byId[k].dim + byId[k].key));
      for (const key of [1, -1]) for (const d of "RSIEAC") if (!seen.has(d + key)) { const p = left.find(i => i.dim == d && i.key == key); if (p) return p; }
    }
    let cov = prior(), best = null, top = -1;
    for (const k in ans) cov = update(Array(7).fill(0), cov, H[k], 0)[1];
    const total = sum(range(6).map(i => cov[i][i]));
    const cvar = sum(contrasts.map(c => sum(range(6).map(i => sum(range(6).map(j => c[i] * cov[i][j] * c[j])))))) || 1;
    for (const it of left) {
      const [ph, s] = gain(cov, H[it.id]), six = ph.slice(0, 6);
      const score = dot(six, six) / s / total + sum(contrasts.map(c => dot(c, six) ** 2)) / s / cvar;
      if (score > top) { top = score; best = it; }
    }
    return best;
  }

  // --- skills.py
  const rx = s => s.replace(/[\\^$.*+?()[\]{}|\/]/g, "\\$&"), W = "[\\p{L}\\p{N}_]";
  const pattern = a => a.split(/\s+/).map(w => rx(w.replace(/\*+$/, "")) + (w.endsWith("*") ? W + "*" : "")).join("\\s+");
  const RX = D.skills.map(s => [s.id, new RegExp(`(?<!${W})(?:${s.aliases.map(pattern).join("|")})(?!${W})`, "u")]);
  const NEG = new RegExp(C.NEGATED);
  function extract(text) {
    if (typeof text != "string" || !text.trim()) bad("CV matni bo'sh.");
    if (text.length > C.MAX_CHARS) bad(`CV matni ${C.MAX_CHARS} belgidan oshmasin.`);
    const clean = text.toLowerCase().replace(/ё/g, "е").replace(/[ʻʼ‘’`´]/g, "'").split(/[\n;,!?]|\.\s/).filter(p => !NEG.test(p)).join("\n");
    return RX.filter(([, r]) => r.test(clean)).map(([i]) => i);
  }
  function coverage(have, req) {
    if (!req.length) return 0;
    const w = [3, 3, 2, 2, 1, 1].slice(0, req.length);
    return sum(w.map((x, i) => have.includes(req[i]) ? x : 0)) / sum(w);
  }

  // --- sources.py
  const list = (d, n, lo, hi, none) => { if (!Array.isArray(d) || d.length != n || d.some(x => !(none && x == null) && !(typeof x == "number" && x >= lo && x <= hi))) bad("Qiymatlar noto'g'ri."); return d; };
  const weighted = (items, vals) => range(DIM).map(d => {
    const c = sum(items.map(m => Math.abs(m[1][d])));
    return c ? clamp(sum(items.map((m, i) => m[1][d] * vals[i])) / c) : null;
  });
  const none = () => Array(DIM).fill(null);
  const score = {
    iq(data) {
      list(data, D.iq.length, 0, 2, true);
      const right = [0, 0, 0], total = [0, 0, 0], e = none();
      data.forEach((a, i) => { const [, , ok, d] = D.iq[i]; total[d]++; if (a === ok) right[d]++; });
      range(3).forEach(d => e[d] = 2 + 8 * right[d] / total[d]);
      e[7] = 3 + 7 * sum(right) / D.iq.length;
      return [e, { correct: sum(right), iq_estimate: 85 + sum(right) * 7 }];
    },
    riasec(data) {
      if (Object.keys(data).length < C.MIN_ITEMS) bad(`Kamida ${C.MIN_ITEMS} ta savolga javob bering.`);
      const [interests, icov, q] = posterior(data);
      return [none(), { interests, icov, quality: q }];
    },
    cv: data => [none(), { skills: data.skills ? D.skills.map(s => s.id).filter(i => data.skills.includes(i)) : extract(data.text) }],
    apps: data => [weighted(D.apps, list(data, D.apps.length, 0, 24).map(h => clamp(2 + h * 2.2))), {}],
    grades: data => [weighted(D.grades, list(data, D.grades.length, 2, 5).map(g => (g - 2) / 3 * 10)), {}],
    fitness(data) { const [s, d, z] = list(data, 3, 0, 30), e = none(); e[6] = clamp(s / 1.6 + d * 0.8); e[7] = clamp(z); return [e, {}]; },
  };

  // --- ai_engine.py
  const blank = () => ({ interests: Array(6).fill(0), icov: prior().slice(0, 6).map(r => r.slice(0, 6)), abilities: Array(DIM).fill(C.ABILITY_MEAN), avar: Array(DIM).fill(C.ABILITY_VAR), skills: null });
  function profile() {
    const p = blank(), ev = [];
    for (const [k, r] of Object.entries(store.get())) {
      const n = D.noise[k];
      if (n) ev.push([r.scores, n * (1 + Math.max(0, Math.floor((Date.now() - r.ts) / 864e5) / 365))]);
      else if (k == "riasec") { p.interests = r.extra.interests; p.icov = r.extra.icov; }
      else if (k == "cv") p.skills = r.extra.skills;
    }
    range(DIM).forEach(d => {
      let prec = 1 / C.ABILITY_VAR, acc = C.ABILITY_MEAN / C.ABILITY_VAR;
      for (const [s, n] of ev) if (s[d] != null) { prec += 1 / n; acc += s[d] / n; }
      p.abilities[d] = acc / prec; p.avar[d] = 1 / prec;
    });
    return p;
  }
  const info = p => [Math.max(0, 1 - sum(range(6).map(i => p.icov[i][i])) / 6), Math.max(0, 1 - sum(p.avar) / DIM / C.ABILITY_VAR), p.skills ? Math.min(1, p.skills.length / 5) : 0];
  const accuracy = p => { const [i, a, s] = info(p); return Math.round(10 + 90 * (0.5 * i + 0.3 * a + 0.2 * s)); };
  const known = p => p.avar.map(v => v < 0.95 * C.ABILITY_VAR);
  const unit = v => { const c = centred(v), n = norm(c) || 1; return c.map(x => x / n); };
  const T = D.professions.map(x => {
    const h = Array(6).fill(0); [...x.holland].forEach((l, i) => h[TYPES.indexOf(l)] = [1, 0.67, 0.4][i]);
    const tot = sum(x.ideal_vector) || 1;
    return { x, code: x.holland, interest: unit(h), ideal: x.ideal_vector, shape: unit(x.ideal_vector), importance: x.ideal_vector.map(v => v / tot), skills: x.required_skills };
  });
  const iu = (ci, ni, t) => t.code ? dot(ci, t.interest) / (ni + 0.4) : 0;
  const au = (ab, ca, na, t) => 0.6 * dot(ca, t.shape) / (na + 1.5) + 0.4 * Math.max(-1, 1 - sum(t.ideal.map((i, d) => i > ab[d] ? t.importance[d] * (i - ab[d]) : 0)) / 3);
  const su = (have, t) => 2 * Math.sqrt(coverage(have, t.skills)) - 1;
  const weights = p => { const [i, a, s] = info(p); return [C.W_INTEREST * i, C.W_ABILITY * a, C.W_SKILL * s]; };
  function utilities(p, t) { const ci = centred(p.interests), ca = centred(p.abilities); return [iu(ci, norm(ci), t), au(p.abilities, ca, norm(ca), t), su(p.skills || [], t)]; }
  const fit = (p, t) => { const w = weights(p); return dot(w, utilities(p, t)) / (sum(w) + C.W_PRIOR); };
  const match = (p, t) => r1(50 + 50 * fit(p, t));
  function rng(seed) { // mulberry32 and Box-Muller: a fixed seed, so the same profile always gives the same answer
    const u = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    return [u, () => Math.sqrt(-2 * Math.log(1 - u())) * Math.cos(6.283185307179586 * u())];
  }
  function cholesky(a) {
    const l = a.map(r => r.map(() => 0));
    a.forEach((_, i) => { for (let j = 0; j <= i; j++) { let s = a[i][j]; for (let k = 0; k < j; k++) s -= l[i][k] * l[j][k]; l[i][j] = i == j ? Math.sqrt(Math.max(s, 1e-9)) : s / l[j][j]; } });
    return l;
  }
  function simulate(p, draws = C.DRAWS) {
    const [u, g] = rng(1), low = cholesky(p.icov), sd = p.avar.map(Math.sqrt), bw = weights(p), s = T.map(t => su(p.skills || [], t));
    const first = T.map(() => 0), top = T.map(() => 0), vals = T.map(() => []);
    for (let n = 0; n < draws; n++) {
      const z = range(6).map(g), ci = centred(p.interests.map((m, i) => m + dot(low[i], z)));
      const ab = p.abilities.map((m, d) => clamp(m + sd[d] * g())), ca = centred(ab), ni = norm(ci), na = norm(ca);
      const w = bw.map(x => x * (0.7 + 0.6 * u())), total = sum(w) + C.W_PRIOR;
      const f = T.map((t, i) => { const v = (w[0] * iu(ci, ni, t) + w[1] * au(ab, ca, na, t) + w[2] * s[i]) / total + g() * C.OCC_NOISE; vals[i].push(v); return v; });
      range(T.length).sort((a, b) => f[b] - f[a]).slice(0, C.TOP_K).forEach((i, k) => { top[i]++; if (!k) first[i]++; });
    }
    return vals.map((v, i) => {
      v.sort((a, b) => a - b);
      return { first: first[i] / draws, top5: top[i] / draws, low: Math.round(Math.max(0, 50 + 50 * v[Math.floor(draws * .1)])), high: Math.round(Math.min(100, 50 + 50 * v[Math.floor(draws * .9)])) };
    });
  }
  const confidence = x => x >= 0.7 ? "yuqori" : x >= 0.35 ? "o'rta" : "past";
  const gap = (p, t) => t.ideal.map((i, d) => r1(Math.max(0, i - p.abilities[d])));
  function months(p, t) {
    const base = t.x.learn_months, left = 1 - 0.8 * coverage(p.skills || [], t.skills), g = sum(gap(p, t)) / (sum(t.ideal) || 1);
    return Math.max(1, Math.round(Math.max(base > 24 && left > 0.5 ? base * 0.5 : 1, base * (0.5 + g) * left)));
  }
  function upgrades(p, t) {
    const base = match(p, t), k = known(p), out = [];
    gap(p, t).forEach((g, d) => {
      if (g < 1 || !k[d]) return;
      const abilities = p.abilities.slice(); abilities[d] = t.ideal[d];
      const m = r1(match({ ...p, abilities }, t) - base);
      if (m >= 0.1) out.push({ dimension: C.DIMENSIONS[d], points: g, match_gain: m });
    });
    return out.sort((a, b) => b.match_gain - a.match_gain).slice(0, 3);
  }

  // --- services.py
  function careerMap(p) {
    const sim = simulate(p), have = p.skills || [];
    return T.map((t, i) => {
      const m = match(p, t), s = sim[i], { id, title, title_ru, title_en, category } = t.x;
      return { id, title, title_ru, title_en, category, match: m, low: Math.min(s.low, Math.round(m)), high: Math.max(s.high, Math.round(m)), probability: s.first * 100, top5: Math.round(s.top5 * 100), confidence: confidence(s.top5), months: months(p, t), coverage: Math.round(coverage(have, t.skills) * 100), missing: t.skills.filter(x => !have.includes(x)) };
    }).sort((a, b) => b.match - a.match || b.top5 - a.top5);
  }
  function explore(items) {
    const seen = new Set(items.slice(0, C.TOP_K).map(x => x.category)), out = [];
    for (const x of items.slice(C.TOP_K)) if (out.length < 2 && !seen.has(x.category)) { seen.add(x.category); out.push(x); }
    return out;
  }
  function interests(p) {
    if (info(p)[0] <= 0.01) return null;
    const o = range(6).sort((a, b) => p.interests[b] - p.interests[a]);
    return { code: o.slice(0, 3).map(i => TYPES[i]).join(""), scores: o.map(i => ({ type: TYPES[i], score: Math.round(Math.max(0, Math.min(100, 50 + 25 * p.interests[i]))) })) };
  }
  function payload() {
    const p = profile(), rows = store.get(), map = careerMap(p), todo = Object.keys(D.noise).filter(k => !rows[k]);
    return { dimensions: C.DIMENSIONS, vector: p.abilities.map(r1), known: known(p), accuracy: accuracy(p), connected: Object.keys(rows), next_source: todo.sort((a, b) => D.gain[b] - D.gain[a])[0] || null, iq_estimate: rows.iq?.extra.iq_estimate ?? null, interests: interests(p), answer_quality: rows.riasec?.extra.quality ?? null, skill_ids: p.skills || [], map, explore: explore(map) };
  }
  function card(id) {
    const p = profile(), t = T.find(t => t.x.id == id), [wi, wa, ws] = weights(p), ui = utilities(p, t)[0];
    const shared = [...t.code].filter(c => p.interests[TYPES.indexOf(c)] > 0.3), level = shared.length && ui > 0.2 ? "match" : ui < 0 ? "low" : "partial";
    return { ...careerMap(p).find(x => x.id == id), months_to_learn: months(p, t), upgrades: upgrades(p, t), roadmap: null,
      reasons: { interest: wi > 0.01 ? level : null, types: wi > 0.01 && level == "match" ? shared : [], abilities: wa > 0.01 ? range(DIM).filter(d => t.ideal[d] >= 7 && p.abilities[d] >= t.ideal[d] - 1 && p.abilities[d] >= 6) : [], skills: ws > 0.01 ? t.skills.filter(s => p.skills.includes(s)) : [] } };
  }
  function test({ answers = {}, lang = "uz" }) {
    const n = Object.keys(answers).length, p = blank(); let q, contrasts = [], done = n >= C.MAX_ITEMS;
    [p.interests, p.icov, q] = posterior(answers);
    if (n >= C.MIN_ITEMS && !done) {
      const s = simulate(p, 120), lead = range(T.length).sort((a, b) => fit(p, T[b]) - fit(p, T[a])).slice(0, 8);
      contrasts = lead.slice(1).map(j => T[lead[0]].interest.map((a, i) => a - T[j].interest[i]));
      done = sum(lead.slice(0, C.TOP_K).map(i => s[i].top5)) / C.TOP_K >= 0.6;
    }
    const it = done ? null : nextItem(answers, contrasts);
    return { done: !it, answered: n, min: C.MIN_ITEMS, max: C.MAX_ITEMS, item: it && { id: it.id, text: it[lang] || it.uz }, quality: q, interests: interests(p) };
  }

  async function api(url, method = "GET", body) {
    const [a, b] = url.split("/");
    if (a == "sources" && !b) return D.config;
    if (a == "professions") return b ? card(+b) : D.professions;
    if (a == "interest-test") return test(body);
    if (a == "sources") {
      const rows = store.get();
      if (method == "DELETE") { delete rows[b]; store.set(rows); return null; }
      if (!body.consent) bad("Ma'lumotdan foydalanishga rozilik kerak.");
      const [scores, extra] = score[b](body.data);
      store.set({ ...rows, [b]: { scores, extra, ts: Date.now() } });
      return payload();
    }
    if (a == "profile") return payload();
    throw { detail: "404" };
  }
  return { api };
}
if (typeof module != "undefined") module.exports = CPEngine;

/* price-dynamics — Plain-language Production Web App (Vanilla JS) */
(function () {
  "use strict";

  let DATA = null;
  let activeSectorKey = "nonferrous";
  let simHorizon = 6;
  const simState = { fx: 0, crude: 0, copper: 0, steel: 0 };

  const SLIDERS = [
    { key: "fx", label: "為替（ドル円）", hint: "いまの基準から +10円＝円安 / −10円＝円高", min: -20, max: 20, step: 1, unit: "円" },
    { key: "crude", label: "原油の値段", hint: "化学・プラスチック・エネルギーの元", min: -30, max: 30, step: 5, unit: "%" },
    { key: "copper", label: "銅・非鉄金属", hint: "電線・基板・モーターの材料", min: -30, max: 30, step: 5, unit: "%" },
    { key: "steel", label: "鉄鋼（鋼板・棒鋼）", hint: "車体・筐体・ねじ・加工部品の元", min: -20, max: 20, step: 2, unit: "%" },
  ];

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function fmtSigned(v, digits = 1, unit = "%") {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    const s = v > 0 ? "+" : v < 0 ? "−" : "";
    return `${s}${Math.abs(v).toFixed(digits)}${unit}`;
  }

  function showToast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.add("is-show");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.remove("is-show"), 2200);
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => showToast("クリップボードにコピーしました！")).catch(() => fallbackCopy(text));
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    showToast("クリップボードにコピーしました！");
  }

  function switchTab(tabId) {
    $$(".tab-btn").forEach((b) => b.classList.toggle("is-active", b.dataset.tab === tabId));
    $$(".view").forEach((v) => v.classList.toggle("is-active", v.id === `view-${tabId}`));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function initHeaderAndDrawer() {
    $$(".tab-btn").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));

    const backdrop = $("#dict-backdrop");
    $("#open-dict-btn").addEventListener("click", () => backdrop.classList.add("is-open"));
    $("#close-dict-btn").addEventListener("click", () => backdrop.classList.remove("is-open"));
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("is-open");
    });

    $("#dict-list").innerHTML = DATA.terms
      .map(
        (t) => `
        <div class="term-item">
          <div class="term-title">${t.term}</div>
          <p class="term-body">${t.meaning}</p>
        </div>`
      )
      .join("");

    $("#updated-tag").textContent = `最新データ：${DATA.meta.updated_month}（食料品除く）`;
  }

  /* ① Overview */
  function renderOverview() {
    const snap = DATA.snapshot;
    const sortedByYoy = [...DATA.sectors].sort((a, b) => b.yoy - a.yoy);
    const top = sortedByYoy[0];
    const hardest = [...DATA.sectors].sort((a, b) => a.tankan_gap - b.tankan_gap)[0];

    $("#overview-answers").innerHTML = `
      <div class="answer-card">
        <div class="answer-step">答え 1｜いま一番上がっているもの</div>
        <div class="answer-value is-warn num">${top.label} ${fmtSigned(top.yoy, 1)}</div>
        <p class="answer-desc">海外の仕入れ（輸入物価）は <strong>${fmtSigned(snap.ipi.yoy, 1)}</strong>。原油（${fmtSigned(snap.crude.yoy, 1)}）と銅（${fmtSigned(snap.copper.yoy, 1)}）の高さが目立っています。</p>
      </div>
      <div class="answer-card">
        <div class="answer-step">答え 2｜これから遅れて効くもの</div>
        <div class="answer-value is-accent num">6〜12か月後</div>
        <p class="answer-desc">工場全体の値札は <strong>${fmtSigned(snap.cgpi.yoy, 1)}</strong>。鋼板から自動車部品まで<strong>半年</strong>、部品から完成車までは<strong>さらに1年</strong>おくれて届きます。</p>
      </div>
      <div class="answer-card">
        <div class="answer-step">答え 3｜値上げが追いついていない分野</div>
        <div class="answer-value is-bad num">${hardest.label} ${hardest.tankan_gap}</div>
        <p class="answer-desc">材料高をまだ売値に乗せきれず、我慢している企業が多い分野です。輸送用機械（−25）や金属製品（−27）も同様です。</p>
      </div>
    `;

    const flowIpi = $("#flow-ipi-val");
    if (flowIpi) flowIpi.textContent = `輸入物価 ${fmtSigned(snap.ipi.yoy, 1)}`;

    const tickers = [
      { label: "ドル円", val: `${snap.usdjpy.value.toFixed(1)}円`, yoy: snap.usdjpy.yoy },
      { label: "ドバイ原油", val: `$${snap.crude.value.toFixed(1)}`, yoy: snap.crude.yoy },
      { label: "銅（1トン）", val: `$${Math.round(snap.copper.value).toLocaleString()}`, yoy: snap.copper.yoy },
      { label: "アルミ（1トン）", val: `$${Math.round(snap.aluminum.value).toLocaleString()}`, yoy: snap.aluminum.yoy },
      { label: "鉄鉱石（1トン）", val: `$${snap.iron_ore.value.toFixed(1)}`, yoy: snap.iron_ore.yoy },
    ];
    $("#overview-tickers").innerHTML = tickers
      .map(
        (t) => `
        <div class="ticker-item">
          <div class="ticker-label">${t.label}</div>
          <div class="ticker-val num">${t.val}</div>
          <div class="ticker-yoy num ${t.yoy >= 0 ? "pos" : "neg"}">前年比 ${fmtSigned(t.yoy, 1)}</div>
        </div>`
      )
      .join("");

    const memoLines = [
      `いま海外からの仕入れ（輸入物価）は去年より${fmtSigned(snap.ipi.yoy, 1)}と高く、とくに原油（${fmtSigned(snap.crude.yoy, 1)}）・銅（${fmtSigned(snap.copper.yoy, 1)}）を多く使う分野（非鉄 ${fmtSigned(DATA.sectors[0].yoy, 1)}・化学 ${fmtSigned(DATA.sectors[1].yoy, 1)}・プラ ${fmtSigned(DATA.sectors[2].yoy, 1)}）が強く上がっています。`,
      `材料の値段が部品や製品に届くには時間差があります。たとえば鋼板から自動車部品まで半年、部品から完成車まではさらに約1年かかるため、「材料が落ち着いたのに部品が上がる」ズレが起きます。`,
      `鉄鋼の大手は値上げがほぼ進んだ一方、電子部品（−30）・金属製品（−27）・輸送用機械（−25）は材料高をまだ飲み込み中のため、今後の価格交渉が続きやすい状況です。`,
    ];
    $("#overview-memo").innerHTML = memoLines.map((l) => `<li>${l}</li>`).join("");
    $("#copy-overview-btn").addEventListener("click", () => {
      copyText(`【製造業の物価メモ｜${DATA.meta.updated_month}時点】\n・${memoLines.join("\n・")}`);
    });
  }

  /* ② Sector Explorer */
  function buildLineSvg(dates, actual, pred) {
    const W = 820, H = 265;
    const P = { l: 48, r: 18, t: 22, b: 34 };
    const cw = W - P.l - P.r;
    const ch = H - P.t - P.b;
    const vals = [...actual, ...pred].filter((v) => v !== null && v !== undefined);
    const minV = Math.floor(Math.min(...vals, -5) / 5) * 5;
    const maxV = Math.ceil(Math.max(...vals, 10) / 5) * 5;
    const n = dates.length;
    const xS = (i) => P.l + (i / Math.max(1, n - 1)) * cw;
    const yS = (v) => P.t + ch * (1 - (v - minV) / Math.max(1, maxV - minV));
    const oosIdx = dates.findIndex((d) => d >= "2021-01");

    let svg = `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="実際の値動きと4つの手がかりによる予想の比較グラフ">`;
    if (oosIdx >= 0) {
      svg += `<rect x="${xS(oosIdx)}" y="${P.t}" width="${W - P.r - xS(oosIdx)}" height="${ch}" fill="#eff6ff" opacity="0.8"/>`;
      svg += `<text x="${xS(oosIdx) + 8}" y="${P.t + 16}" font-size="11.5" font-weight="700" fill="#1d4ed8">答え合わせ期間（2021年〜・本番テスト）</text>`;
    }
    const steps = 4;
    for (let i = 0; i <= steps; i++) {
      const v = minV + ((maxV - minV) * i) / steps;
      const y = yS(v);
      svg += `<line x1="${P.l}" y1="${y}" x2="${W - P.r}" y2="${y}" stroke="#e7e5e0" stroke-dasharray="${v === 0 ? "" : "3 3"}"/>`;
      svg += `<text x="${P.l - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#78716c">${v > 0 ? "+" : ""}${Math.round(v)}%</text>`;
    }
    if (minV < 0 && maxV > 0) {
      svg += `<line x1="${P.l}" y1="${yS(0)}" x2="${W - P.r}" y2="${yS(0)}" stroke="#a8a29e" stroke-width="1.2"/>`;
    }
    const mkPath = (arr) =>
      arr
        .map((v, i) => (v === null || v === undefined ? "" : `${i === 0 ? "M" : "L"}${xS(i).toFixed(1)},${yS(v).toFixed(1)}`))
        .filter(Boolean)
        .join(" ");
    svg += `<path d="${mkPath(pred)}" fill="none" stroke="#c2410c" stroke-width="2.2" stroke-dasharray="6 4"/>`;
    svg += `<path d="${mkPath(actual)}" fill="none" stroke="#1d4ed8" stroke-width="2.6"/>`;

    const ticks = [0, Math.floor(n / 4), Math.floor(n / 2), Math.floor((3 * n) / 4), n - 1];
    ticks.forEach((i) => {
      svg += `<text x="${xS(i)}" y="${H - 10}" text-anchor="middle" font-size="11" fill="#78716c">${dates[i]}</text>`;
    });
    svg += `</svg>`;
    return svg;
  }

  function renderSectorDetail(key) {
    activeSectorKey = key;
    $$(".sector-pill").forEach((p) => p.classList.toggle("is-active", p.dataset.key === key));
    const s = DATA.sectors.find((x) => x.key === key);
    if (!s) return;

    const badgeCls = s.tier === "high" ? "badge-high" : s.tier === "mid" ? "badge-mid" : "badge-low";
    const subHtml =
      s.sub_items && s.sub_items.length
        ? `
        <div class="card">
          <h3 class="section-title">もっと細かく見ると…（${s.label}の代表品目）</h3>
          <p class="section-sub">同じ${s.label}でも、品目によって値札の動き方や当てはまり度が大きく変わります。</p>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>品目</th>
                  <th>グループ</th>
                  <th class="r">前年比</th>
                  <th class="r">当てはまり度</th>
                  <th class="r">平均のズレ</th>
                  <th class="r">値札が変わらない月</th>
                </tr>
              </thead>
              <tbody>
                ${s.sub_items
                  .map(
                    (it) => `
                  <tr>
                    <td><strong>${it.label}</strong></td>
                    <td style="color:var(--ink-muted);font-size:12.5px;">${it.group}</td>
                    <td class="r num">${fmtSigned(it.yoy, 1)}</td>
                    <td class="r num"><strong>${it.score}点</strong></td>
                    <td class="r num">±${it.mae.toFixed(1)}%</td>
                    <td class="r num">${it.sticky_pct !== null ? it.sticky_pct + "%" : "—"}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`
        : "";

    $("#sector-detail").innerHTML = `
      <div class="stack">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap;margin-bottom:14px;">
            <div>
              <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:4px;">
                <h2 style="margin:0;font-size:22px;font-weight:800;">${s.label}</h2>
                <span class="badge ${badgeCls}">${s.plain_badge}</span>
              </div>
              <div style="font-size:13px;color:var(--ink-muted);">代表例：${s.examples} ｜ タイプ：${s.plain_archetype} ｜ 届くめやす：${s.lag_note}</div>
            </div>
            <button type="button" class="btn btn-primary" id="copy-sector-btn">社内説明文をコピー</button>
          </div>

          <p style="font-size:14.5px;color:var(--ink);margin:0 0 16px;">${s.one_liner}</p>

          <div class="grid-4">
            <div class="kpi-box">
              <div class="kpi-label">いまの値段（去年と比べて）</div>
              <div class="kpi-val num ${s.yoy >= 0 ? "pos" : "neg"}">${fmtSigned(s.yoy, 1)}</div>
              <div class="kpi-note">${s.latest_date} 時点</div>
            </div>
            <div class="kpi-box">
              <div class="kpi-label">当てはまり度（4つの手がかり）</div>
              <div class="kpi-val num">${s.score_m3}点 <span style="font-size:13px;font-weight:500;color:var(--ink-muted);">/100</span></div>
              <div class="kpi-note">材料だけなら ${s.score_m1}点</div>
            </div>
            <div class="kpi-box">
              <div class="kpi-label">未来当てテストのズレ</div>
              <div class="kpi-val num">±${s.mae_m3.toFixed(1)}%</div>
              <div class="kpi-note">2021年以降の平均誤差</div>
            </div>
            <div class="kpi-box">
              <div class="kpi-label">値上げの進み具合（短観の差）</div>
              <div class="kpi-val num ${s.tankan_gap <= -20 ? "pos" : ""}">${s.tankan_gap}</div>
              <div class="kpi-note">売値${fmtSigned(s.tankan_out, 0, "")} − 仕入${fmtSigned(s.tankan_in, 0, "")}</div>
            </div>
          </div>

          <div style="margin-top:18px;">
            <div style="font-size:13px;font-weight:700;color:var(--ink-2);">この分野を見る「4つの手がかり」</div>
            <div class="signal-grid">
              ${s.signal_labels
                .map(
                  (lbl, i) => `
                <div class="signal-item">
                  <div class="signal-num">手がかり ${i + 1}</div>
                  <div class="signal-name">${lbl}</div>
                </div>`
                )
                .join("")}
            </div>
          </div>

          <div class="grid-2" style="margin-top:14px;">
            <div class="tip-box">
              <h4>営業・調達の見方</h4>
              <p>${s.sales_tip}</p>
            </div>
            <div class="tip-box">
              <h4>設計・開発の見方</h4>
              <p>${s.design_tip}</p>
            </div>
          </div>
        </div>

        <div class="card">
          <h3 class="section-title">過去の答え合わせ（2018〜2026年・前年比）</h3>
          <p class="section-sub">青い実線（ほんとうの値動き）を、オレンジの破線（4つの手がかりだけで予想した値）がどれくらい追いかけられたかを表しています。</p>
          <div class="chart-box">${buildLineSvg(s.dates, s.actual, s.pred)}</div>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#1d4ed8;"></span>実際の値札（去年比）</span>
            <span><span class="legend-dot" style="border-top:3px dashed #c2410c;height:0;"></span>4つの手がかりの予想</span>
          </div>
        </div>

        ${subHtml}
      </div>
    `;

    $("#copy-sector-btn").addEventListener("click", () => {
      const msg = [
        `【${s.label}の価格見通しメモ｜${s.latest_date}時点】`,
        `・いまの前年比：${fmtSigned(s.yoy, 1)}（当てはまり度 ${s.score_m3}点／ズレ ±${s.mae_m3.toFixed(1)}%）`,
        `・特徴：${s.one_liner}`,
        `・営業・調達：${s.sales_tip}`,
        `・設計・開発：${s.design_tip}`,
      ].join("\n");
      copyText(msg);
    });
  }

  function initSectors() {
    $("#sector-picker").innerHTML = DATA.sectors
      .map((s) => `<button type="button" class="sector-pill" data-key="${s.key}">${s.label}</button>`)
      .join("");
    $$(".sector-pill").forEach((b) => b.addEventListener("click", () => renderSectorDetail(b.dataset.key)));
    renderSectorDetail(activeSectorKey);
  }

  /* ③ Simulator */
  function calcSim(sim, h) {
    const baseYen = DATA.snapshot.usdjpy.value || 155;
    const fxPct = (simState.fx / baseYen) * 100.0;
    const fxCoef = h === 6 ? sim.fx_6 : sim.fx_12;
    const crCoef = h === 6 ? sim.crude_6 : sim.crude_12;
    const cuCoef = h === 6 ? sim.copper_6 : sim.copper_12;
    const stCoef = h === 6 ? sim.steel_6 : sim.steel_12;
    return fxPct * fxCoef + simState.crude * crCoef + simState.copper * cuCoef + simState.steel * stCoef;
  }

  function renderSimResults() {
    const baseYen = DATA.snapshot.usdjpy.value || 155;
    const fxPct = (simState.fx / baseYen) * 100.0;
    // Import price total (empirical FX ~0.74 immediate + crude/copper weights ~0.32/0.06)
    const ipiHit = fxPct * 0.74 + simState.crude * 0.30 + simState.copper * 0.06 + simState.steel * 0.04;

    const rows = [
      { label: "輸入物価（海外仕入）", val: ipiHit, note: "すぐ反映" },
      ...DATA.sectors.map((s) => ({ label: s.label, val: calcSim(s.sim, simHorizon), note: s.lag_note })),
    ];

    const maxAbs = 15;
    $("#sim-results").innerHTML = rows
      .map((r) => {
        const clamped = Math.max(-maxAbs, Math.min(maxAbs, r.val));
        const widthPct = (Math.abs(clamped) / maxAbs) * 50;
        const leftPct = clamped >= 0 ? 50 : 50 - widthPct;
        const col = r.val > 0.2 ? "var(--warn)" : r.val < -0.2 ? "var(--good)" : "#a8a29e";
        return `
          <div class="sim-bar-row">
            <div style="font-size:13px;font-weight:700;">${r.label}</div>
            <div class="sim-track">
              <div class="sim-zero"></div>
              <div class="sim-fill" style="left:${leftPct.toFixed(1)}%;width:${widthPct.toFixed(1)}%;background:${col};"></div>
            </div>
            <div class="num" style="text-align:right;font-weight:800;font-size:13.5px;color:${col};">${fmtSigned(r.val, 1)}</div>
          </div>`;
      })
      .join("");

    const allZero = simState.fx === 0 && simState.crude === 0 && simState.copper === 0 && simState.steel === 0;
    if (allZero) {
      $("#sim-summary").textContent = "左のボタンやスライダーを動かすと、海外仕入れと各製造業への影響のめやすがここに表示されます。";
    } else {
      const biggest = [...rows.slice(1)].sort((a, b) => Math.abs(b.val) - Math.abs(a.val))[0];
      $("#sim-summary").textContent =
        `この前提だと、${simHorizon === 6 ? "半年後" : "1年後"}にいちばん影響が大きいのは「${biggest.label}」（${fmtSigned(biggest.val, 1)}のめやす）です。これは過去の平均的な反応をもとにした試算なので、実際の値上げ交渉では時間差や値引き余地もあわせて確認してください。`;
    }
  }

  function initSimulator() {
    $("#sim-sliders").innerHTML = SLIDERS.map(
      (sl) => `
      <div class="slider-row">
        <div class="slider-head">
          <div><span class="slider-label">${sl.label}</span><span class="slider-hint">${sl.hint}</span></div>
          <span class="slider-val num" id="sl-val-${sl.key}">0${sl.unit}</span>
        </div>
        <input type="range" id="sl-${sl.key}" min="${sl.min}" max="${sl.max}" step="${sl.step}" value="0" />
      </div>`
    ).join("");

    const syncSliders = () => {
      SLIDERS.forEach((sl) => {
        $("#" + `sl-${sl.key}`).value = simState[sl.key];
        $("#" + `sl-val-${sl.key}`).textContent = fmtSigned(simState[sl.key], 0, sl.unit);
      });
      renderSimResults();
    };

    SLIDERS.forEach((sl) => {
      $("#" + `sl-${sl.key}`).addEventListener("input", (e) => {
        simState[sl.key] = Number(e.target.value);
        $("#" + `sl-val-${sl.key}`).textContent = fmtSigned(simState[sl.key], 0, sl.unit);
        renderSimResults();
      });
    });

    const PRESETS = {
      yen_weak: { fx: 10, crude: 0, copper: 0, steel: 0 },
      oil_up: { fx: 0, crude: 20, copper: 0, steel: 0 },
      metal_up: { fx: 0, crude: 0, copper: 20, steel: 20 },
      relief: { fx: -10, crude: -15, copper: 0, steel: 0 },
      reset: { fx: 0, crude: 0, copper: 0, steel: 0 },
    };
    $$("[data-preset]").forEach((btn) =>
      btn.addEventListener("click", () => {
        Object.assign(simState, PRESETS[btn.dataset.preset]);
        syncSliders();
      })
    );

    $$("[data-horizon]").forEach((btn) =>
      btn.addEventListener("click", () => {
        simHorizon = Number(btn.dataset.horizon);
        $$("[data-horizon]").forEach((b) => b.classList.toggle("btn-primary", Number(b.dataset.horizon) === simHorizon));
        renderSimResults();
      })
    );

    renderSimResults();
  }

  /* ④ Timing & Habits */
  function initTiming() {
    $("#lag-list").innerHTML = DATA.lags
      .map((l) => {
        const pct = (l.months / 12) * 100;
        return `
          <div class="lag-row">
            <div>
              <div style="font-size:13.5px;font-weight:700;">${l.from} → ${l.to}</div>
              <div style="font-size:12px;color:var(--ink-muted);">${l.note}</div>
            </div>
            <div class="lag-track"><div class="lag-fill" style="width:${pct.toFixed(1)}%;"></div></div>
            <div class="num" style="text-align:right;font-weight:800;font-size:14px;">約${l.months}か月</div>
          </div>`;
      })
      .join("");

    // Calendar table
    const head = `<thead><tr><th>品目</th><th class="r">変わらない月</th>${Array.from({ length: 12 }, (_, i) => `<th style="text-align:center;">${i + 1}月</th>`).join("")}</tr></thead>`;
    const body = DATA.calendar
      .map((c) => {
        const cells = c.months
          .map((v, i) => {
            const isQ = i === 0 || i === 3 || i === 6 || i === 9;
            const alpha = Math.max(0.08, Math.min(0.92, v / 100));
            const bg = `rgba(29, 78, 216, ${alpha.toFixed(2)})`;
            const fg = v >= 58 ? "#ffffff" : "#1c1917";
            return `<td style="padding:3px;"><div class="cal-cell num ${isQ ? "cal-q" : ""}" style="background:${bg};color:${fg};">${v}%</div></td>`;
          })
          .join("");
        return `<tr><td style="white-space:nowrap;"><strong>${c.label}</strong></td><td class="r num">${c.sticky_pct}%</td>${cells}</tr>`;
      })
      .join("");
    $("#calendar-table").innerHTML = `${head}<tbody>${body}</tbody>`;

    // Bargaining ladder
    $("#ladder-list").innerHTML = DATA.tankan_ladder
      .map((r) => {
        const pct = Math.min(100, (Math.abs(r.gap) / 35) * 100);
        const col = r.gap > -10 ? "var(--good)" : r.gap > -22 ? "var(--accent)" : "var(--warn)";
        const oldNote = r.old !== null ? `（2005〜19平均 ${r.old}）` : "";
        return `
          <div class="ladder-row">
            <div>
              <div style="font-size:13.5px;font-weight:700;">${r.label}</div>
              <div style="font-size:11px;color:var(--ink-muted);">${r.group}${oldNote}</div>
            </div>
            <div class="ladder-track"><div class="ladder-fill" style="width:${pct.toFixed(1)}%;background:${col};"></div></div>
            <div class="num" style="text-align:right;font-weight:800;color:${col};">${r.gap}</div>
          </div>`;
      })
      .join("");
  }

  /* ⑤ Limits & Honest Scorecard */
  function initLimits() {
    $("#regime-cards").innerHTML = DATA.regimes
      .map(
        (r, i) => `
        <div class="kpi-box" style="${i === 2 ? "background:var(--accent-soft);" : ""}">
          <div style="font-size:12px;font-weight:700;color:${i === 2 ? "var(--accent)" : "var(--ink-muted)"};">${r.label}</div>
          <div class="kpi-val num" style="margin-top:6px;">${r.pass_12m_pct}% <span style="font-size:12px;font-weight:500;color:var(--ink-muted);">が1年後に届く</span></div>
          <div class="kpi-note" style="margin-top:4px;">土台の上がり方：年 ${fmtSigned(r.base_pct, 1)}</div>
          <p style="font-size:12.5px;color:var(--ink-2);margin:8px 0 0;">${r.note}</p>
        </div>`
      )
      .join("");

    $("#four-vs-many").innerHTML = `
      <table>
        <thead>
          <tr>
            <th>業種</th>
            <th class="r">材料だけ（ズレ）</th>
            <th class="r">4つの手がかり（ズレ）</th>
            <th class="r">全部盛り10指標以上（ズレ）</th>
            <th>結論</th>
          </tr>
        </thead>
        <tbody>
          ${DATA.sectors
            .map(
              (s) => `
            <tr>
              <td><strong>${s.label}</strong></td>
              <td class="r num">±${s.mae_m1.toFixed(1)}%</td>
              <td class="r num"><strong>±${s.mae_m3.toFixed(1)}%</strong></td>
              <td class="r num">±${s.mae_m4.toFixed(1)}%</td>
              <td style="font-size:12.5px;color:var(--ink-2);">${s.m3_beats_m4 ? "4つの方が高精度！" : "ほぼ互角（4つがシンプル）"}</td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    `;

    $("#limit-list").innerHTML = DATA.hard_limits
      .map(
        (h) => `
        <div class="tip-box">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;">
            <h4>${h.label}</h4>
            <span class="num" style="font-size:12px;font-weight:700;color:var(--warn);">当てはまり度 ${h.score}点${h.sticky !== null ? ` ／ 不変月 ${h.sticky}%` : ""}</span>
          </div>
          <p>${h.reason}</p>
        </div>`
      )
      .join("");
  }

  async function boot() {
    if (window.__APP_DATA__) {
      DATA = window.__APP_DATA__;
    } else {
      const res = await fetch("data/app_data.json");
      DATA = await res.json();
    }
    initHeaderAndDrawer();
    renderOverview();
    initSectors();
    initSimulator();
    initTiming();
    initLimits();
  }

  boot().catch((err) => {
    console.error(err);
    document.querySelector("main").innerHTML = `<div class="card"><h2>データの読み込みに失敗しました</h2><p>ローカルで開く場合は <code>python -m http.server</code> など経由で開くか、スタンドアロン版HTMLをご利用ください。</p></div>`;
  });
})();

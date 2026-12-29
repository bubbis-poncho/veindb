(() => {
  const themeButtons = document.querySelectorAll(".theme-picker button");
  const cover = document.querySelector(".atlas .painting");
  const seal = document.querySelector(".seal");
  const icon = document.querySelector('link[rel="icon"]');

  function showTheme(theme) {
    document.documentElement.dataset.theme = theme;
    themeButtons.forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.mode === theme));
    });
    const blood = theme === "blood";
    cover.src = blood ? "blood.webp" : "star-chart.webp";
    seal.src = blood ? "badge-blood.webp" : "badge.webp";
    icon.href = blood ? "favicon-blood.svg" : "favicon.svg";
    document.querySelector('meta[name="theme-color"]').content =
      getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  }

  showTheme(document.documentElement.dataset.theme);
  themeButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const theme = button.dataset.mode;
      showTheme(theme);
      try {
        localStorage.setItem("veindb.theme", theme);
      } catch {
        // The current page still works when storage is disabled.
      }
      const url = new URL(location.href);
      if (url.protocol === "https:" || url.protocol === "http:") {
        url.searchParams.set("theme", theme);
        history.replaceState(history.state, "", url);
      }
    });
  });


  // 1. Hero command tabs
  const HERO_COMMANDS = {
    terminal: `git clone https://github.com/bubbis-poncho/veindb.git && cd veindb
blood pkg fetch && scripts/check
./vein-pilot demo "$(mktemp -d)/sample"`,
    agent: `Set up Blood from https://github.com/anomalyco/blood and VeinDB from https://github.com/bubbis-poncho/veindb, read skills/veindb/SKILL.md, and build a local app with hybrid search and copy-on-write database branches.`,
    python: `blood --frozen build vein_abi --release --emit cdylib -o ./libvein.so
python3 -B bindings/smoke.py ./libvein.so "$(mktemp -d)/catalog"`,
  };

  let activeCmdKey = "terminal";
  const cmdDisplay = document.getElementById("cmd-display");
  const copyHeroBtn = document.getElementById("copy-hero-cmd");

  const menu = document.querySelector(".menu");
  const navigation = document.getElementById("navigation");

  function setMenu(open) {
    menu.setAttribute("aria-expanded", String(open));
    navigation.classList.toggle("open", open);
  }

  menu.addEventListener("click", () => setMenu(!navigation.classList.contains("open")));
  document.addEventListener("click", (event) => {
    if (!menu.contains(event.target)) setMenu(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && navigation.classList.contains("open")) {
      setMenu(false);
      menu.focus();
    }
  });

  function setupTabs(selector, target, onChange) {
    const tabs = Array.from(document.querySelectorAll(selector));
    const panel = document.querySelector(target);
    panel.id ||= target.slice(1);
    panel.setAttribute("role", "tabpanel");
    panel.tabIndex = 0;

    function select(tab) {
      tabs.forEach((item) => {
        item.classList.toggle("active", item === tab);
        item.tabIndex = item === tab ? 0 : -1;
        item.setAttribute("aria-selected", String(item === tab));
      });
      panel.setAttribute("aria-labelledby", tab.id);
    }

    tabs.forEach((tab, index) => {
      tab.id = panel.id + "-tab-" + index;
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-controls", panel.id);
      tab.addEventListener("click", () => {
        select(tab);
        onChange(tab);
        panel.scrollLeft = 0;
      });
      tab.addEventListener("keydown", (event) => {
        const offsets = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: tabs.length - 1 };
        if (!Object.hasOwn(offsets, event.key)) return;
        event.preventDefault();
        const next = tabs[(offsets[event.key] + tabs.length) % tabs.length];
        next.focus();
        next.click();
      });
    });
    select(tabs[0]);
  }

  setupTabs(".cmd-tab", ".command-body", (tab) => {
    activeCmdKey = tab.dataset.cmdTab;
    cmdDisplay.textContent = HERO_COMMANDS[activeCmdKey];
  });

  async function copyWithFeedback(btn, text) {
    clearTimeout(btn.resetTimer);
    try {
      await navigator.clipboard.writeText(text);
      btn.textContent = "Copied!";
    } catch {
      const source = btn === copyHeroBtn ? cmdDisplay : codeBlock;
      const range = document.createRange();
      range.selectNodeContents(source);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      btn.textContent = "Selected";
    }
    btn.resetTimer = setTimeout(() => { btn.textContent = "Copy"; }, 1600);
  }


  copyHeroBtn.addEventListener("click", () => copyWithFeedback(copyHeroBtn, HERO_COMMANDS[activeCmdKey]));

  // 2. Interactive Model Code Switcher
  const MODEL_SNIPPETS = {
    hybrid: {
      caption: "JOIN, BM25, vector similarity and graph distance in a single snapshot",
      code: `let sql = vein.HybridSql.prepare(r#"
    SELECT d.id, a.name, hybrid_score(d) AS score
    FROM Doc d
    JOIN Author a ON d.author = a.id
    WHERE d.price >= 10
      AND text_match(d.text, 'energy')
      AND vector_similarity(d.vec, $v) > 0.8
      AND graph_distance(a, $root) <= 2
    ORDER BY score DESC
    LIMIT 10
"#)?

let args = vein.HybridArgs { values: Map.new(), label: "Wrote", direction: .In }
args.values.insert("v", .Vector([1.0, 0.0]))
args.values.insert("root", .Scalar(.UInt(1)))

let ranked = db.hybrid_sql(index, sql, args, vein.QueryBudget {})?`,
    },
    branches: {
      caption: "Git-style copy-on-write writable branches + bitemporal SQL (valid time × transaction time)",
      code: `// Snapshot current state in ~0.18 ms
db.name_snapshot("q1_close")?

// Fork a copy-on-write branch to preview migrations or bulk edits safely
db.branch("pricing_experiment", "q1_close")?
db.edit_branch("pricing_experiment", proposed_changes)?

// Inspect exact vertex/edge delta, then merge or discard
let delta = db.diff("pricing_experiment")?
db.merge("pricing_experiment")?

// Query what was valid at timestamp 12 AS OF the earlier snapshot
let past = db.read(
    "SELECT price FROM Doc VALID AT ? USING (start, end) AS OF q1_close",
    [.Int(12)], vein.QueryBudget {},
)?`,
    },
    graph: {
      caption: "Bounded live adjacency (0.189 ms) · reusable walk_buffer (12.74 µs) · Cypher MATCH up to 64 hops",
      code: `// Live graph traversal with automatic bounded page cache
let blast = db.walk([2], "Imports", .In, 3, 100)?

// Zero-allocation reusable projected traversal (12.74 us / 128 walks)
let proj = db.project("Imports", .In)?
let scratch = vein.Scratch.new()
let visits = Vec.filled<vein.Visit>(100, vein.Visit { id: 0, depth: 0 })
let out = proj.walk_buffer(mut scratch, [0, 1], 3, mut visits.slice_mut(0, 100))?

// Or Cypher-style MATCH with variable-length paths
let rows = db.read(
    "MATCH (a:Service)-[:DependsOn*1..4]->(b:Package) RETURN a.name, b.name LIMIT 20",
    [], vein.QueryBudget {},
)?`,
    },
    reactive: {
      caption: "Incremental grouped subscriptions & columnar rollups without rescanning the collection",
      code: `// Subscribe to filtered grouped aggregates
let sub = db.subscribe_bound(
    "SUBSCRIBE SELECT team, SUM(risk) FROM Service WHERE risk >= ? GROUP BY team",
    [.UInt(10)],
)?

// Commit changes...
db.commit(patch_batch)?

// Poll ONLY the incremental diff since the last revision
let events = db.poll(mut sub, 16)?
let total = sub.total("payments") // Option<vein.Aggregate { count, sum }>`,
    },
    effects: {
      caption: "Deterministic power-cut & EIO/ENOSPC simulation via Blood algebraic effects (zero mocks in engine)",
      code: `// Production engine simply declares: needs { std.sys.Fs }
// Fault suite wraps real Database calls in a deterministic simulated disk:
provide { WitnessDisk } {
    provide { std.sys.SimFs } {
        let db = vein.Database.create("/sim/store")?
        db.reserve_writes(65536)?
        db.commit(batch)?   // Seeded short write / EIO / power cut injected below kv
        db.close()?
    }
}
// 696 simulated power cuts verified -> 0 lost acknowledged commits`,
    },
    ffi: {
      caption: "1.61 MiB shared library (libvein.so) with C, C++17, Python, Go, and Rust bindings",
      code: `# Python (zero external dependencies, stdlib ctypes)
from bindings.vein import Store

db = Store("./libvein.so", "/tmp/vein-store")
db.create()

with db.connect() as w:
    w.begin()
    w.stage(vertices=[{"id": 1, "kind": "Item", "name": "alpha", "props": '{"val":42}'}], edges=[])
    w.commit()

    # Detached concurrent snapshot reader + 1.65 us/item query_many batches
    with w.snapshot() as r:
        print(r.query("SELECT val FROM Item WHERE id = ?", [1]))`,
    },
  };

  let activeCodeKey = "hybrid";
  const codeBlock = document.getElementById("code-block");
  const codeCaption = document.getElementById("code-caption");
  const copyModelBtn = document.getElementById("copy-model-code");

  function escHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function highlight(src) {
    const tokenRe = /\/\/[^\n]*|^[ \t]*#[^\n]*|r#"[\s\S]*?"#|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:let|mut|provide|from|import|with|as|SELECT|FROM|JOIN|ON|WHERE|AND|ORDER BY|DESC|LIMIT|AS OF|VALID AT|USING|SUBSCRIBE|GROUP BY|MATCH|RETURN)\b|\b\d+(?:\.\d+)?\b/gm;
    let out = "";
    let last = 0;
    for (const m of src.matchAll(tokenRe)) {
      const idx = m.index;
      if (idx > last) out += escHtml(src.slice(last, idx));
      const tok = m[0];
      let cls = "tok-kw";
      if (tok.startsWith("//") || tok.trimStart().startsWith("#")) cls = "tok-cm";
      else if (tok.startsWith('r#"') || tok.startsWith('"') || tok.startsWith("'")) cls = "tok-str";
      else if (/^\d/.test(tok)) cls = "tok-num";
      out += `<span class="${cls}">${escHtml(tok)}</span>`;
      last = idx + tok.length;
    }
    if (last < src.length) out += escHtml(src.slice(last));
    return out;
  }

  function renderCode(key) {
    activeCodeKey = key;
    const item = MODEL_SNIPPETS[key];
    codeCaption.textContent = item.caption;
    codeBlock.innerHTML = highlight(item.code);
  }

  setupTabs(".code-tab", ".code-pre", (tab) => renderCode(tab.dataset.code));
  copyModelBtn.addEventListener("click", () => copyWithFeedback(copyModelBtn, MODEL_SNIPPETS[activeCodeKey].code));
  renderCode("hybrid");

  // 3. Interactive Binary-Size Feature Composer (real measured V2 bytes)
  const MINIMAL_BYTES = 1449560;
  const STANDARD_BYTES = 1607000;
  const FULL_BYTES = 2020352;
  const TARGET_LIMIT = 20 * 1024 * 1024;

  const FEATURES = [
    { id: "sql", name: "SQL & Joins", desc: "Prepared SQL, joins, GROUP BY, windows, spill", delta: 76672 },
    { id: "graph", name: "Graph & Cypher", desc: "Live adjacency pages, CSR, MATCH up to 64 hops", delta: 51328 },
    { id: "history", name: "Branches & History", desc: "CoW branches, diff/merge, bitemporal AS OF", delta: 51968 },
    { id: "geospatial", name: "Spatial & Interval", desc: "2D R-tree, temporal intervals, bitmaps", delta: 37312 },
    { id: "reactive", name: "Reactive SUBSCRIBE", desc: "RowWatch & incremental grouped diffs", delta: 32768 },
    { id: "vector", name: "HNSW & Adaptive Vec", desc: "Exact, HNSW, int8 packed & auto-revert", delta: 27712 },
    { id: "full_text", name: "BM25 & Trigrams", desc: "Transactional postings & substring search", delta: 27456 },
    { id: "columnar", name: "Columnar Analytics", desc: "Batched typed scans, zone maps & cache", delta: 6400 },
  ];

  const selected = new Set();
  const togglesEl = document.getElementById("feature-toggles");
  const sizeMibEl = document.getElementById("size-mib");
  const sizeExactEl = document.getElementById("size-exact");
  const sizeBarEl = document.getElementById("size-bar");
  const sizePresetEl = document.getElementById("size-preset-badge");

  function renderComposer() {
    togglesEl.innerHTML = "";
    FEATURES.forEach((f) => {
      const checked = selected.has(f.id);
      const label = document.createElement("label");
      label.className = "feat-toggle" + (checked ? " selected" : "");
      label.innerHTML = `
        <input type="checkbox" ${checked ? "checked" : ""} data-feat="${f.id}" />
        <div style="flex:1">
          <span class="feat-name">${f.name}</span>
          <span class="feat-desc">${f.desc}</span>
        </div>
        <span class="feat-delta">+${(f.delta / 1024).toFixed(1)} KiB</span>
      `;
      label.querySelector("input").addEventListener("change", (e) => {
        if (e.target.checked) selected.add(f.id);
        else selected.delete(f.id);
        renderComposer();
        togglesEl.querySelector(`[data-feat="${f.id}"]`).focus({ preventScroll: true });
      });
      togglesEl.appendChild(label);
    });

    let bytes = MINIMAL_BYTES;
    let badge = "Custom Selection";
    let exactNote = "estimated from measured deltas";

    if (selected.size === 0) {
      bytes = MINIMAL_BYTES;
      badge = "Minimal Core";
      exactNote = "exact measured V2 binary";
    } else if (selected.size === 1) {
      const only = FEATURES.find((f) => selected.has(f.id));
      bytes = MINIMAL_BYTES + only.delta;
      badge = `Minimal + ${only.name}`;
      exactNote = "exact measured single-feature binary";
    } else if (selected.size === 2 && selected.has("sql") && selected.has("graph")) {
      bytes = STANDARD_BYTES;
      badge = "Standard Profile";
      exactNote = "exact measured V2 binary";
    } else if (selected.size === FEATURES.length) {
      bytes = FULL_BYTES;
      badge = "Full Multi-Model";
      exactNote = "exact measured V2 binary (all 8 models)";
    } else {
      const sumDelta = FEATURES.filter((f) => selected.has(f.id)).reduce((a, f) => a + f.delta, 0);
      // Reflect measured overlap scaling between individual deltas and full binary
      const scale = (FULL_BYTES - MINIMAL_BYTES) / FEATURES.reduce((a, f) => a + f.delta, 0);
      bytes = Math.round(MINIMAL_BYTES + sumDelta * Math.min(1, scale * 0.92 + 0.08));
    }

    const mib = (bytes / (1024 * 1024)).toFixed(2);
    sizeMibEl.textContent = mib;
    sizeExactEl.textContent = `${bytes.toLocaleString()} bytes (${exactNote})`;
    sizePresetEl.textContent = badge;
    sizeBarEl.style.width = `${Math.max(6, (bytes / TARGET_LIMIT) * 100).toFixed(1)}%`;
  }

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      selected.clear();
      if (btn.dataset.preset === "standard") {
        selected.add("sql");
        selected.add("graph");
      } else if (btn.dataset.preset === "full") {
        FEATURES.forEach((f) => selected.add(f.id));
      }
      renderComposer();
    });
  });
  renderComposer();

  // 4. Honest Benchmark Charts
  const BENCHMARKS = {
    reads: {
      note: "1,024 rows, warm host file cache, validated checksums, median of 3 trials. Caveat: unmapped explicit VeinDB reads take ~10.4 µs; sub-µs latency uses open_mapped().",
      rows: [
        { name: "VeinDB mapped EV03 field (Blood)", val: 0.158, label: "0.158 µs", vein: true },
        { name: "VeinDB mapped prepared SQL (Blood)", val: 0.491, label: "0.491 µs", vein: true },
        { name: "VeinDB Python ABI query_many", val: 1.653, label: "1.653 µs", vein: true },
        { name: "SQLite 3.45.1 (Python, FULL sync)", val: 6.794, label: "6.794 µs", vein: false },
        { name: "Kuzu 0.11.3 (Python)", val: 159.4, label: "159.4 µs", vein: false },
        { name: "DuckDB 2.0.1 (Python)", val: 208.66, label: "208.7 µs", vein: false },
      ],
      logScale: true,
    },
    graph: {
      note: "128 two-root depth-3 reverse walks over 4,096 vertices and 12,288 edges (8,233 verified visits). Incremental refresh over 16 durable commits took 0.335 ms vs 19.234 ms full rebuild (57×).",
      rows: [
        { name: "VeinDB projected walk_buffer", val: 0.01274, label: "12.74 µs", vein: true },
        { name: "VeinDB projected walk_into", val: 0.01479, label: "14.79 µs", vein: true },
        { name: "VeinDB live warm walks (V2)", val: 0.189, label: "0.189 ms", vein: true },
        { name: "VeinDB live cold first pass (V2)", val: 1.76, label: "1.760 ms", vein: true },
        { name: "VeinDB live walks (V1 baseline)", val: 54.857, label: "54.86 ms", vein: false },
      ],
      logScale: true,
    },
    writes: {
      note: "2,000 individually synchronized single-writer transactions (no group commit), strace-verified WAL sync before ack + SIGKILL recovery. Plain unprepared VeinDB uses full fsync (2,405/s); reserve_writes() uses fdatasync on Linux (5,127/s).",
      rows: [
        { name: "VeinDB prepared WAL (fdatasync)", val: 5127, label: "5,127 /s", vein: true },
        { name: "SQLite 3.45.1 (WAL + FULL sync)", val: 4948, label: "4,948 /s", vein: false },
        { name: "VeinDB unprepared WAL (fsync)", val: 2405, label: "2,405 /s", vein: true },
        { name: "Kuzu 0.11.3 (256 MiB pool)", val: 1006, label: "1,006 /s", vein: false },
        { name: "DuckDB 2.0.1 (1 thread)", val: 911, label: "911 /s", vein: false },
      ],
      logScale: false,
    },
  };

  const benchBarsEl = document.getElementById("bench-bars");
  const benchNoteEl = document.getElementById("bench-note");

  function renderBench(key) {
    const b = BENCHMARKS[key];
    benchBarsEl.innerHTML = "";
    const maxVal = Math.max(...b.rows.map((r) => r.val));
    const minVal = Math.min(...b.rows.map((r) => r.val));

    b.rows.forEach((r) => {
      let pct;
      if (b.logScale) {
        const lo = Math.log10(minVal * 0.5);
        const hi = Math.log10(maxVal * 1.15);
        pct = ((Math.log10(r.val) - lo) / (hi - lo)) * 100;
      } else {
        pct = (r.val / maxVal) * 100;
      }
      const row = document.createElement("div");
      row.className = "bench-row";
      row.innerHTML = `
        <div class="bench-name">${r.name}</div>
        <div class="bench-track"><div class="bench-fill ${r.vein ? "vein" : ""}" style="width:${Math.max(4, Math.min(100, pct)).toFixed(1)}%"></div></div>
        <div class="bench-val ${r.vein ? "vein" : ""}">${r.label}</div>
      `;
      benchBarsEl.appendChild(row);
    });
    document.getElementById("bench-scale").textContent = b.logScale
      ? "Latency · log scale · lower is better"
      : "Updates per second · linear scale · higher is better";
    benchNoteEl.textContent = b.note;
  }

  setupTabs(".bench-tab", ".bench-panel", (tab) => renderBench(tab.dataset.bench));
  renderBench("reads");
})();

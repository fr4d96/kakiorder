// iPhone 17 frame behaviour (see iphone-17.html). Dev tooling only.
const params = new URLSearchParams(location.search);
const frame = document.getElementById("app");
const addr = document.getElementById("addr");
const themeBtn = document.getElementById("theme");
const root = document.documentElement;

// Only same-origin paths: this page must never frame another site.
const wanted = params.get("src") || addr.value;
const start = /^\/(?![\/\\])/.test(wanted) ? wanted : "/";
addr.value = start;
frame.src = start;
// Keep the address field in step with in-app navigation.
frame.addEventListener("load", () => {
  try {
    const l = frame.contentWindow.location;
    addr.value = l.pathname + l.search + l.hash;
  } catch {}
  installInsetShim();
});

// ---- Safe-area inset simulation ----------------------------------
// Desktop browsers resolve env(safe-area-inset-*) to 0 and env() can't
// be redefined, so in "simulated" mode every same-origin CSS rule that
// uses it is cloned into one unlayered override sheet with the iPhone
// 17 portrait values substituted. Unlayered beats Tailwind's @layer
// utilities, and the clone keeps its @media/@supports wrappers.
const INSETS = { top: 62, bottom: 34, left: 0, right: 0 };
const ENV_RE =
  /env\(\s*safe-area-inset-(top|bottom|left|right)\s*(?:,[^)]*)?\)/g;
const SHIM_ID = "__safe-area-shim";
const insetsBtn = document.getElementById("insets");

function shimText(doc) {
  const out = [];
  const walk = (rules, wrappers) => {
    for (const rule of rules) {
      const text = rule.cssText;
      if (!text.includes("safe-area-inset")) continue;
      // The rules belong to the iframe's realm, so `instanceof` against
      // this window's CSSStyleRule is always false: match by name.
      const kind = rule.constructor.name;
      if (kind === "CSSStyleRule") {
        let css = text.replace(ENV_RE, (_, side) => INSETS[side] + "px");
        for (const w of [...wrappers].reverse())
          css = w + "{" + css + "}";
        out.push(css);
      } else if (kind === "CSSMediaRule") {
        walk(rule.cssRules, [
          ...wrappers,
          "@media " + rule.conditionText,
        ]);
      } else if (kind === "CSSSupportsRule") {
        walk(rule.cssRules, [
          ...wrappers,
          "@supports " + rule.conditionText,
        ]);
      } else if (rule.cssRules) {
        // @layer blocks and the like: unwrap, so the clone is unlayered.
        walk(rule.cssRules, wrappers);
      }
    }
  };
  for (const sheet of doc.styleSheets) {
    if (sheet.ownerNode && sheet.ownerNode.id === SHIM_ID) continue;
    try {
      walk(sheet.cssRules, []);
    } catch {
      // Cross-origin sheet (web fonts): nothing of ours in it.
    }
  }
  return out.join("\n");
}

function refreshShim() {
  let doc;
  try {
    doc = frame.contentDocument;
  } catch {
    return;
  }
  if (!doc || !doc.head) return;
  let el = doc.getElementById(SHIM_ID);
  if (root.dataset.insets !== "sim") {
    el?.remove();
    return;
  }
  if (!el) {
    el = doc.createElement("style");
    el.id = SHIM_ID;
  }
  el.textContent = shimText(doc);
  doc.head.appendChild(el); // (re)append so it stays last
}

let observer;
function installInsetShim() {
  observer?.disconnect();
  let doc;
  try {
    doc = frame.contentDocument;
  } catch {
    return;
  }
  if (!doc) return;
  refreshShim();
  // Client-side navigations stream in new CSS chunks: re-shim on any
  // stylesheet that is added or finishes loading.
  let queued = false;
  const queue = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      refreshShim();
    });
  };
  observer = new MutationObserver((records) => {
    for (const r of records)
      for (const n of r.addedNodes)
        if (n.id !== SHIM_ID && /^(STYLE|LINK)$/.test(n.nodeName)) {
          n.addEventListener?.("load", queue);
          queue();
        }
  });
  observer.observe(doc.head, { childList: true });
}

function setInsets(mode) {
  root.dataset.insets = mode;
  insetsBtn.textContent =
    mode === "sim" ? "Insets: simulated" : "Insets: reserved";
  insetsBtn.setAttribute("aria-pressed", String(mode === "sim"));
  refreshShim();
}
setInsets(params.get("insets") === "reserved" ? "reserved" : "sim");
insetsBtn.addEventListener("click", () =>
  setInsets(root.dataset.insets === "sim" ? "reserved" : "sim"),
);

function setAppTheme(t) {
  root.dataset.appTheme = t;
  themeBtn.textContent = t === "light" ? "Light app" : "Dark app";
  themeBtn.setAttribute("aria-pressed", String(t === "dark"));
}
setAppTheme(params.get("theme") === "dark" ? "dark" : "light");
themeBtn.addEventListener("click", () =>
  setAppTheme(root.dataset.appTheme === "light" ? "dark" : "light"),
);

document.getElementById("bar").addEventListener("submit", (e) => {
  e.preventDefault();
  const next = addr.value.trim();
  frame.src = /^\/(?![\/\\])/.test(next) ? next : "/";
});
document.getElementById("reload").addEventListener("click", () => {
  frame.src = frame.src;
});

// iOS status-bar clock: h:mm, no AM/PM.
function tick() {
  const d = new Date();
  document.getElementById("clock").textContent =
    ((d.getHours() + 11) % 12) +
    1 +
    ":" +
    String(d.getMinutes()).padStart(2, "0");
}
tick();
setInterval(tick, 15000);

// Scale the real-size phone down to fit the pane, never up.
const scaler = document.getElementById("scaler");
const stage = document.getElementById("stage");
function fit() {
  const r = stage.getBoundingClientRect();
  const s = Math.min(1, (r.height - 24) / 918, (r.width - 32) / 446);
  scaler.style.setProperty("--scale", String(Math.max(0.3, s)));
}
new ResizeObserver(fit).observe(stage);
fit();


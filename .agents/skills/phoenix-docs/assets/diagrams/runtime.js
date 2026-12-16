// Shared runtime for docs diagrams. diagrams.mjs inlines this file into each
// diagram when it builds.
//
// A diagram calls Diagram.start({ duration, build }). build({ svg, width, height,
// layout }) draws the static shapes and returns update(t): a pure function of the
// time t in seconds, from 0 to duration. The runtime plays it in a loop, holds the
// last frame, pauses it off screen, and exposes window.__seek(ms) so stills match
// what readers see. With reduced motion, it shows the last frame and does not play.
//
// Query parameters: ?theme=light|dark and ?layout=wide|narrow. The docs <Diagram>
// component sets both. Without them, the page follows the system theme and its
// own width.
(() => {
  const params = new URLSearchParams(location.search);
  const root = document.documentElement;
  const theme =
    params.get("theme") ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const layout = params.get("layout") ?? (innerWidth < 480 ? "narrow" : "wide");
  root.dataset.theme = theme;
  root.dataset.layout = layout;

  const SVG_NS = "http://www.w3.org/2000/svg";

  /** Creates an SVG element. A `text` attribute becomes its text content. */
  const el = (tag, attrs = {}, parent = null) => {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [name, value] of Object.entries(attrs)) {
      if (value == null) continue;
      if (name === "text") node.textContent = value;
      else node.setAttribute(name, String(value));
    }
    if (parent) parent.appendChild(node);
    return node;
  };

  const clamp = (value, low = 0, high = 1) => Math.min(high, Math.max(low, value));
  /** Progress from 0 to 1 while t moves from start to end. */
  const seg = (t, start, end) => clamp((t - start) / (end - start));
  const ease = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
  const lerp = (from, to, p) => from + (to - from) * p;

  /** The "evaluated" marker: a solid diamond in ink, hidden until shown. A marker, not a pass or fail. */
  const marker = ({ cx, cy, size, parent }) =>
    el("path", { class: "marker", d: `M${cx} ${cy - size} L${cx + size} ${cy} L${cx} ${cy + size} L${cx - size} ${cy} Z`, opacity: 0 }, parent);

  const readSize = (name) => {
    const meta = document.querySelector(`meta[name="diagram-${name}"]`);
    if (!meta) throw new Error(`Missing <meta name="diagram-${name}">`);
    const [width, height] = meta.content.split("x").map(Number);
    return { width, height };
  };

  const PAUSE_ICON = '<svg viewBox="0 0 12 12"><rect x="2" y="1.5" width="3" height="9" rx="1"/><rect x="7" y="1.5" width="3" height="9" rx="1"/></svg>';
  const PLAY_ICON = '<svg viewBox="0 0 12 12"><path d="M3 1.6v8.8a.6.6 0 0 0 .9.5l7-4.4a.6.6 0 0 0 0-1L3.9 1.1a.6.6 0 0 0-.9.5z"/></svg>';

  // A face starts to load only when text uses it, and build() measures text
  // before any is drawn, so document.fonts.ready alone resolves too early.
  // Loading each face first gives measured text its final width.
  const FACES = ['400 13px "Geist"', '500 13px "Geist"', '400 11px "Geist Mono"', '500 11px "Geist Mono"'];

  function start(options) {
    Promise.all(FACES.map((face) => document.fonts.load(face)))
      .catch(() => [])
      .then(() => document.fonts.ready)
      .then(() => init(options));
  }

  function init({ duration, hold = 2.5, build }) {
    const stage = document.getElementById("stage");
    const { width, height } = readSize(layout);
    document.documentElement.style.setProperty("--design-width", String(width));
    const label = document.querySelector('meta[name="description"]')?.content ?? "";
    const svg = el("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label }, stage);
    const update = build({ svg, width, height, layout });

    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const cycle = duration + hold;
    let playing = !reduced;
    let visible = true;
    let elapsed = reduced ? duration : 0;
    let last = null;
    let frame = 0;

    const button = document.createElement("button");
    button.className = "toggle";
    button.type = "button";
    const render = () => {
      button.innerHTML = playing ? PAUSE_ICON : PLAY_ICON;
      button.setAttribute("aria-label", playing ? "Pause the animation" : "Play the animation");
    };
    button.addEventListener("click", () => {
      playing = !playing;
      last = null;
      render();
      if (playing) schedule();
    });
    stage.appendChild(button);
    render();

    const tick = (now) => {
      frame = 0;
      if (!playing || !visible) return;
      if (last != null) elapsed = (elapsed + (now - last) / 1000) % cycle;
      last = now;
      update(Math.min(elapsed, duration));
      schedule();
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(tick);
    };

    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      last = null;
      if (visible) schedule();
    }).observe(stage);

    update(Math.min(elapsed, duration));
    if (playing) schedule();

    window.__seek = (ms) => {
      playing = false;
      root.dataset.still = "";
      update(clamp(ms / 1000, 0, duration));
    };
    window.__diagram = { duration, layout, theme };
  }

  window.Diagram = { theme, layout, el, clamp, seg, ease, lerp, marker, start };
})();

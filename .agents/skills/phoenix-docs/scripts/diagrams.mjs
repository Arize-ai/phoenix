#!/usr/bin/env node
/**
 * Build, review, publish and embed the animated diagrams in docs pages.
 *
 * Each diagram is one source file, assets/diagrams/<name>.html. It links the
 * shared base.css and runtime.js, so it opens straight from disk while you work
 * on it. `build` inlines both, so the published diagram is one self-contained
 * file at a path that never changes:
 *
 *   gs://arize-phoenix-assets/assets/images/docs-diagrams/<name>.html
 *
 * Pages embed it with the <Diagram> snippet (docs/snippets/diagram.mdx), which
 * loads it in an iframe per theme and per layout. The tag's `version` is the
 * build fingerprint; it goes in the iframe URL, so a republished diagram gets a
 * new URL and no browser or edge cache serves the old one.
 *
 *   node diagrams.mjs build [NAME ...]               # self-contained files in the out dir
 *   node diagrams.mjs stills [NAME ...] [--at 2,6]   # PNGs and a review sheet per diagram
 *   node diagrams.mjs check [NAME ...]               # content outside the canvas, at every frame
 *   node diagrams.mjs screens [NAME ...] [--base URL] # the docs pages at phone to desktop widths
 *   node diagrams.mjs status [--check]               # sources vs. GCS vs. MDX
 *   node diagrams.mjs push [NAME ...] [--replace]    # upload new diagrams; --replace changed ones
 *   node diagrams.mjs embed NAME                     # print the MDX that embeds a diagram
 */
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { basename, dirname, join, relative, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const SKILL = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SOURCES = join(SKILL, "assets", "diagrams");
const REPO = execFileSync("git", ["-C", SKILL, "rev-parse", "--show-toplevel"]).toString().trim();
const DOCS = join(REPO, "docs");
const BUCKET = "arize-phoenix-assets";
const PREFIX = "assets/images/docs-diagrams";
const PUBLIC = `https://storage.googleapis.com/${BUCKET}/${PREFIX}`;
const CACHE_CONTROL = "public, max-age=3600";
const THEMES = ["light", "dark"];
const LAYOUTS = ["wide", "narrow"];
const PAGE_BACKGROUND = { light: "#ffffff", dark: "#08090a" };
// Viewport widths that `screens` loads each page at: small and large phones, the
// widths between the phone and desktop layouts, a tablet, and desktops.
const SCREENS = [320, 375, 390, 430, 560, 639, 640, 768, 1024, 1280, 1440];
// Below this viewport width the <Diagram> snippet shows the narrow layout (Tailwind `sm`).
const NARROW_BELOW = 640;
// Seconds between the frames that `check` measures.
const CHECK_STEP = 0.1;
// Text boxes include the font's side bearings, so a glyph that starts at x = 0
// reports a box about 1.5 px outside the canvas. Shapes get no slack beyond rounding.
// Text must end at least `edge` px before the right and bottom edges.
const SLACK = { text: 2, shape: 0.75, edge: 2 };

const { values: args, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    out: { type: "string", default: join(tmpdir(), "phoenix-docs-diagrams") },
    at: { type: "string" },
    check: { type: "boolean", default: false },
    replace: { type: "boolean", default: false },
    "dry-run": { type: "boolean", default: false },
    base: { type: "string", default: "http://localhost:3000" },
    help: { type: "boolean", short: "h", default: false },
  },
});

const [command, ...names] = positionals;

/** The names of all diagram sources, or the requested ones. */
function selectNames(requested) {
  const all = readdirSync(SOURCES)
    .filter((file) => file.endsWith(".html"))
    .map((file) => basename(file, ".html"))
    .sort();
  const unknown = requested.filter((name) => !all.includes(name));
  if (unknown.length) fail(`Unknown diagram(s): ${unknown.join(", ")}. Known: ${all.join(", ")}`);
  return requested.length ? requested : all;
}

function fail(message) {
  console.error(message);
  process.exit(1);
}

function readMeta(html, name) {
  const match = html.match(new RegExp(`<meta name="${name}" content="([^"]*)">`));
  return match ? match[1] : null;
}

/** Reads and validates a source, and returns its self-contained HTML. */
function build(name) {
  const source = readFileSync(join(SOURCES, `${name}.html`), "utf8");
  const problems = [];
  if (!/<title>[^<]+<\/title>/.test(source)) problems.push("a <title>");
  if (!readMeta(source, "description")) problems.push('<meta name="description">, the accessible description');
  for (const layout of LAYOUTS) {
    if (!/^\d+x\d+$/.test(readMeta(source, `diagram-${layout}`) ?? "")) problems.push(`<meta name="diagram-${layout}" content="WxH">`);
  }
  if (problems.length) fail(`${name}.html needs ${problems.join(", ")}.`);

  let html = source;
  const inline = (tag, file, wrap) => {
    if (!html.includes(tag)) fail(`${name}.html must include ${tag}`);
    html = html.replace(tag, () => wrap(readFileSync(join(SOURCES, file), "utf8")));
  };
  inline('<link rel="stylesheet" href="base.css">', "base.css", (css) => `<style>\n${css}</style>`);
  inline('<script src="runtime.js"></script>', "runtime.js", (js) => `<script>\n${js}</script>`);
  return html;
}

function sizeOf(html, layout) {
  const [width, height] = readMeta(html, `diagram-${layout}`).split("x").map(Number);
  return { width, height };
}

function fingerprint(html) {
  return createHash("sha256").update(html).digest("hex").slice(0, 16);
}

function writeBuild(name) {
  mkdirSync(args.out, { recursive: true });
  const html = build(name);
  const path = join(args.out, `${name}.html`);
  writeFileSync(path, html);
  return { html, path };
}

/** Diagram name -> fingerprint stored on the published object. */
function remoteObjects() {
  const proc = spawnSync("gcloud", ["storage", "objects", "list", `gs://${BUCKET}/${PREFIX}/**`, "--format=json"], {
    encoding: "utf8",
  });
  if (proc.status !== 0) {
    if (proc.stderr.includes("matched no objects")) return new Map();
    fail(`gcloud storage objects list failed:\n${proc.stderr}`);
  }
  const objects = new Map();
  for (const object of JSON.parse(proc.stdout || "[]")) {
    // The bucket keeps old generations, and the listing includes them.
    if (object.noncurrent_time) continue;
    const rel = object.name.slice(PREFIX.length + 1);
    if (!rel.endsWith(".html")) continue;
    const meta = object.custom_fields ?? object.metadata ?? {};
    objects.set(basename(rel, ".html"), meta.fingerprint ?? null);
  }
  return objects;
}

/** Every <Diagram .../> in the docs, with its attributes. */
function embeds() {
  const found = [];
  const walk = (dir) => {
    for (const entry of readdirSync(dir)) {
      const path = join(dir, entry);
      if (statSync(path).isDirectory()) walk(path);
      else if (entry.endsWith(".mdx")) {
        const text = readFileSync(path, "utf8");
        for (const tag of text.matchAll(/<Diagram\b([^>]*?)\/>/gs)) {
          const attrs = Object.fromEntries([...tag[1].matchAll(/(\w+)="([^"]*)"/g)].map((m) => [m[1], m[2]]));
          found.push({ path: relative(REPO, path), attrs });
        }
      }
    }
  };
  walk(DOCS);
  return found;
}

function loadPlaywright() {
  for (const base of [process.cwd(), join(REPO, "js", "app")]) {
    try {
      return createRequire(join(base, "noop.js"))("playwright");
    } catch {
      // Try the next base directory.
    }
  }
  fail("Cannot find the playwright package. Run `pnpm install` in js/app.");
}

async function cmdStills(selected) {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch();
  for (const name of selected) {
    const { html, path } = writeBuild(name);
    const times = (args.at ?? readMeta(html, "diagram-stills") ?? "0").split(",").map(Number);
    const shots = [];
    for (const theme of THEMES) {
      for (const layout of LAYOUTS) {
        const { width, height } = sizeOf(html, layout);
        const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
        await page.goto(`${pathToFileURL(path)}?theme=${theme}&layout=${layout}`);
        await page.waitForFunction(() => window.__diagram);
        await page.evaluate((color) => (document.body.style.background = color), PAGE_BACKGROUND[theme]);
        for (const time of times) {
          await page.evaluate((ms) => window.__seek(ms), time * 1000);
          const file = join(args.out, `${name}-${theme}-${layout}-${time}s.png`);
          await page.screenshot({ path: file });
          shots.push({ file, theme, layout, time, width, height });
        }
        await page.close();
      }
    }
    // One sheet per diagram: a row per theme and layout, a column per time, at docs size.
    const rows = THEMES.flatMap((theme) => LAYOUTS.map((layout) => shots.filter((s) => s.theme === theme && s.layout === layout)));
    const sheet = `<body style="margin:0;padding:16px;background:#777;font:12px system-ui;color:#fff">${rows
      .map(
        (row) =>
          `<div style="margin-bottom:6px">${row[0].theme} · ${row[0].layout}</div><div style="display:flex;gap:12px;margin-bottom:18px;align-items:flex-start">${row
            .map((s) => `<figure style="margin:0"><img src="${pathToFileURL(s.file)}" width="${s.width}" height="${s.height}"><figcaption>${s.time}s</figcaption></figure>`)
            .join("")}</div>`,
      )
      .join("")}</body>`;
    const sheetHtml = join(args.out, `${name}-sheet.html`);
    writeFileSync(sheetHtml, sheet);
    const page = await browser.newPage({ viewport: { width: 400, height: 300 } });
    await page.goto(pathToFileURL(sheetHtml).href);
    const sheetPng = join(args.out, `${name}-sheet.png`);
    await page.screenshot({ path: sheetPng, fullPage: true });
    await page.close();
    console.log(sheetPng);
  }
  await browser.close();
}

/** Measures every drawn shape at one time and returns what lies outside the canvas or under the pause control. */
function measureFrame({ ms, slack }) {
  window.__seek(ms);
  const svg = document.querySelector("#stage > svg");
  const box = svg.viewBox.baseVal;
  const frame = svg.getBoundingClientRect();
  const scale = frame.width / box.width;
  const visible = (node) => {
    let opacity = 1;
    for (let n = node; n && n !== svg; n = n.parentNode) {
      const style = getComputedStyle(n);
      if (style.display === "none" || style.visibility === "hidden") return 0;
      opacity *= Number(style.opacity);
    }
    return opacity;
  };
  const found = [];
  for (const node of svg.querySelectorAll("text, rect, path, circle, ellipse, line, polyline, polygon, image, use")) {
    // Clipped and masked content is cut by its own region, not by the canvas.
    if (node.closest("defs, clipPath, mask, pattern, marker, symbol, [clip-path], [mask]")) continue;
    if (visible(node) < 0.05) continue;
    const rect = node.getBoundingClientRect();
    if (!rect.width && !rect.height) continue;
    const style = getComputedStyle(node);
    const stroke = style.stroke !== "none" ? parseFloat(style.strokeWidth) / 2 : 0;
    const x0 = (rect.left - frame.left) / scale - stroke;
    const y0 = (rect.top - frame.top) / scale - stroke;
    const x1 = (rect.right - frame.left) / scale + stroke;
    const y1 = (rect.bottom - frame.top) / scale + stroke;
    const isText = node.tagName === "text";
    const tolerance = isText ? slack.text : slack.shape;
    const name = isText ? `text "${node.textContent.slice(0, 32)}"` : `${node.tagName}${node.getAttribute("class") ? "." + node.getAttribute("class") : ""}`;
    const where = `[${x0.toFixed(1)}, ${y0.toFixed(1)} → ${x1.toFixed(1)}, ${y1.toFixed(1)}]`;
    if (x0 < -tolerance || y0 < -tolerance || x1 > box.width + tolerance || y1 > box.height + tolerance) {
      found.push({ key: `${name} outside`, text: `${name} is outside the ${box.width}x${box.height} canvas ${where}` });
    }
    // Text may start at x = 0, but a wider fallback font must not push its end past an edge.
    if (isText && (x1 > box.width - slack.edge || y1 > box.height - slack.edge) && !(x1 > box.width + tolerance || y1 > box.height + tolerance)) {
      found.push({ key: `${name} edge`, text: `${name} ends within ${slack.edge}px of the canvas edge ${where}` });
    }
    if (isText && x1 > box.width - 30 && y0 < 30) {
      found.push({ key: `${name} control`, text: `${name} is under the pause control ${where}` });
    }
  }
  return found;
}

async function cmdCheck(selected) {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch();
  let problems = 0;
  for (const name of selected) {
    const { html, path } = writeBuild(name);
    let found = 0;
    for (const layout of LAYOUTS) {
      const { width, height } = sizeOf(html, layout);
      const page = await browser.newPage({ viewport: { width, height } });
      await page.goto(`${pathToFileURL(path)}?theme=light&layout=${layout}`);
      await page.waitForFunction(() => window.__diagram);
      const duration = await page.evaluate(() => window.__diagram.duration);
      const first = new Map();
      for (let step = 0; step * CHECK_STEP <= duration + 1e-9; step++) {
        const time = step * CHECK_STEP;
        for (const found of await page.evaluate(measureFrame, { ms: time * 1000, slack: SLACK })) {
          if (!first.has(found.key)) first.set(found.key, `${found.text} at ${time.toFixed(1)}s`);
        }
      }
      for (const text of first.values()) console.log(`  ! ${name} ${layout}: ${text}`);
      found += first.size;
      await page.close();
    }
    problems += found;
    console.log(`${name.padEnd(28)} ${found ? `${found} problem(s)` : "ok"}`);
  }
  await browser.close();
  if (problems) fail(`${problems} problem(s). The iframe cuts off whatever lies outside the canvas.`);
}

/** Loads each page that embeds the diagrams at every width in SCREENS, in both themes. */
async function cmdScreens(selected) {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch();
  const pages = new Map();
  for (const { path, attrs } of embeds()) {
    if (!selected.includes(attrs.name)) continue;
    const route = "/" + path.replace(/\.mdx$/, "");
    pages.set(route, [...(pages.get(route) ?? []), attrs.name]);
  }
  const problems = [];
  const shots = [];
  mkdirSync(args.out, { recursive: true });
  for (const [route, names] of pages) {
    for (const theme of THEMES) {
      for (const width of SCREENS) {
        const context = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: theme });
        const page = await context.newPage();
        const where = `${route} ${theme} ${width}px`;
        try {
          await page.goto(`${args.base}${route}`, { waitUntil: "load", timeout: 60000 });
        } catch (error) {
          fail(`Cannot load ${args.base}${route}: ${error.message.split("\n")[0]}\nStart the docs server (npx mint dev) or pass --base.`);
        }
        await page.waitForFunction((count) => document.querySelectorAll("iframe[src*='/docs-diagrams/']").length >= count * 4, names.length, { timeout: 30000 }).catch(() => {});
        const pageWidth = await page.evaluate(() => document.documentElement.scrollWidth);
        if (pageWidth > width) problems.push(`${where}: the page scrolls sideways (${pageWidth}px wide)`);
        const layout = width < NARROW_BELOW ? "narrow" : "wide";
        for (const name of new Set(names)) {
          const frames = page.locator(`iframe[src*='/docs-diagrams/${name}.html']`);
          const shown = [];
          for (const frame of await frames.all()) if (await frame.isVisible()) shown.push(frame);
          // A page may embed a diagram more than once; each embed shows exactly one of its four iframes.
          const embedsOnPage = names.filter((n) => n === name).length;
          if (shown.length !== embedsOnPage) {
            problems.push(`${where}: ${name} shows ${shown.length} iframe(s), expected ${embedsOnPage}`);
            continue;
          }
          for (const [index, frame] of shown.entries()) {
            const src = new URL(await frame.getAttribute("src"));
            if (src.searchParams.get("theme") !== theme || src.searchParams.get("layout") !== layout) {
              problems.push(`${where}: ${name} shows theme=${src.searchParams.get("theme")} layout=${src.searchParams.get("layout")}`);
            }
            await frame.scrollIntoViewIfNeeded();
            const box = await frame.boundingBox();
            const column = await frame.evaluate((node) => node.parentElement.getBoundingClientRect().width);
            if (box.width > column + 0.5) problems.push(`${where}: ${name} is ${Math.round(box.width)}px wide in a ${Math.round(column)}px column`);
            const inner = await (await frame.elementHandle()).contentFrame();
            await inner.waitForFunction(() => window.__diagram, null, { timeout: 15000 }).catch(() => problems.push(`${where}: ${name} did not start`));
            const fit = await inner.evaluate(() => {
              window.__seek?.(1e9);
              const svg = document.querySelector("#stage > svg").getBoundingClientRect();
              return { width: innerWidth, height: innerHeight, svgWidth: svg.width, svgHeight: svg.height, design: Number(getComputedStyle(document.documentElement).getPropertyValue("--design-width")) };
            });
            // The iframe keeps the drawing's aspect ratio, so the drawing fills it. A gap means the
            // sizes on the <Diagram> tag are stale and part of the drawing is cut or letterboxed.
            if (Math.abs(fit.svgWidth - fit.width) > 1 || Math.abs(fit.svgHeight - fit.height) > 1) {
              problems.push(`${where}: ${name} draws ${Math.round(fit.svgWidth)}x${Math.round(fit.svgHeight)} in a ${fit.width}x${fit.height} frame`);
            }
            const scale = fit.width / fit.design;
            if (scale < 0.75 || scale > 1.3) problems.push(`${where}: ${name} shows at ${scale.toFixed(2)}x its ${layout} size`);
            const file = join(args.out, `screen-${route.split("/").pop()}-${name}-${index}-${theme}-${width}.png`);
            await frame.screenshot({ path: file });
            shots.push({ file, route, name, theme, width, box });
          }
        }
        await context.close();
      }
    }
  }
  // One review sheet per diagram: a row per theme, a column per width, at CSS size.
  for (const name of new Set(shots.map((s) => s.name))) {
    const rows = THEMES.map((theme) => shots.filter((s) => s.name === name && s.theme === theme));
    const sheet = `<body style="margin:0;padding:16px;background:#777;font:12px system-ui;color:#fff">${rows
      .map(
        (row) =>
          `<div style="margin-bottom:6px">${row[0]?.theme ?? ""}</div><div style="display:flex;gap:12px;margin-bottom:18px;align-items:flex-start">${row
            .map((s) => `<figure style="margin:0;background:${PAGE_BACKGROUND[s.theme]}"><img src="${pathToFileURL(s.file)}" width="${Math.round(s.box.width)}"><figcaption style="background:#777">${s.width}px</figcaption></figure>`)
            .join("")}</div>`,
      )
      .join("")}</body>`;
    const sheetHtml = join(args.out, `${name}-screens.html`);
    writeFileSync(sheetHtml, sheet);
    const page = await browser.newPage({ viewport: { width: 400, height: 300 } });
    await page.goto(pathToFileURL(sheetHtml).href);
    const sheetPng = join(args.out, `${name}-screens.png`);
    await page.screenshot({ path: sheetPng, fullPage: true });
    await page.close();
    console.log(sheetPng);
  }
  await browser.close();
  for (const problem of problems) console.log(`  ! ${problem}`);
  if (problems.length) process.exit(1);
}

function cmdStatus(selected) {
  const remote = remoteObjects();
  const problems = [];
  for (const name of selected) {
    const html = build(name);
    const stored = remote.get(name);
    const state = stored === undefined ? "not published" : stored === fingerprint(html) ? "published" : "changed since publish";
    console.log(`${name.padEnd(28)} ${state}`);
    if (args.check && state !== "published") problems.push(`${name}: ${state}`);
  }
  const known = selectNames([]);
  for (const { path, attrs } of embeds()) {
    const where = `${path}: <Diagram name="${attrs.name}">`;
    if (!known.includes(attrs.name)) {
      problems.push(`${where} names no diagram`);
      continue;
    }
    const html = build(attrs.name);
    for (const layout of LAYOUTS) {
      const { width, height } = sizeOf(html, layout);
      if (attrs[layout] !== `${width}x${height}`) problems.push(`${where} sets ${layout}="${attrs[layout]}", the diagram is ${width}x${height}`);
    }
    if (attrs.version !== fingerprint(html)) problems.push(`${where} sets version="${attrs.version ?? ""}", the diagram is ${fingerprint(html)}`);
    if (!attrs.title) problems.push(`${where} needs a title`);
    if (!remote.has(attrs.name)) problems.push(`${where} is not published`);
  }
  for (const problem of problems) console.log(`  ! ${problem}`);
  if (args.check && problems.length) process.exit(1);
}

function cmdPush(selected) {
  const remote = remoteObjects();
  const builds = selected.map((name) => ({ name, ...writeBuild(name) }));
  const fresh = builds.filter((b) => !remote.has(b.name));
  const changed = builds.filter((b) => remote.has(b.name) && remote.get(b.name) !== fingerprint(b.html));
  if (changed.length && !args.replace) {
    console.log(
      `${changed.length} published diagram(s) changed: ${changed.map((b) => b.name).join(", ")}\n` +
        "  Replacing them changes live pages. Merge the change first, then run push --replace.",
    );
  }
  const pending = [...fresh, ...(args.replace ? changed : [])];
  if (!pending.length) {
    console.log("Nothing to upload.");
    return;
  }
  for (const b of pending) {
    const verb = changed.includes(b) ? "replace" : "upload";
    const dest = `gs://${BUCKET}/${PREFIX}/${b.name}.html`;
    if (args["dry-run"]) {
      console.log(`would ${verb} ${dest}`);
      continue;
    }
    execFileSync(
      "gcloud",
      [
        "storage",
        "cp",
        `--cache-control=${CACHE_CONTROL}`,
        "--content-type=text/html; charset=utf-8",
        `--custom-metadata=fingerprint=${fingerprint(b.html)}`,
        b.path,
        dest,
      ],
      { stdio: ["ignore", "ignore", "inherit"] },
    );
    console.log(`${verb === "replace" ? "replaced" : "uploaded"} ${PUBLIC}/${b.name}.html`);
  }
}

function cmdEmbed([name]) {
  if (!name) fail("Usage: diagrams.mjs embed NAME");
  const html = build(selectNames([name])[0]);
  const title = html.match(/<title>([^<]+)<\/title>/)[1];
  const { width: ww, height: wh } = sizeOf(html, "wide");
  const { width: nw, height: nh } = sizeOf(html, "narrow");
  console.log(`import Diagram from "/docs/snippets/diagram.mdx";\n`);
  console.log(`<Diagram name="${name}" title="${title}" wide="${ww}x${wh}" narrow="${nw}x${nh}" version="${fingerprint(html)}" />`);
}

if (args.help || !command) {
  console.log(readFileSync(fileURLToPath(import.meta.url), "utf8").split("*/")[0]);
  process.exit(command ? 0 : 1);
}

switch (command) {
  case "build":
    for (const name of selectNames(names)) console.log(writeBuild(name).path);
    break;
  case "stills":
    await cmdStills(selectNames(names));
    break;
  case "check":
    await cmdCheck(selectNames(names));
    break;
  case "screens":
    await cmdScreens(selectNames(names));
    break;
  case "status":
    cmdStatus(selectNames(names));
    break;
  case "push":
    cmdPush(selectNames(names));
    break;
  case "embed":
    cmdEmbed(names);
    break;
  default:
    fail(`Unknown command "${command}". Run with --help.`);
}

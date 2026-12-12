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

const { values: args, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    out: { type: "string", default: join(tmpdir(), "phoenix-docs-diagrams") },
    at: { type: "string" },
    check: { type: "boolean", default: false },
    replace: { type: "boolean", default: false },
    "dry-run": { type: "boolean", default: false },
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

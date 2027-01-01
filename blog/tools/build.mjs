// Markdown (+ LaTeX maths) -> one standalone HTML page. Maths is rendered at build time (no JavaScript needed to read it).
import { readFileSync, writeFileSync, mkdirSync, cpSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { marked, Renderer } from "marked";
import katex from "katex";
import hljs from "highlight.js";

const here = dirname(fileURLToPath(import.meta.url));
const blog = join(here, "..");
const raw = readFileSync(join(blog, "post.md"), "utf8").replace(/^\uFEFF/, "");
const m = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/);
const meta = Object.fromEntries(m[1].split(/\r?\n/).map((l) => { const i = l.indexOf(":"); return [l.slice(0, i).trim(), l.slice(i + 1).trim()]; }));
let body = m[2];

// 1. protect code so that $ inside code is left alone
const keep = [];
body = body.replace(/```[\s\S]*?```|`[^`\n]+`/g, (c) => { keep.push(c); return `\u0000K${keep.length - 1}\u0000`; });
// 2. maths
const render = (tex, display) => katex.renderToString(tex, { displayMode: display, throwOnError: true, strict: "error", trust: false });
body = body.replace(/\$\$([\s\S]+?)\$\$/g, (_, t) => `\n\n<div class="math-block">${render(t.trim(), true)}</div>\n\n`);
body = body.replace(/(?<![\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)/g, (_, t) => render(t, false));
body = body.replace(/\u0000K(\d+)\u0000/g, (_, i) => keep[+i]);

// 3. markdown
const slug = (s) => s.toLowerCase().replace(/<[^>]+>/g, "").replace(/&[a-z]+;/g, "").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-");
const toc = [];
const r = new Renderer();
r.heading = function ({ tokens, depth }) {
  const text = this.parser.parseInline(tokens);
  const plain = text.replace(/<span class="katex-mathml">[\s\S]*?<\/span>/g, "");   // drop the hidden MathML copy
  const id = slug(plain) || `s${toc.length}`;
  if (depth <= 3 && id !== "tldr") toc.push({ depth, id, text: plain.replace(/<[^>]+>/g, "") });
  return `<h${depth} id="${id}">${text}</h${depth}>`;
};
r.code = ({ text, lang }) => {
  const l = lang && hljs.getLanguage(lang) ? lang : null;
  const html = l ? hljs.highlight(text, { language: l }).value : text.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  return `<pre><code class="hljs${l ? " language-" + l : ""}">${html}</code></pre>`;
};
r.table = function (t) {
  const head = t.header.map((c) => `<th>${this.parser.parseInline(c.tokens)}</th>`).join("");
  const rows = t.rows.map((row) => `<tr>${row.map((c) => `<td>${this.parser.parseInline(c.tokens)}</td>`).join("")}</tr>`).join("");
  return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
};
const html = new (await import("marked")).Marked({ gfm: true, renderer: r }).parse(body);

// 4. page
const tocHtml = toc.map((t) => `<li class="d${t.depth}"><a href="#${t.id}">${t.text}</a></li>`).join("");
const tags = (meta.tags || "").replace(/^\[|\]$/g, "").split(",").map((s) => s.trim()).filter(Boolean);
const page = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${meta.title} | Shivam Dapkekar</title>
<meta name="description" content="${meta.description.replace(/"/g, "&quot;")}">
<link rel="stylesheet" href="assets/katex/katex.min.css"><link rel="stylesheet" href="assets/post.css">
</head><body>
<div class="draft">Draft for review: not published yet</div>
<main class="wrap"><article>
<header><p class="kicker">Blog post · ${new Date(meta.date + "T00:00:00").toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" })}</p>
<h1>${meta.title}</h1><p class="lede">${meta.description}</p>
<ul class="tags">${tags.map((t) => `<li>${t}</li>`).join("")}</ul></header>
<nav class="toc" aria-label="Contents"><strong>Contents</strong><ol>${tocHtml}</ol></nav>
<div class="prose">${html}</div>
</article></main></body></html>`;
writeFileSync(join(blog, "index.html"), page);

// 5. katex css + fonts next to the page
mkdirSync(join(blog, "assets", "katex"), { recursive: true });
cpSync(join(here, "node_modules", "katex", "dist", "katex.min.css"), join(blog, "assets", "katex", "katex.min.css"));
cpSync(join(here, "node_modules", "katex", "dist", "fonts"), join(blog, "assets", "katex", "fonts"), { recursive: true });
console.log("index.html written,", Math.round(page.length / 1024), "KB,", toc.length, "headings");

"use strict";
const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const PAGE = 1000;  // Rows loaded into the workbook pane at a time.

let files = [], ready = false;
let book = null;  // What the workbook pane shows: {fileId, sheets, sheet, rows, hits}
let chatId = null, running = null;

async function api(url, options) {
  let res;
  try { res = await fetch(url, options); } catch (e) {
    if (e.name === "AbortError") throw e;
    throw new Error("The server cannot be reached. Check that it is running.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "The request could not be completed.");
  }
  return res;
}
const getJson = async (url, options) => (await api(url, options)).json();
// Browser storage can be blocked, so treat it as optional.
const recall = key => { try { return localStorage.getItem(key); } catch { return null; } };
const remember = (key, value) => { try { localStorage.setItem(key, value); } catch {} };

function notify(text, {error = false, list = []} = {}) {
  $("notice-body").replaceChildren(text);
  if (list.length) $("notice-body").append(el("ul", {}, ...list.map(t => el("li", {textContent: t}))));
  $("notice").classList.toggle("error", error);
  $("notice").hidden = false;
}
$("notice-close").onclick = () => { $("notice").hidden = true; };
const fail = e => notify(e.message, {error: true});

/* ---------- Workbook pane ---------- */
let request = 0;
async function openSheet(fileId, {sheet = "", rows = [], first = 0, last = 0} = {}) {
  const mine = ++request;
  const sheets = book?.fileId === fileId ? book.sheets : await getJson(`/api/sheets?${new URLSearchParams({file_id: fileId})}`);
  const current = sheets.find(s => s.name === sheet) || sheets[0];
  const target = rows.length ? Math.min(...rows) : first;
  const start = target > PAGE ? target - 20 : 1;
  const data = await getJson(`/api/rows?${new URLSearchParams({file_id: fileId, sheet: current.name, start, limit: PAGE})}`);
  if (mine !== request) return;  // Something else was opened meanwhile.
  const isHit = n => rows.includes(n) || (first && n >= first && n <= last);
  book = {fileId, sheets, sheet: current, rows: data, hits: new Set(data.map(r => r.row).filter(isHit))};
  $("filter").value = ""; $("file").value = fileId;
  drawSheet();
  const hit = $("grid").querySelector(".hit");
  $("grid").scrollTop = hit ? hit.offsetTop - 90 : 0;
}
function drawSheet() {
  const {sheets, sheet, rows, hits, fileId} = book, q = $("filter").value.trim().toLowerCase();
  const shown = q ? rows.filter(r => sheet.columns.some(c => String(r.values[c.key] ?? "").toLowerCase().includes(q))) : rows;
  const body = el("tbody");
  for (const r of shown) {
    const tr = el("tr", {className: hits.has(r.row) ? "hit" : ""}, el("th", {scope: "row", textContent: r.row}));
    for (const c of sheet.columns) {
      const td = tr.insertCell(), value = r.values[c.key] ?? "";
      if (c.type === "number") td.className = "number";
      if (c.key === "av_link" && r.link) {
        const link = el("button", {className: "link", textContent: value, title: `Open rows ${r.link.first} to ${r.link.last}`});
        link.onclick = () => { clearCite(); openSheet(r.link.file_id, r.link).catch(fail); };
        td.append(link);
      } else td.textContent = value;
    }
    body.append(tr);
  }
  const head = el("thead", {}, el("tr", {}, el("th", {scope: "col", ariaLabel: "Excel row"}), ...sheet.columns.map(c => el("th", {scope: "col", textContent: c.label}))));
  $("grid").replaceChildren(shown.length ? el("table", {}, head, body) : el("p", {className: "empty", textContent: "No rows match this filter."}));
  const partial = rows.length < sheet.total ? `rows ${rows[0]?.row} to ${rows.at(-1)?.row} of ${sheet.total}` : `${rows.length} rows`;
  $("count").textContent = q ? `${shown.length} of ${rows.length} rows` : partial;
  $("tabs").replaceChildren(...sheets.map(s => {
    const b = el("button", {textContent: s.name, ariaPressed: String(s === sheet)});
    b.onclick = () => { clearCite(); openSheet(fileId, {sheet: s.name}).catch(fail); };
    return b;
  }));
}
$("filter").oninput = drawSheet;
$("file").onchange = () => { clearCite(); openSheet($("file").value).catch(fail); };
const clearCite = () => document.querySelectorAll(".cite.on").forEach(b => b.classList.remove("on"));
function show(view) {
  document.body.dataset.view = view;
  document.querySelectorAll("#switch button").forEach(b => b.setAttribute("aria-pressed", b.dataset.show === view));
}
document.querySelectorAll("#switch button").forEach(b => { b.onclick = () => show(b.dataset.show); });

/* ---------- Answer formatting (builds DOM nodes, never HTML strings) ---------- */
function cite(fileId, sheet, list) {
  const file = files.find(f => f.file_id === fileId.trim().toLowerCase());
  const parts = list.split(",").map(p => p.trim()).filter(Boolean).map(p => p.split("-").map(Number));
  if (!file || !parts.length) return "";  // Unknown file, so there is nothing to show.
  const rows = [...new Set(parts.flatMap(([a, b]) => b ? Array.from({length: Math.min(Math.max(b - a, 0), 5000) + 1}, (_, i) => a + i) : [a]))].sort((a, b) => a - b);
  const run = rows.length > 2 && rows.at(-1) - rows[0] === rows.length - 1;
  const label = run ? `${rows[0]} to ${rows.at(-1)}` : rows.length > 4 ? `${rows.slice(0, 3).join(", ")} and ${rows.length - 3} more` : rows.join(", ");
  const name = file.kind === "av" ? file.name.replace(/\.xls[xm]$/i, "") : sheet;
  const b = el("button", {className: "cite", textContent: `${name} ${rows.length > 1 ? "rows" : "row"} ${label}`, title: `Show in ${file.name}`});
  b.onclick = () => { clearCite(); b.classList.add("on"); show("book"); openSheet(file.file_id, {sheet, rows}).catch(fail); };
  return b;
}
function inline(text) {
  const out = [], pattern = /\[\[([^\]>]+)>([^\]>]*)>([\d,\s-]+)\]\]|\*\*(.+?)\*\*|`([^`]+)`/g;
  let at = 0, m;
  while ((m = pattern.exec(text))) {
    out.push(text.slice(at, m.index));
    out.push(m[1] ? cite(m[1], m[2], m[3]) : m[4] ? el("strong", {}, ...inline(m[4])) : el("code", {textContent: m[5]}));
    at = pattern.lastIndex;
  }
  // Hide a citation that is still arriving.
  out.push(text.slice(at).replace(/\[\[?[^\]]*\]?$/, t => t.startsWith("[[") || t === "[" ? "" : t));
  return out;
}
function format(text) {
  const out = [], lines = text.split("\n");
  // Split on pipes, except escaped ones, which belong to the cell.
  const cells = l => l.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/).map(c => c.replaceAll("\\|", "|").trim());
  for (let i = 0; i < lines.length;) {
    const line = lines[i];
    let m;
    if (!line.trim()) { i++; continue; }
    if (line.trim().startsWith("|") && /^[\s|:-]+$/.test(lines[i + 1] || "") && lines[i + 1].includes("-")) {
      const row = (l, tag) => el("tr", {}, ...cells(l).map(c => el(tag, {}, ...inline(c))));
      const body = el("tbody"), head = el("thead", {}, row(line, "th"));
      for (i += 2; i < lines.length && lines[i].trim().startsWith("|"); i++) body.append(row(lines[i], "td"));
      out.push(el("div", {className: "table"}, el("table", {}, head, body)));
    } else if ((m = line.match(/^#{1,6}\s+(.*)/))) {
      out.push(el("h3", {}, ...inline(m[1]))); i++;
    } else if ((m = line.match(/^\s*([-*]|\d+\.)\s+/))) {
      const list = el(/\d/.test(m[1]) ? "ol" : "ul"), item = /^\s*(?:[-*]|\d+\.)\s+(.*)/;
      for (; i < lines.length && (m = lines[i].match(item)); i++) list.append(el("li", {}, ...inline(m[1])));
      out.push(list);
    } else {
      const para = [line];
      for (i++; i < lines.length && lines[i].trim() && !/^\s*([-*]\s|\d+\.\s|\||#)/.test(lines[i]); i++) para.push(lines[i]);
      out.push(el("p", {}, ...inline(para.join(" "))));
    }
  }
  return out;
}

/* ---------- Chat ---------- */
const trailList = steps => el("ol", {className: "trail", ariaLabel: "How this was found"}, ...steps.map(t => el("li", {textContent: t})));

async function welcome() {
  const box = el("div", {className: "welcome"}, el("h2", {textContent: "Ask about your products"}));
  box.append(el("p", {textContent: ready ? "Each answer starts in the mother matrix, follows the link to the AV file and shows the rows it used."
    : "Chat needs access to Gemini before it can answer. Follow the steps in the README, then restart the server. You can still browse the files."}));
  $("messages").replaceChildren(box);
  const matrix = files.find(f => f.kind === "mother_matrix");
  const sheets = await getJson(`/api/sheets?${new URLSearchParams({file_id: matrix.file_id})}`);
  const load = s => getJson(`/api/rows?${new URLSearchParams({file_id: matrix.file_id, sheet: s.name, limit: 50})}`);
  const [classes, cross] = await Promise.all([load(sheets[0]), sheets[1] ? load(sheets[1]) : []]);
  const linked = classes.filter(r => r.link).map(r => r.values), pair = cross[0]?.values, list = [];
  if (linked[0]) list.push(`Give me the key insights for ${linked[0].product_class}`);
  if (linked[1]) list.push(`What details do we have for ${linked[1].product_class}?`);
  if (pair) list.push(`Can I compare ${pair.class_1} and ${pair.class_2} on ${pair.attribute}?`);
  if (classes[0]?.values.frequency) list.push(`Which product classes have the frequency ${classes[0].values.frequency}?`);
  box.append(...list.map(q => { const b = el("button", {type: "button", textContent: q, disabled: !ready}); b.onclick = () => ask(q); return b; }));
}
const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");
function startChat() {
  running?.abort();
  chatId = newId(); remember("chat", chatId);
  show("chat"); welcome().catch(fail); $("question").focus();
}
$("new-chat").onclick = startChat;
async function restoreChat() {
  chatId = recall("chat");
  const past = chatId ? await getJson(`/api/chats/${encodeURIComponent(chatId)}`).catch(() => []) : [];
  if (!past.length) return startChat();
  $("messages").replaceChildren(...past.map(m => m.role === "user" ? el("div", {className: "user", textContent: m.text})
    : el("div", {className: "answer"}, ...(m.trail.length ? [trailList(m.trail)] : []), ...format(m.text))));
  toEnd();
}
function setRunning(controller) { running = controller; $("send").textContent = controller ? "Stop" : "Ask"; }
const nearEnd = () => $("log").scrollHeight - $("log").scrollTop - $("log").clientHeight < 80;
const toEnd = () => { $("log").scrollTop = $("log").scrollHeight; };

async function ask(text) {
  if (running || !ready || !text.trim()) return;
  $("messages").querySelector(".welcome")?.remove();
  const answer = el("div", {className: "answer"}, el("p", {className: "step", textContent: "Thinking"}));
  $("messages").append(el("div", {className: "user", textContent: text.trim()}), answer);
  toEnd();
  const controller = new AbortController(), trail = [];
  setRunning(controller);
  let full = "", gap = false, failure = "", step = "";
  const draw = () => {
    const follow = nearEnd();
    answer.replaceChildren(...(trail.length ? [trailList(trail)] : []), ...format(full));
    if (step) answer.append(el("p", {className: "step", textContent: step}));
    if (failure) answer.append(el("p", {className: "failed", textContent: failure}));
    if (follow) toEnd();
  };
  try {
    const res = await api("/api/chat", {method: "POST", signal: controller.signal, headers: {"Content-Type": "application/json"},
      body: JSON.stringify({chat_id: chatId, message: text.trim()})});
    const reader = res.body.getReader(), decoder = new TextDecoder();
    let buffer = "", done = false;
    for (;;) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, {stream: true});
      const lines = buffer.split("\n"); buffer = lines.pop();
      for (const line of lines) {
        const e = JSON.parse(line);
        if (e.type === "text") { full += (gap && full ? "\n\n" : "") + e.text; gap = false; step = ""; }
        else if (e.type === "step") { gap = true; step = e.text; }
        else if (e.type === "trail") trail.push(e.text);
        else if (e.type === "error") { failure = e.text; step = ""; }
        else if (e.type === "done") { done = true; step = ""; }
        draw();
      }
    }
    if (!done) { failure = "The connection was lost before the answer finished. Ask again."; step = ""; draw(); }
  } catch (e) {
    failure = e.name === "AbortError" ? "Stopped." : e.message; step = ""; draw();
  }
  if (running === controller) setRunning(null);
}
function grow() { const t = $("question"); t.style.height = "auto"; t.style.height = `${t.scrollHeight}px`; }
$("question").oninput = grow;
$("question").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!running) $("ask").requestSubmit(); } };
$("ask").onsubmit = e => {
  e.preventDefault();
  if (running) return running.abort();
  const text = $("question").value;
  if (!text.trim()) return;
  $("question").value = ""; grow(); ask(text);
};

/* ---------- Files page ---------- */
const hasMatrix = () => files.some(f => f.kind === "mother_matrix");
function page(name) {
  const work = name === "work";
  $("files-page").hidden = work;
  for (const id of ["work", "switch", "new-chat", "open-files"]) $(id).hidden = !work;
  $("close-files").hidden = work || !hasMatrix();
}
function drawFiles(overview) {
  files = overview.files;
  for (const folder of document.querySelectorAll(".folder")) {
    const mine = files.filter(f => f.kind === folder.dataset.kind);
    folder.querySelector("ul").replaceChildren(...mine.map(f => el("li", {},
      el("span", {textContent: f.name}), el("span", {textContent: `${f.row_count.toLocaleString()} rows`}))));
  }
  const issues = [...overview.problems, ...files.flatMap(f => f.warnings)];
  $("problems").hidden = !issues.length;
  $("problems").replaceChildren(el("strong", {textContent: `${issues.length} ${issues.length === 1 ? "thing" : "things"} to check`}), el("ul", {}, ...issues.map(t => el("li", {textContent: t}))));
  $("close-files").hidden = $("files-page").hidden || !hasMatrix();
  const group = (label, kind) => el("optgroup", {label}, ...files.filter(f => f.kind === kind).map(f => new Option(f.name, f.file_id)));
  $("file").replaceChildren(group("Mother matrix", "mother_matrix"), group("AV directory", "av"));
}
async function openWork() {
  page("work");
  $("question").disabled = $("send").disabled = !ready;
  const keep = files.some(f => f.file_id === book?.fileId) ? book.fileId : files.find(f => f.kind === "mother_matrix").file_id;
  book = null;  // The files may have changed, so load them again.
  await Promise.all([openSheet(keep), running ? null : restoreChat()]);
}
function report(result) {
  const n = result.loaded.length, failed = result.failed.map(f => `${f.name}: ${f.error}`);
  const text = n ? `Loaded ${n} ${n === 1 ? "file" : "files"}.` : result.removed ? `Removed ${result.removed} ${result.removed === 1 ? "file" : "files"}.` : "Nothing new to load.";
  if (failed.length) notify(`${n ? text + " " : ""}These files could not be used:`, {error: true, list: failed}); else notify(text);
}
async function busy(work) {
  const buttons = [...document.querySelectorAll("#files-page button"), $("close-files")];
  if (buttons[0].disabled) return;
  buttons.forEach(b => { b.disabled = true; });
  notify("Loading files. This can take a minute.");
  try { const result = await work(); drawFiles(result); report(result); } catch (e) { fail(e); }
  buttons.forEach(b => { b.disabled = false; });
}
const upload = (kind, list) => list.length && busy(async () => {
  // Cloud Run accepts at most 32 MB per request, so send large sets in parts.
  const batches = [[]]; let size = 0;
  for (const f of list) {
    if (size && size + f.size > 24e6) { batches.push([]); size = 0; }
    batches.at(-1).push(f); size += f.size;
  }
  const total = {loaded: [], failed: [], removed: 0};
  for (const batch of batches) {
    const data = new FormData(); batch.forEach(f => data.append("files", f));
    const r = await getJson(`/api/files/${kind}`, {method: "POST", body: data});
    total.loaded.push(...r.loaded); total.failed.push(...r.failed); total.removed += r.removed;
    Object.assign(total, {files: r.files, problems: r.problems});
  }
  return total;
});
for (const folder of document.querySelectorAll(".folder")) {
  const input = folder.querySelector("input"), kind = folder.dataset.kind;
  folder.querySelector(".primary").onclick = () => input.click();
  input.onchange = () => { upload(kind, [...input.files]); input.value = ""; };
  folder.ondragover = e => { e.preventDefault(); folder.classList.add("over"); };
  folder.ondragleave = e => { if (!folder.contains(e.relatedTarget)) folder.classList.remove("over"); };
  folder.ondrop = e => { e.preventDefault(); folder.classList.remove("over"); upload(kind, [...e.dataTransfer.files]); };
}
// A file dropped beside a folder must not replace the page.
for (const type of ["dragover", "drop"]) addEventListener(type, e => e.preventDefault());
$("sync").onclick = () => busy(() => getJson("/api/sync", {method: "POST"}));
$("open-files").onclick = () => { $("notice").hidden = true; page("files"); };
$("close-files").onclick = () => { $("notice").hidden = true; openWork().catch(fail); };

(async () => {
  try {
    const [status, overview] = await Promise.all([getJson("/api/status"), getJson("/api/files")]);
    ready = status.chat_ready; drawFiles(overview);
    if (hasMatrix()) await openWork(); else page("files");
  } catch (e) { fail(e); }
})();

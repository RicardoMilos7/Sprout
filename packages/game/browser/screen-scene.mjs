/** Screen-only authored scene host. All game state, systems, typed events,
 * data and saves belong to the actual compiled Carrot Stage. This host only
 * applies the Stage's screen diffs, provides explicit capabilities and paints
 * accessible DOM controls. Unsupported render features fail visibly.
 */
import {browserFunctions, textFunction, MAX_BROWSER_BYTES} from "./sprout-interop.mjs";
import {gameSaveFunctions} from "./sprout-save-slots.mjs";
import {bulkFunctions} from "./sprout-bulk.mjs";

const supported = new Set(["Column", "Row", "Grid", "Stack", "Scroll", "Text", "Button", "Input", "Check", "Slider", "Bar", "Space"]);
const MAX_SCREENS = 32, MAX_NODES = 10000, MAX_EVENTS = 64;
const entries = obj => Object.entries(obj ?? {});
const variant = obj => {
  const values = entries(obj);
  if (values.length !== 1) throw Error("Malformed screen variant");
  return values[0];
};
const props = v => Object.fromEntries((v.set ?? []).map(variant));
const children = v => v.items ?? [];
const fail = why => { throw Error(why); };
const at = (root, path) => path.reduce((node, i) => {
  if (!Number.isSafeInteger(i) || i < 0 || i >= children(node).length) fail("Invalid screen patch index");
  return node.items[i];
}, root);
const check = (v, depth = 0, count = {value: 0}) => {
  if (!v || depth > 32 || ++count.value > MAX_NODES || !supported.has(v.kind)) {
    fail("Unsupported element in screen-only browser scene: " + v?.kind);
  }
  const p = props(v);
  for (const k of ["Rich", "Chart", "Diagram", "Drawing", "Camera", "Tip", "Menu", "Drags", "Takes"]) {
    if (p[k] !== undefined) fail("Unsupported browser screen setting: " + k);
  }
  for (const child of children(v)) check(child, depth + 1, count);
};

/** A transactional model for actual Stage screen messages. Node identity is
 * carried by keys; failed or unsupported patches never replace the live tree.
 */
export class ScreenSceneModel {
  constructor() { this.views = new Map(); }
  apply(news) {
    if (!Array.isArray(news) || news.length > 1024) fail("Invalid screen news");
    if (news.length === 0) return false;
    const next = new Map(this.views);
    for (const item of news) {
      const [kind, body] = variant(item);
      switch (kind) {
        case "Open":
          check(body.view);
          next.set(body.name, {layer: body.layer, view: structuredClone(body.view)});
          break;
        case "Close":
          next.delete(body.name);
          break;
        case "Change": {
          const old = next.get(body.name);
          if (!old || !Array.isArray(body.changes)) fail("Screen patch without an open screen");
          let view = structuredClone(old.view);
          for (const diff of body.changes) {
            const [type, d] = variant(diff);
            if (!Array.isArray(d.at) || d.at.length > 32) fail("Invalid screen patch path");
            if (type === "Whole") {
              if (d.at.length === 0) view = structuredClone(d.view);
              else {
                const parent = at(view, d.at.slice(0, -1));
                at(view, d.at); // validate replacement target before changing it
                parent.items[d.at.at(-1)] = structuredClone(d.view);
              }
            } else if (type === "Set") {
              at(view, d.at).set = structuredClone(d.set);
            } else if (type === "Items") {
              const node = at(view, d.at);
              const oldKids = children(node);
              if (!Array.isArray(d.items) || d.items.length > MAX_NODES) fail("Too many screen children");
              const seen = new Set();
              node.items = d.items.map(kid => {
                const [which, v] = variant(kid);
                if (which === "New") return structuredClone(v);
                if (which !== "Old" || seen.has(v) || !Number.isSafeInteger(v) || v < 0 || v >= oldKids.length) {
                  fail("Invalid existing child in screen patch");
                }
                seen.add(v);
                return oldKids[v];
              });
            } else fail("Unsupported browser screen patch: " + type);
          }
          check(view);
          next.set(body.name, {layer: old.layer, view});
          break;
        }
        // Rules alone are configuration, not a feature request. An actual
        // tooltip/menu/place message or element setting is rejected above.
        case "Rules": break;
        default: fail("Unsupported browser screen news: " + kind);
      }
    }
    if (next.size > MAX_SCREENS) fail("Too many open screens");
    this.views = next;
    return true;
  }
}

const rgba = n => "#" + (n >>> 0).toString(16).padStart(8, "0");
const px = n => Number.isFinite(n) ? Math.min(16384, Math.max(0, n)) + "px" : "";
function makeNode(doc, screen, view, emit, enabled, path) {
  const p = props(view);
  const live = enabled && p.Enabled !== false;
  const text = p.Text ?? "";
  const key = view.key || "";
  const container = ["Column", "Row", "Grid", "Stack", "Scroll"].includes(view.kind);
  let el = doc.createElement(container ? "div" : ({Button:"button",Input:"input",Check:"label",Slider:"input",Bar:"progress"}[view.kind] ?? "span"));
  const label = p.Spoken ?? text;
  const event = (value, entered = true) => {
    if (!live || !p.Sends) return;
    emit({screen, note: p.Sends, entered: entered ? JSON.stringify(value) : "", element: "", closed: false});
  };
  if (container) {
    el.style.display = view.kind === "Grid" ? "grid" : "flex";
    el.style.flexDirection = view.kind === "Row" ? "row" : "column";
    if (view.kind === "Grid") el.style.gridTemplateColumns = `repeat(${Math.min(100, Math.max(1, p.Columns ?? 1))}, minmax(0, 1fr))`;
    if (view.kind === "Stack") {
      el.style.display = "grid";
      el.style.gridTemplateColumns = "1fr";
    }
    if (view.kind === "Scroll") el.style.overflow = "auto";
    if (p.Align) el.style.alignItems = ({Start:"start",Center:"center",End:"end",Fill:"stretch"})[p.Align] ?? "start";
    for (let i=0; i<children(view).length; ++i) {
      const child = makeNode(doc, screen, view.items[i], emit, live, path + "/" + i);
      if (view.kind === "Stack") child.style.gridArea = "1 / 1";
      el.append(child);
    }
  } else if (view.kind === "Button") {
    el.type = "button";
    el.textContent = text;
    el.disabled = !live;
    el.addEventListener("click", () => event(null, false));
  } else if (view.kind === "Input") {
    el.type = "text";
    el.value = text;
    el.placeholder = p.Hint ?? "";
    el.disabled = !live;
    el.addEventListener("input", () => event(el.value));
  } else if (view.kind === "Check") {
    const input = doc.createElement("input");
    input.type = "checkbox"; input.checked = !!p.On; input.disabled = !live;
    input.addEventListener("change", () => event(input.checked));
    input.dataset.sproutFocus = JSON.stringify([screen, key || path]);
    el.append(input, doc.createTextNode(text));
  } else if (view.kind === "Slider") {
    el.type = "range";
    const [min, max, step] = p.Range ?? [0,1,.01];
    el.min = min; el.max = max; el.step = step; el.value = p.Value ?? min;
    el.disabled = !live;
    el.addEventListener("input", () => event(el.valueAsNumber));
  } else if (view.kind === "Bar") {
    el.max = 1; el.value = p.Value ?? 0;
  } else if (view.kind === "Text") el.textContent = text;
  if (label && ["Button", "Input", "Slider", "Bar"].includes(view.kind)) el.setAttribute("aria-label", label);
  if (key) el.dataset.sproutKey = key;
  if (["Button","Input","Slider"].includes(view.kind)) el.dataset.sproutFocus = JSON.stringify([screen, key || path]);
  if (view.kind === "Scroll") el.dataset.sproutScroll = JSON.stringify([screen, key || path]);
  for (const [k,v] of [["Width","width"],["Height","height"],["Gap","gap"],["Pad","padding"],["Round","borderRadius"],["Size","fontSize"]]) {
    if (p[k] !== undefined) el.style[v] = px(p[k]);
  }
  if (p.Grow !== undefined) el.style.flexGrow = Math.max(0, p.Grow);
  if (p.Color !== undefined) el.style.color = rgba(p.Color);
  if (p.Back !== undefined) el.style.background = rgba(p.Back);
  return el;
}

function render(root, model, emit) {
  const doc = root.ownerDocument;
  const active = doc.activeElement;
  const focus = active && root.contains(active) ? active.dataset.sproutFocus : "";
  const selection = active?.type === "text" ? [active.selectionStart, active.selectionEnd] : null;
  const scroll = new Map([...root.querySelectorAll("[data-sprout-scroll]")].map(e => [e.dataset.sproutScroll, [e.scrollTop, e.scrollLeft]]));
  const fragment = doc.createDocumentFragment();
  for (const [name, info] of [...model.views].sort((a,b) => a[1].layer - b[1].layer)) {
    const section = doc.createElement("section");
    section.dataset.sproutScreen = name;
    section.setAttribute("aria-label", name);
    section.append(makeNode(doc, name, info.view, emit, true, ""));
    fragment.append(section);
  }
  root.replaceChildren(fragment);
  for (const el of root.querySelectorAll("[data-sprout-scroll]")) {
    const old = scroll.get(el.dataset.sproutScroll);
    if (old) { el.scrollTop = old[0]; el.scrollLeft = old[1]; }
  }
  if (focus) {
    const found = [...root.querySelectorAll("[data-sprout-focus]")].find(el => el.dataset.sproutFocus === focus);
    if (found) {
      found.focus({preventScroll:true});
      if (selection && found.type === "text") found.setSelectionRange(...selection);
    }
  }
}

/** Mount actual Wasm, with injected Storage, source and screen surface.
 * Explicit step mode is shared by the browser and the Node/Wasm oracle.
 * No global state, dynamic JavaScript evaluation or arbitrary URL import.
 */
export async function screenScene({instantiate, source, startup, game, storage, root, onError = () => {}, onFrame = () => {}}) {
  if (typeof startup !== "string" || new TextEncoder().encode(startup).length > MAX_BROWSER_BYTES) fail("Invalid browser scene startup");
  const model = new ScreenSceneModel();
  let events = [], held = [], disposed = false, fault = "", lastFrame = 0;
  let frameTimes = [];
  const emit = event => {
    if (events.length >= MAX_EVENTS) fail("Too many screen events before a frame");
    events.push(event);
  };
  const problem = why => { fault ||= String(why); onError(fault); };
  const calls = new Map([
    ["sprout.scene.start", textFunction(input => { if (input !== "") fail("Unexpected startup argument"); return startup; })],
    ["sprout.scene.input", textFunction(input => {
      if (input !== "") fail("Unexpected input argument");
      const next = {x:0, y:0, held, screen_events:events};
      events = [];
      return JSON.stringify(next);
    })],
    ["sprout.scene.frame", textFunction(text => {
      const frame = JSON.parse(text);
      if (!Number.isSafeInteger(frame.frame) || frame.frame !== lastFrame + 1) fail("Noncontiguous browser scene frame");
      lastFrame = frame.frame;
      if (model.apply(frame.screens) && root) render(root, model, emit);
      onFrame(frame);
      return "ok";
    })],
    ["sprout.scene.error", textFunction(why => { problem(why); return "ok"; })],
  ]);
  const wasm = await instantiate(source, {functions: browserFunctions(calls, gameSaveFunctions(game, storage, textFunction, bulkFunctions))});
  try {
    if (wasm.callExport("start") !== 1) fail(fault || "Could not start browser scene");
  } catch (error) {
    try { wasm.callExport("stop"); } finally { wasm.dispose(); }
    throw error;
  }
  return {
    model,
    event: emit,
    hold: actions => { held = [...actions]; },
    step: (seconds = 1 / 60) => {
      if (disposed || fault) return false;
      const before = performance.now();
      try {
        if (wasm.callExport("advance", seconds) !== 1) {
          problem(fault || "Browser scene failed to advance");
          return false;
        }
      } catch (error) {
        problem(error.message);
        return false;
      }
      if (frameTimes.length < 4096) frameTimes.push(performance.now() - before);
      return true;
    },
    timings: () => [...frameTimes],
    fault: () => fault,
    dispose: () => {
      if (disposed) return;
      disposed = true;
      try { wasm.callExport("stop"); }
      finally { wasm.dispose(); if (root) root.replaceChildren(); }
    },
  };
}

/** Load one same-origin, bounded export startup file without unbounded text or
 * cross-origin fetches. The export manifest includes its SHA-256 separately.
 */
export async function fetchScene(url) {
  const response = await fetch(url, {redirect:"error", mode:"same-origin"});
  if (!response.ok || !response.body) fail("Cannot fetch browser scene startup");
  const reader = response.body.getReader();
  let bytes = 0;
  const decoder = new TextDecoder("utf-8", {fatal:true});
  let text = "";
  try {
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > MAX_BROWSER_BYTES) fail("Browser scene startup exceeds 1 MiB");
      text += decoder.decode(value, {stream:true});
    }
    text += decoder.decode();
    return text;
  } finally { await reader.cancel(); reader.releaseLock(); }
}

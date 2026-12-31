/** Copy alongside the extracted scene ZIP, then use Node to execute the real
 * compiled guest. The standard Storage-shaped adapter is injected; this
 * verifies the Wasm host path, not physical browser storage or rendering.
 */
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {instantiate} from "./sprout.mjs";
import {screenScene, ScreenSceneModel} from "./sprout-screen-scene.mjs";

const startup = await readFile(new URL("./sprout-scene.json", import.meta.url), "utf8");
const game = "org.sprout.game.sprout-screens-demo";
const storage = new Map();
let denied = false;
const host = {getItem: key => storage.get(key) ?? null,
  setItem: (key, value) => { if (denied) throw Error("Injected quota failure"); storage.set(key, value); }};
const fields = v => Object.fromEntries((v.set ?? []).map(s => Object.entries(s)[0]));
const find = (v, key) => v.key === key ? v :
  (v.items ?? []).map(x => find(x, key)).find(Boolean);
const text = v => [fields(v).Text ?? "", ...(v.items ?? []).map(text)].join(" ");
let logs = [], last = null;
const session = () => screenScene({instantiate, startup, game, storage:host,
  onFrame: frame => { last = frame; logs.push(...frame.logs); }});
function view(app, name) {
  const found = app.model.views.get(name)?.view;
  assert(found, "missing " + name);
  return found;
}
function step(app) { assert(app.step(), app.fault()); }
function press(app, name, key, entered = "") {
  const node = find(view(app, name), key);
  assert(node);
  const event = fields(node).Sends;
  assert(event && fields(node).Enabled !== false);
  app.event({screen:name, note:event, entered, element:"", closed:false});
  step(app);
}
function coins(app, value) { assert.equal(fields(find(view(app, "market"), "coins")).Text, value + " coins"); }

const begin = performance.now();
let app = await session();
let mark;
try {
  step(app);
  mark = performance.now() - begin;
  assert.equal(last.entities, 8);
  assert.match(text(view(app,"welcome")), /Winter harvest — Fresh produce from Fern Terrace/);
  assert.match(text(view(app,"welcome")), /Seeds/);
  press(app,"welcome","begin");
  coins(app,20);
  press(app,"market","name",JSON.stringify("Ada"));
  assert.match(text(view(app,"market")), /Market for Ada/);
  press(app,"market","Seeds"); coins(app,17);
  press(app,"market","save");
  const key = `sprout/slots/v1/${game}/data/market`;
  const saved = storage.get(key);
  assert(saved && saved.includes("Ada"));
  press(app,"market","Seeds"); coins(app,14);
  denied = true; logs = [];
  press(app,"market","save");
  denied = false;
  assert.equal(storage.get(key), saved);
  assert(logs.some(l => l.level === "Error"), "quota failure not reported");
  app.dispose();
  app = await session();
  step(app); press(app,"welcome","begin");
  coins(app,20);
  press(app,"market","load"); coins(app,17);
  assert.match(text(view(app,"market")), /Market for Ada/);
  const old = app.model.views.get("market");
  assert.throws(() => app.model.apply([{Change:["market",[{Set:[[999],[]]}]]}]));
  assert.equal(app.model.views.get("market"), old);
  for (let i=0;i<120;i++) step(app);
  const times = app.timings().sort((a,b)=>a-b);
  console.log(JSON.stringify({ok:true, entities:last.entities, firstFrameMs:mark, frames:times.length,
    p50:times[Math.floor(times.length*.5)],p99:times[Math.min(times.length-1,Math.floor(times.length*.99))],
    savedBytes:new TextEncoder().encode(saved).length}));
} finally { app.dispose(); }

// A partially applied diff and a world-only element must not publish.
const model = new ScreenSceneModel();
const button = {kind:"Button",key:"x",set:[{Text:"X"}],items:[]};
model.apply([{Open:["one",0,{kind:"Column",key:"",set:[],items:[button]}]}]);
const original = model.views.get("one");
assert.throws(() => model.apply([{Change:["one",[
  {Set:[[0],[{Text:"Y"}]]}, {Whole:[[5],button]}
]]}]));
assert.equal(model.views.get("one"),original);
assert.throws(() => model.apply([{Open:["bad",2,{kind:"Camera",set:[],items:[]}]}]));
assert(!model.views.has("bad"));
model.apply([{Change:["one",[{Items:[[],[{New:{...button,key:"y"}},{Old:0}]]}]]}]);
assert.equal(model.views.get("one").view.items[1].key,"x");

// A setting not implemented by this profile is never silently discarded.
assert.throws(() => model.apply([{Open:["picture",0,{...button,set:[{Picture:"art/icon.png"}]}]}]));
assert(!model.views.has("picture"));
// Reject an object masquerading as the named enum rather than guessing shape.
assert.throws(() => model.apply([{Open:{name:"invalid",layer:0,view:button}}]));
assert(!model.views.has("invalid"));

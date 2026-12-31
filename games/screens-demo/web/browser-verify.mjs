/** Run the actual exported index.html on its temporary HTTP origin. All game
 * code is in the original Wasm; only this verification module is injected. */
const key = 'sprout/slots/v1/org.sprout.game.sprout-screens-demo/data/market';
const require = (condition, why) => { if (!condition) throw Error(why); };
async function until(predicate, why, timeout = 10000) {
  const deadline = performance.now() + timeout;
  for (;;) {
    if (predicate()) return;
    if (performance.now() > deadline) throw Error(typeof why === "function" ? why() : why);
    await new Promise(resolve => setTimeout(resolve, 16));
  }
}
const text = (doc, key) => doc.querySelector(`[data-sprout-key="${key}"]`)?.textContent;
const click = (doc, key) => {
  const button = doc.querySelector(`button[data-sprout-key="${key}"]`);
  require(button && !button.disabled, `missing enabled button ${key}`);
  button.click();
};
async function load(frame) {
  const previous = frame.contentWindow?.sproutMarket?.app;
  frame.src = './index.html';
  await until(() => {
    const mounted = frame.contentWindow?.sproutMarket;
    return mounted && mounted.app !== previous && frame.contentDocument.querySelector('[data-sprout-key="begin"]');
  }, () => `market did not mount: ${frame.contentDocument?.querySelector('#status')?.textContent}`);
  return frame.contentWindow.sproutMarket;
}
async function market(doc) {
  require(doc.querySelector('main').textContent.includes('Winter harvest — Fresh produce from Fern Terrace'), 'typed and ordinary data not reflected');
  require(doc.querySelector('main').textContent.includes('Seeds'), 'authored ware list missing');
  click(doc, 'begin');
  await until(() => text(doc,'coins') === '20 coins', 'market startup resources not initialized');
}
export async function verify() {
  const frame = document.createElement('iframe');
  frame.style.cssText = 'width:900px;height:720px;border:0';
  document.body.append(frame);
  const store = localStorage;
  store.removeItem(key);
  let originalSetItem, proto;
  try {
    const first = await load(frame);
    let doc = frame.contentDocument;
    await market(doc);
    const name = doc.querySelector('input[data-sprout-key="name"]');
    require(name?.getAttribute('aria-label') === 'Your name', 'input lacks accessible name');
    name.focus(); name.value = 'Ada'; name.setSelectionRange(3,3);
    name.dispatchEvent(new frame.contentWindow.Event('input', {bubbles:true}));
    await until(() => doc.querySelector('main').textContent.includes('Market for Ada'), 'typed event did not reach actual game');
    require(doc.activeElement?.dataset.sproutKey === 'name' && doc.activeElement.selectionStart === 3, 'focus/caret lost after scene patch');
    click(doc,'Seeds');
    await until(() => text(doc,'coins') === '17 coins', 'purchase did not update game');
    click(doc,'save');
    await until(() => store.getItem(key) !== null, 'browser Storage did not receive checkpoint');
    const saved = store.getItem(key);
    require(saved.includes('Ada'), 'saved game lost customer identity');
    click(doc,'Seeds');
    await until(() => text(doc,'coins') === '14 coins', 'second purchase did not update game');
    // Force precisely the underlying Storage write to fail, not the game or
    // guest adapter. The previously committed real browser storage is kept.
    proto = frame.contentWindow.Storage.prototype;
    originalSetItem = proto.setItem;
    proto.setItem = function(k,v) {
      if (k === key) throw new frame.contentWindow.DOMException('Injected quota', 'QuotaExceededError');
      return originalSetItem.call(this,k,v);
    };
    click(doc,'save');
    await until(() => doc.querySelector('#status').textContent.startsWith('slot market:'), 'refused write was not surfaced');
    require(store.getItem(key) === saved, 'failed save replaced previous checkpoint');
    proto.setItem = originalSetItem; originalSetItem = null;
    const firstMs = first.firstFrameMs;
    const fresh = await load(frame);
    doc = frame.contentDocument;
    await market(doc);
    click(doc,'load');
    await until(() => text(doc,'coins') === '17 coins', 'fresh page did not restore saved game');
    require(doc.querySelector('main').textContent.includes('Market for Ada'), 'fresh page lost saved owner');
    await until(() => fresh.app.timings().length >= 120, 'browser did not produce 120 frames', 20000);
    const times = fresh.app.timings().sort((a,b) => a-b);
    return JSON.stringify({browser:navigator.userAgent,firstFrameMs:firstMs,restoredFirstFrameMs:fresh.firstFrameMs,
      frames:times.length,p50Ms:times[Math.floor(times.length*.5)],p99Ms:times[Math.min(times.length-1,Math.floor(times.length*.99))],
      savedBytes:new TextEncoder().encode(saved).length,verified:'actual index.html, data, authored entities, UI interaction, real localStorage, quota refusal and fresh-page load'});
  } finally {
    if (originalSetItem) proto.setItem = originalSetItem;
    frame.contentWindow?.sproutMarket?.app.dispose();
    frame.remove(); store.removeItem(key);
  }
}

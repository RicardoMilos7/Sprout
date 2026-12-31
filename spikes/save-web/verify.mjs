import {instantiate} from './saves.mjs';
import {gameSaveFunctions} from './save-slots.mjs';
import {textFunction} from './interop.mjs';

const game = 'org.sprout.game.browser-saves';
const progress = `sprout/slots/v1/${game}/data/checkpoint`;
const prefs = `sprout/slots/v1/${game}/config/player`;
const campaign = `sprout/slots/v1/${game}/data/campaign`;
function expect(condition, message) { if (!condition) throw new Error(message); }

export async function verify() {
  // The verifier runs in its own temporary origin and touches only its three keys.
  const storage = globalThis.localStorage;
  storage.removeItem(progress); storage.removeItem(prefs); storage.removeItem(campaign);
  async function launch(action, functions = gameSaveFunctions(game, storage, textFunction), method = 'checkpoint') {
    const app = await instantiate(undefined, {functions});
    try { return app.callExport(method, action); }
    finally { app.dispose(); }
  }
  try {
    for (const bad of ['', 'org..game', 'org.game/other', 'org.game\n']) {
      let refused = false;
      try { gameSaveFunctions(bad, storage, textFunction); } catch { refused = true; }
      expect(refused, 'invalid namespace accepted');
    }
    expect(await launch(0) === -1, 'missing slot must not be a successful load');
    expect(await launch(1) === 3711, 'failed to save 37 seeds and volume 11');
    const old = storage.getItem(progress), settings = storage.getItem(prefs);
    expect(old && settings && old !== settings, 'progress and settings must be separate');
    expect(await launch(0) === 3711, 'fresh Wasm instance did not resume both values');
    const denied = gameSaveFunctions('org.sprout.other', storage, textFunction);
    expect(await launch(2, denied) === -1, 'a game cannot use another namespace');
    const full = {getItem: k => storage.getItem(k), setItem() { throw new DOMException('Full', 'QuotaExceededError'); }};
    expect(await launch(2, gameSaveFunctions(game, full, textFunction)) === -1, 'quota error was hidden');
    expect(storage.getItem(progress) === old && storage.getItem(prefs) === settings, 'failed save replaced old data');
    const damaged = old.replace('"value":"37"', '"value":"99"');
    expect(damaged !== old, 'bad fixture: progress field not located');
    storage.setItem(progress, damaged);
    expect(await launch(0) === -2, 'did not reject modified save with stale checksum');
    expect(storage.getItem(progress) === damaged && storage.getItem(prefs) === settings, 'load wrote to storage');
    const own = gameSaveFunctions(game, storage, textFunction);
    expect(await launch(1, own, 'campaign_checkpoint') === 42, 'failed to save readable campaign');
    const readable = storage.getItem(campaign);
    const envelope = JSON.parse(readable);
    expect(readable.includes('\n  '), 'campaign is not pretty JSON');
    expect(envelope.slot_notes.unix_seconds > 0, 'campaign has no publication date');
    expect(envelope.slot_notes.values[0].value === 'winter', 'campaign lost its title');
    expect(envelope.slot_notes.picture.rgba.join(',') === '21,77,201,255', 'campaign lost its chosen picture');
    expect(await launch(0, own, 'campaign_checkpoint') === 42, 'fresh Wasm did not restore readable campaign');
    expect(await launch(1, gameSaveFunctions(game, full, textFunction), 'campaign_checkpoint') === -1,
      'readable campaign quota failure was hidden');
    expect(storage.getItem(campaign) === readable, 'failed campaign save replaced old data');
    storage.setItem(campaign, readable.replace('winter', 'summer'));
    expect(await launch(0, own, 'campaign_checkpoint') === -2, 'readable index checksum not checked by the loader');
    expect(storage.getItem(progress) === damaged && storage.getItem(prefs) === settings,
      'campaign operation touched another slot');
    return 'Web Storage: fresh Wasm restores legacy and readable campaign, date/title/RGBA preview; missing, cross-game, quota and payload/index corruption rejected';
  } finally { storage.removeItem(progress); storage.removeItem(prefs); storage.removeItem(campaign); }
}

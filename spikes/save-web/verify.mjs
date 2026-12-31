import {instantiate} from './saves.mjs';
import {gameSaveFunctions} from './save-slots.mjs';
import {textFunction} from './interop.mjs';
import {bulkFunctions} from './bulk.mjs';

const game = 'org.sprout.game.browser-saves';
const progress = `sprout/slots/v1/${game}/data/checkpoint`;
const prefs = `sprout/slots/v1/${game}/config/player`;
const campaign = `sprout/slots/v1/${game}/data/campaign`;
const large = `sprout/slots/v1/${game}/data/large`;
function expect(condition, message) { if (!condition) throw new Error(message); }

export async function verify() {
  // The verifier runs in its own temporary origin and touches only its three keys.
  const storage = globalThis.localStorage;
  storage.removeItem(progress); storage.removeItem(prefs); storage.removeItem(campaign);
  async function launch(action, functions = gameSaveFunctions(game, storage, textFunction, bulkFunctions), method = 'checkpoint') {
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
    const denied = gameSaveFunctions('org.sprout.other', storage, textFunction, bulkFunctions);
    expect(await launch(2, denied) === -1, 'a game cannot use another namespace');
    const full = {getItem: k => storage.getItem(k), setItem() { throw new DOMException('Full', 'QuotaExceededError'); }};
    expect(await launch(2, gameSaveFunctions(game, full, textFunction, bulkFunctions)) === -1, 'quota error was hidden');
    expect(storage.getItem(progress) === old && storage.getItem(prefs) === settings, 'failed save replaced old data');
    const damaged = old.replace('"value":"37"', '"value":"99"');
    expect(damaged !== old, 'bad fixture: progress field not located');
    storage.setItem(progress, damaged);
    expect(await launch(0) === -2, 'did not reject modified save with stale checksum');
    expect(storage.getItem(progress) === damaged && storage.getItem(prefs) === settings, 'load wrote to storage');
    const own = gameSaveFunctions(game, storage, textFunction, bulkFunctions);
    expect(await launch(1, own, 'campaign_checkpoint') === 42, 'failed to save readable campaign');
    const readable = storage.getItem(campaign);
    const envelope = JSON.parse(readable);
    expect(readable.includes('\n  '), 'campaign is not pretty JSON');
    expect(envelope.slot_notes.unix_seconds > 0, 'campaign has no publication date');
    expect(envelope.slot_notes.values[0].value === 'winter', 'campaign lost its title');
    expect(envelope.slot_notes.picture.rgba.join(',') === '21,77,201,255', 'campaign lost its chosen picture');
    expect(await launch(0, own, 'campaign_checkpoint') === 42, 'fresh Wasm did not restore readable campaign');
    expect(await launch(1, gameSaveFunctions(game, full, textFunction, bulkFunctions), 'campaign_checkpoint') === -1,
      'readable campaign quota failure was hidden');
    expect(storage.getItem(campaign) === readable, 'failed campaign save replaced old data');
    storage.setItem(campaign, readable.replace('winter', 'summer'));
    expect(await launch(0, own, 'campaign_checkpoint') === -2, 'readable index checksum not checked by the loader');
    expect(storage.getItem(progress) === damaged && storage.getItem(prefs) === settings,
      'campaign operation touched another slot');
    // Old mounted hosts still support small legacy calls. New guests read
    // old keys without version conversion; there is no fallback after a
    // multipart transfer has already begun.
    const oldHost = gameSaveFunctions(game, storage, textFunction);
    expect(await launch(1, oldHost) === 3711 && await launch(0, oldHost) === 3711, 'legacy host regression');
    expect(await launch(0, own) === 3711, 'new transport did not read an old key');

    // Use a bounded in-memory Storage lookalike for the multi-MiB test.
    // The real origin quota is implementation-specific; do not claim that
    // Web Storage always admits a large campaign.
    const values = new Map(), enc = new TextEncoder();
    const memory = {
      getItem: key => values.get(key) ?? null,
      setItem(key, value) {
        if (enc.encode(value).length > 4 * 1024 * 1024) throw new DOMException('Full', 'QuotaExceededError');
        values.set(key, value);
      },
    };
    const transfer = gameSaveFunctions(game, memory, textFunction, bulkFunctions);
    expect(await launch(0, transfer, 'large_checkpoint') === -1, 'missing multipart slot accepted');
    expect(await launch(1, transfer, 'large_checkpoint') === 1, 'failed >1MiB Stage save');
    const before = values.get(large);
    expect(enc.encode(before).length > 2 * 1024 * 1024, 'test did not cross the old 1MiB limit');
    expect(await launch(0, transfer, 'large_checkpoint') === 1, 'fresh Wasm multipart read changed UTF-8 data');
    const fullMemory = {getItem: key => memory.getItem(key), setItem() { throw new DOMException('Full', 'QuotaExceededError'); }};
    expect(await launch(1, gameSaveFunctions(game, fullMemory, textFunction, bulkFunctions), 'large_checkpoint') === -1,
      'large quota error hidden');
    expect(values.get(large) === before, 'failed large commit overwrote old bytes');
    const partial = await instantiate(undefined, {functions: transfer});
    try {
      expect(partial.callExport('partial_upload', 0) === 1, 'abandoned upload not cancelled');
      expect(values.get(large) === before, 'abandoned transfer published');
      expect(partial.callExport('partial_upload', 1) === 1, 'incomplete commit not rejected');
      expect(values.get(large) === before, 'incomplete transfer published');
      // One live transfer is allowed: succeeding in this SAME instance
      // proves the previous two cancelled handles released their quota.
      expect(partial.callExport('large_checkpoint', 0) === 1, 'cancelled transfer retained host quota');
    } finally { partial.dispose(); }
    const deniedLarge = gameSaveFunctions('org.sprout.other', memory, textFunction, bulkFunctions);
    expect(await launch(1, deniedLarge, 'large_checkpoint') === -1 && values.size === 1 && values.get(large) === before,
      'multipart upload crossed namespaces');
    expect(await launch(1, gameSaveFunctions(game, memory, textFunction), 'large_checkpoint') === -1,
      'old host silently accepted oversize');
    expect(values.get(large) === before, 'legacy failed write changed data');
    values.set(large, 'x'.repeat(8 * 1024 * 1024 + 1));
    expect(await launch(0, transfer, 'large_checkpoint') === -1, 'oversize stored value accepted');
    return 'Web Storage: legacy and readable campaign restored in fresh Wasm, invalid namespaces/quota/checksums rejected; bounded storage: >2MiB UTF-8 Stage save restored, partial/cancelled transfers and cross-game access refused';

  } finally { storage.removeItem(progress); storage.removeItem(prefs); storage.removeItem(campaign); }
}

const SLOT_BYTES = 8 * 1024 * 1024;
const HEADER_BYTES = 256;

// Check the exact UTF-8 length before allocating an encoded snapshot. Reject
// malformed UTF-16 rather than silently substituting replacement characters.
function boundedUtf8(text, maxBytes) {
  if (typeof text !== 'string' || text.length > maxBytes) throw new RangeError('Slot exceeds byte limit');
  let count = 0;
  for (const scalar of text) {
    const n = scalar.codePointAt(0);
    if (n >= 0xd800 && n <= 0xdfff) throw new TypeError('Invalid slot UTF-16');
    count += n <= 0x7f ? 1 : n <= 0x7ff ? 2 : n <= 0xffff ? 3 : 4;
    if (count > maxBytes) throw new RangeError('Slot exceeds byte limit');
  }
  return count;
}

/** Grant only this game's synchronous storage capabilities, not the entire origin.
 * textFunction and bulkFunctions are the official Carrot browser adapters.
 * The multipart transport allows 8 MiB UTF-8 payloads, not an 8 MiB storage
 * guarantee: an origin's Web Storage quota may be smaller. The old key and
 * small text operations remain compatible with older mounted guests.
 */
export function gameSaveFunctions(game, storage, textFunction, bulkFunctions) {
  if (typeof game !== 'string' || game.length > 128 || !/^[a-z0-9]+(?:[.-][a-z0-9]+)*$/.test(game) || /[^a-z0-9.-]/.test(game)) {
    throw new TypeError('Expected a stable, lowercase game namespace');
  }
  if (typeof textFunction !== 'function') throw new TypeError('A javascript textFunction adapter is required');
  function split(message) {
    const first = message.indexOf('\n');
    const second = message.indexOf('\n', first + 1);
    const third = message.indexOf('\n', second + 1);
    if (first < 1 || second <= first || third <= second || message.slice(0, first) !== game) {
      throw new TypeError('Invalid game save namespace');
    }
    const area = message.slice(first + 1, second);
    const slot = message.slice(second + 1, third);
    if ((area !== 'data' && area !== 'config') || slot.length > 48 || !/^[a-z0-9]/.test(slot) || /[^a-z0-9_-]/.test(slot)) {
      throw new TypeError('Invalid game save key');
    }
    return ['sprout/slots/v1/' + game + '/' + area + '/' + slot, message.slice(third + 1)];
  }
  function store(key, value, byteLength) {
    if (!value) throw new TypeError('Empty slot');
    if (byteLength === undefined) boundedUtf8(value, SLOT_BYTES);
    else if (byteLength > SLOT_BYTES) throw new RangeError('Slot exceeds byte limit');
    // setItem either replaces the old value or throws, e.g. for quota.
    storage.setItem(key, value);
  }
  const functions = new Map([
    ['sprout.slot.read', textFunction(message => {
      const [key, rest] = split(message);
      if (rest !== '') throw new TypeError('Unexpected bytes in read');
      const value = storage.getItem(key) ?? '';
      boundedUtf8(value, 1024 * 1024);
      return value;
    })],
    ['sprout.slot.write', textFunction(message => {
      const [key, value] = split(message);
      store(key, value);
      return 'ok';
    })],
  ]);
  if (bulkFunctions !== undefined) {
    if (typeof bulkFunctions !== 'function') throw new TypeError('Invalid bulk adapter');
    const decoder = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true});
    const encoder = new TextEncoder();
    const multipart = bulkFunctions('sprout.slot', {
      maxBytes: SLOT_BYTES + HEADER_BYTES,
      maxTransfers: 1,
      receive(bytes) {
        const message = decoder.decode(bytes);
        const [key, value] = split(message);
        // split proved the routing header is ASCII, so its UTF-16 length
        // is exactly its UTF-8 byte count. The decoder validated the rest.
        store(key, value, bytes.length - (message.length - value.length));
      },
      provide(selector, available) {
        if (selector.length > HEADER_BYTES) throw new RangeError('Invalid slot selector');
        const [key, rest] = split(decoder.decode(selector));
        if (rest !== '') throw new TypeError('Unexpected bytes in read');
        const value = storage.getItem(key) ?? '';
        boundedUtf8(value, Math.min(available, SLOT_BYTES));
        return encoder.encode(value);
      },
    });
    for (const [name, call] of multipart) functions.set(name, call);
  }
  return functions;
}

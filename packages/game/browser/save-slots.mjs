/** Grant this game two synchronous storage capabilities, not the entire web origin.
 * textFunction is the official Carrot javascript/browser/interop.mjs adapter.
 * Supply your page's Storage; do not grant an untrusted game an arbitrary prefix.
 */
export function gameSaveFunctions(game, storage, textFunction) {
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
  // setItem either replaces the old value or throws (for quota/disabled storage).
  return new Map([
    ['sprout.slot.read', textFunction(message => {
      const [key, rest] = split(message);
      if (rest !== '') throw new TypeError('Unexpected bytes in read');
      return storage.getItem(key) ?? '';
    })],
    ['sprout.slot.write', textFunction(message => {
      const [key, value] = split(message);
      if (!value) throw new TypeError('Empty slot');
      storage.setItem(key, value);
      return 'ok';
    })],
  ]);
}

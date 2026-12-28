import {instantiate} from './rows.mjs';

export async function verify() {
  const instance = await instantiate();
  try {
    const inline = instance.callExport('rows_report', 0);
    const requestedPool = instance.callExport('rows_report', 4);
    if (inline !== 122430 || requestedPool !== inline) {
      throw new Error(`expected 12 growth, 24 heat, 30 harvest and zero native batches; got ${inline}, ${requestedPool}`);
    }
    return 'Browser Stage: 12 growth, 24 heat, 30 harvest; identical inline and four-worker-requested results, zero native batches.';
  } finally { instance.dispose(); }
}

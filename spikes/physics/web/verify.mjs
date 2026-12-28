import {instantiate} from './boxes.mjs';

function expect(condition, message) { if (!condition) throw new Error(message); }

export async function verify() {
  const page = await instantiate();
  try {
    const low = ticks => page.callExport('lowest', ticks);
    const heights = [0, 20, 120].map(low);
    expect(heights[0] === 4, `the boxes start at ${heights[0]} m`);
    expect(heights[1] > 3.4 && heights[1] < 3.5, `after 20 ticks: ${heights[1]} m`);
    expect(heights[2] > 0.44 && heights[2] < 0.56, `after 120 ticks: ${heights[2]} m`);
    expect(page.callExport('sleeping', 20) === 0, 'a falling box sleeps');
    expect(page.callExport('sleeping', 240) === 8, 'a settled box does not sleep');
    expect(low(20) === heights[1], 'a second run differs from the first');
    expect(page.callExport('refuses', 65) === 1, 'too many boxes were accepted');
    // The largest scene, again and again: memory must come back after each run.
    const started = performance.now();
    for (let i = 0; i < 20; i++) low(600);
    const ms = (performance.now() - started) / (20 * 600);
    return `Jolt in the page: 4 m, ${heights[1].toFixed(4)} m at tick 20, ${heights[2].toFixed(4)} m at tick 120, 8/8 asleep; ${ms.toFixed(4)} ms a step`;
  } finally { page.dispose(); }
}

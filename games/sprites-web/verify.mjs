// Host glue only: await official WebGPU request tickets. Carrot renders and
// verifies all 512 pixels. A missing adapter is not a successful pixel test.
import {instantiate} from "./sprout.mjs";
export async function verify() {
  const canvas = document.querySelector("canvas") ?? document.body.appendChild(document.createElement("canvas"));
  canvas.width = 32; canvas.height = 16;
  const output = [], errors = [], decoder = new TextDecoder();
  const app = await instantiate(undefined, {
    webgpu: {canvases:{sprout:canvas}},
    stdout: bytes => output.push(decoder.decode(bytes)), stderr: bytes => errors.push(decoder.decode(bytes)),
  });
  try {
    if (app.run() !== 0) throw new Error("Wasm entry point failed");
    let ticket = app.callExport("begin"), turns=0;
    while (ticket > 0) {
      if (++turns > 6) throw new Error("unexpected WebGPU phase");
      if (await app.waitTask(ticket) !== 1) throw new Error("WebGPU promise failed");
      ticket = app.callExport("advance");
    }
    const report = output.join("").trim();
    if (ticket !== 0 || turns !== 6 || !report.includes("512 exact pixels") || errors.join("")) {
      throw new Error("WebGPU oracle failed: " + JSON.stringify({ticket,turns,report,errors}));
    }
    // Snapshot synchronously: the browser may recycle the drawing buffer
    // on the next animation frame. A successful present code is not enough.
    const copy=document.createElement("canvas");
    copy.width=32;copy.height=16;
    const two=copy.getContext("2d",{willReadFrequently:true});
    two.drawImage(canvas,0,0);
    const bytes=two.getImageData(0,0,32,16).data;
    for(let y=0;y<16;y++) for(let x=0;x<32;x++) {
      const expected=x>=8 && x<12 && y>=6 && y<8 ? [204,34,85,255]
        : x>=2 && x<18 && y>=4 && y<10 ? [51,204,102,255] : [16,32,48,255];
      for(let c=0;c<4;c++)
        if(Math.abs(bytes[(32*y+x)*4+c]-expected[c])>1)
          throw new Error(`presented canvas mismatch at ${x},${y}, channel ${c}`);
    }
    return report + "; 512 canvas pixels within one code value";
  } finally {try {app.callExport("close");} finally {app.dispose();}}
}

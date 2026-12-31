// Node exercises the actual browser-target module using its WebSocket API.
import { readFile } from "node:fs/promises";
import { playProof } from "./proof.mjs";
const source = await readFile(new URL("./sprout.wasm", import.meta.url));
console.log(await playProof(process.argv[2], source));

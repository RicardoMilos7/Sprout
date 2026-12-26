# Input event trace

Run from the root workspace with `carrot run games/input-demo`: a real
physical-key event moves left, while a press followed by release in the
same frame still reports the serve action. Expected output:

```
move=-1; serve edge=true
```

The same deterministic harness runs under `carrot run games/input-demo
--target wasm32-browser` with the browser Wasm runner. No OS hardware
events, window, GPU or JavaScript callback are needed to replay this trace.

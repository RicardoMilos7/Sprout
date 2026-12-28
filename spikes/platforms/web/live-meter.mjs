// Test-only, nonallocating pass-through on a live render thread. A successful
// offline decode or a BufferSource 'ended' event does not satisfy this oracle.
class Meter extends AudioWorkletProcessor {
    constructor() {
        super();
        this.first = -1; this.last = -1; this.nonzero = 0; this.peak = 0; this.reported = false;
    }
    process(inputs, outputs) {
        const input = inputs[0]?.[0], out = outputs[0][0];
        if (input) {
            out.set(input);
            for (let i = 0; i < input.length; i++) {
                const v = Math.abs(input[i]);
                if (v > 0.0001) {
                    const frame = currentFrame + i;
                    if (this.first < 0) this.first = frame;
                    this.last = frame; this.nonzero++; this.peak = Math.max(this.peak, v);
                }
            }
        }
        // Three silent quanta after signal, not a timer or merely a start.
        if (!this.reported && this.last >= 0 && currentFrame - this.last > out.length * 3) {
            this.reported = true;
            this.port.postMessage({first: this.first, last: this.last, nonzero: this.nonzero, peak: this.peak});
        }
        return true;
    }
}
registerProcessor("sprout-live-meter", Meter);

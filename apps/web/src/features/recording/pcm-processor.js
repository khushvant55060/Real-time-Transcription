/* global AudioWorkletProcessor, registerProcessor, sampleRate */
class PcmProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 24000;
    this.cursor = 0;
    this.out = [];
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel) return true;
    for (let index = 0; index < channel.length; index += 1) {
      this.cursor += 1;
      if (this.cursor >= this.ratio) {
        this.cursor -= this.ratio;
        this.out.push(channel[index]);
      }
    }
    const frame = Math.round(24000 * 0.1);
    while (this.out.length >= frame) {
      const slice = this.out.splice(0, frame);
      const pcm = new Int16Array(slice.length);
      let sum = 0;
      for (let index = 0; index < slice.length; index += 1) {
        const sample = Math.max(-1, Math.min(1, slice[index]));
        sum += sample * sample;
        pcm[index] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
      }
      this.port.postMessage(
        {
          pcm: pcm.buffer,
          rms: Math.sqrt(sum / slice.length),
          frameMs: (slice.length / 24000) * 1000,
        },
        [pcm.buffer],
      );
    }
    return true;
  }
}

registerProcessor('pcm-processor', PcmProcessor);

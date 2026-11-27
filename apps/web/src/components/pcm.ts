/** Turn PCM16 mono into a WAV file in the browser. Nothing is uploaded. */

export function pcmToWav(chunks: Uint8Array[], sampleRate = 24000): Blob {
  const length = chunks.reduce((total, chunk) => total + chunk.length, 0);
  const buffer = new ArrayBuffer(44 + length);
  const view = new DataView(buffer);
  writeString(view, 0, 'RIFF');
  view.setUint32(4, 36 + length, true);
  writeString(view, 8, 'WAVE');
  writeString(view, 12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(view, 36, 'data');
  view.setUint32(40, length, true);
  const bytes = new Uint8Array(buffer);
  let offset = 44;
  chunks.forEach((chunk) => {
    bytes.set(chunk, offset);
    offset += chunk.length;
  });
  return new Blob([buffer], { type: 'audio/wav' });
}

function writeString(view: DataView, offset: number, value: string) {
  for (let index = 0; index < value.length; index += 1) {
    view.setUint8(offset + index, value.charCodeAt(index));
  }
}

/** Play PCM16 at the chosen speed. Resolves when playback ends. */
export async function playPcm(
  pcm: Uint8Array,
  sampleRate: number,
  speed: number,
  audio: AudioContext,
): Promise<void> {
  if (audio.state !== 'running') await audio.resume();
  const count = Math.floor(pcm.byteLength / 2);
  if (count === 0) return;
  const samples = new Int16Array(pcm.buffer, pcm.byteOffset, count);
  const buffer = audio.createBuffer(1, samples.length, sampleRate);
  const channel = buffer.getChannelData(0);
  for (let index = 0; index < samples.length; index += 1) {
    channel[index] = samples[index] / 32768;
  }
  const source = audio.createBufferSource();
  source.buffer = buffer;
  source.playbackRate.value = speed;
  source.connect(audio.destination);
  await new Promise<void>((resolve) => {
    source.onended = () => resolve();
    source.start();
  });
}

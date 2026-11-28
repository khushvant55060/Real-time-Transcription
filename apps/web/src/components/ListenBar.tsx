import { useEffect, useRef, useState } from 'react';

import { speechVoices, streamSpeech, type SpeechRequestBody } from '../lib/api';
import { ApiError } from '../lib/problem';
import { pcmToWav, playPcm } from './pcm';

type Frame = { seq: number; sampleRate: number; text: string; pcmBase64: string; done: boolean };

/** Play, pause is the player speed, and download. The voice is labeled as AI-generated. */
export function ListenBar({
  text,
  sessionId,
  defaultVoice = 'marin',
  defaultSpeed = 1,
  attached = false,
  pausedMessage = null,
}: {
  text?: string;
  sessionId?: string;
  defaultVoice?: string;
  defaultSpeed?: number;
  attached?: boolean;
  pausedMessage?: string | null;
}) {
  const [voices, setVoices] = useState<string[]>(['marin']);
  const [disclosure, setDisclosure] = useState('This voice is AI-generated.');
  const [voice, setVoice] = useState(defaultVoice);
  const [speed, setSpeed] = useState(defaultSpeed);
  const [active, setActive] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const stopRef = useRef(false);

  useEffect(() => {
    speechVoices()
      .then((catalog) => {
        setVoices(catalog.voices);
        setDisclosure(catalog.disclosure);
        if (catalog.voices.includes(defaultVoice)) setVoice(defaultVoice);
        else if (catalog.voices[0]) setVoice(catalog.voices[0]);
      })
      .catch(() => setDisclosure('This voice is AI-generated.'));
  }, [defaultVoice]);

  useEffect(() => {
    setSpeed(defaultSpeed);
  }, [defaultSpeed]);

  async function handlePlay() {
    const audio = new AudioContext();
    setBusy(true);
    setError(null);
    stopRef.current = false;
    try {
      await audio.resume();
      const frames = await readFrames(request(text, sessionId, voice, speed));
      if (frames.length === 0) {
        setError('There is no text to read yet.');
        return;
      }
      for (const frame of frames) {
        if (stopRef.current) break;
        setActive(frame.text);
        const pcm = Uint8Array.from(atob(frame.pcmBase64), (char) => char.charCodeAt(0));
        await playPcm(pcm, frame.sampleRate, speed, audio);
      }
      setActive('');
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not play this text.');
    } finally {
      setBusy(false);
      await audio.close();
    }
  }

  async function handleDownload() {
    setError(null);
    try {
      const frames = await readFrames(request(text, sessionId, voice, speed));
      const pcm = frames.map((frame) =>
        Uint8Array.from(atob(frame.pcmBase64), (char) => char.charCodeAt(0)),
      );
      const blob = pcmToWav(pcm, frames[0]?.sampleRate ?? 24000);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'vaaniflow.wav';
      link.click();
      URL.revokeObjectURL(url);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not download the audio.');
    }
  }

  return (
    <section
      className={attached ? '' : 'mt-6 rounded-2xl border border-line bg-paper px-4 py-3'}
      aria-label="Listen"
    >
      <div className="flex flex-wrap items-center gap-3">
        <button
          className="rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          type="button"
          disabled={busy || Boolean(pausedMessage)}
          onClick={() => void handlePlay()}
        >
          {busy ? 'Playing…' : 'Play'}
        </button>
        <button
          className="rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
          type="button"
          onClick={() => {
            stopRef.current = true;
          }}
        >
          Stop
        </button>
        <button
          className="rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
          type="button"
          disabled={Boolean(pausedMessage)}
          onClick={() => void handleDownload()}
        >
          Download audio
        </button>
        <label className="text-sm">
          Voice
          <select
            className="ml-2 rounded-lg border border-line-strong bg-card px-2 py-1"
            value={voice}
            onChange={(event) => setVoice(event.target.value)}
          >
            {voices.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Speed
          <input
            className="ml-2 w-20"
            type="range"
            min={0.75}
            max={1.5}
            step={0.05}
            value={speed}
            onChange={(event) => setSpeed(Number(event.target.value))}
          />
        </label>
      </div>
      <p className="mt-2 text-xs text-muted">
        {pausedMessage ?? `Reads the words as written. ${disclosure}`}
      </p>
      {active ? <p className="mt-2 text-sm">{active}</p> : null}
      {error ? (
        <p className="mt-2 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
    </section>
  );
}

function request(
  text: string | undefined,
  sessionId: string | undefined,
  voice: string,
  speed: number,
): SpeechRequestBody {
  if (sessionId) return { sessionId, voice, speed, version: 'edited' };
  return { text: text ?? '', voice, speed, version: 'edited' };
}

async function readFrames(body: SpeechRequestBody): Promise<Frame[]> {
  const response = await streamSpeech(body);
  const raw = await response.text();
  return raw
    .split('\n')
    .filter(Boolean)
    .map((line) => JSON.parse(line) as Frame);
}

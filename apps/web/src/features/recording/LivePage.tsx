import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { getSession, issueTicket } from '../../lib/api';
import { ApiError } from '../../lib/problem';
import type { Segment } from '../../lib/types';
import { SPEAK_CHOICES, recordingLanguage } from '../library/format';
import { dropThrough, framesAfter, saveFrame } from './buffer';
import { transition, type RecState } from './machine';
import { openLiveSocket, type LiveSocket, type ServerEvent } from './socket';
import { idleTurn, nextTurn, type TurnState } from './turns';

type Limits = { vadSilenceMs: number; maxUtteranceMs: number };

/** Microphone, timer, level, and the live transcript. */
export function LivePage() {
  const { sessionId = '' } = useParams();
  const navigate = useNavigate();
  const [state, setState] = useState<RecState>('idle');
  const [status, setStatus] = useState('Ready');
  const [adapter, setAdapter] = useState('');
  const [interim, setInterim] = useState('');
  const [phrases, setPhrases] = useState<Segment[]>([]);
  const [level, setLevel] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [languageMode, setLanguageMode] = useState('hinglish');
  const [error, setError] = useState<string | null>(null);
  const socketRef = useRef<LiveSocket | null>(null);
  const stateRef = useRef<RecState>('idle');
  const seqRef = useRef(0);
  const ackRef = useRef(0);
  const turnRef = useRef<TurnState>(idleTurn());
  const limitsRef = useRef<Limits>({ vadSilenceMs: 700, maxUtteranceMs: 25000 });
  const clockRef = useRef(0);
  const audioRef = useRef<{ context: AudioContext; stream: MediaStream } | null>(null);
  const closingRef = useRef(false);
  const pingRef = useRef<number | null>(null);
  const chainRef = useRef(Promise.resolve());

  useEffect(() => {
    let active = true;
    getSession(sessionId)
      .then((session) => {
        if (!active) return;
        setPhrases(session.segments);
        setLanguageMode(recordingLanguage(session.languageMode));
        if (session.status === 'interrupted') {
          stateRef.current = 'interrupted';
          setState('interrupted');
        }
      })
      .catch((caught: unknown) => {
        if (active)
          setError(caught instanceof ApiError ? caught.message : 'Could not open this recording.');
      });
    return () => {
      active = false;
      stopMedia();
      socketRef.current?.close();
    };
  }, [sessionId]);

  useEffect(() => {
    if (state !== 'recording') return undefined;
    const timer = window.setInterval(() => setElapsed((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [state]);

  function move(event: Parameters<typeof transition>[1]) {
    const current = stateRef.current;
    const next = transition(current, event);
    stateRef.current = next;
    setState(next);
  }

  async function handleStart() {
    setError(null);
    if (stateRef.current === 'error') {
      stateRef.current = 'idle';
      setState('idle');
    }
    move('start');
    setStatus('Connecting');
    const context = new AudioContext();
    try {
      await context.resume();
      await connect(false, context);
      move('ready');
      setStatus('Listening');
    } catch (caught) {
      void context.close();
      stopMedia();
      if (stateRef.current === 'connecting') move('fail');
      setError(startMessage(caught));
    }
  }

  async function connect(replay: boolean, context?: AudioContext) {
    stopMedia();
    const ticket = await issueTicket(sessionId);
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true },
    });
    const audio = context ?? new AudioContext();
    if (audio.state !== 'running') await audio.resume();
    await audio.audioWorklet.addModule(new URL('./pcm-processor.js', import.meta.url));
    const source = audio.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(audio, 'pcm-processor');
    source.connect(node);
    audioRef.current = { context: audio, stream };
    const socket = await openLiveSocket(ticket, handleEvent, () => {
      if (closingRef.current) return;
      if (stateRef.current !== 'recording' && stateRef.current !== 'paused') return;
      setStatus('Reconnecting');
      window.setTimeout(() => {
        connect(true).catch(() => {
          stateRef.current = 'interrupted';
          setState('interrupted');
          setError('The recording connection dropped. Press Start to try again.');
        });
      }, 1000);
    });
    socketRef.current = socket;
    socket.sendJson({ type: 'start', sessionId, languageMode, hintWords: [] });
    if (pingRef.current !== null) window.clearInterval(pingRef.current);
    pingRef.current = window.setInterval(() => socket.sendJson({ type: 'ping' }), 10000);
    node.port.onmessage = (
      message: MessageEvent<{ pcm: ArrayBuffer; rms: number; frameMs: number }>,
    ) => {
      chainRef.current = chainRef.current
        .then(() => sendFrame(message.data))
        .catch(() => undefined);
    };
    if (replay) {
      const pending = await framesAfter(sessionId, ackRef.current);
      pending.forEach((frame) => socket.sendAudio(frame.seq, frame.pcm));
      if (!closingRef.current) {
        stateRef.current = 'recording';
        setState('recording');
        setStatus('Listening');
      }
    }
  }

  async function sendFrame(frame: { pcm: ArrayBuffer; rms: number; frameMs: number }) {
    if (stateRef.current !== 'recording') return;
    clockRef.current += frame.frameMs;
    setLevel(Math.min(1, frame.rms * 4));
    seqRef.current += 1;
    const seq = seqRef.current;
    socketRef.current?.sendAudio(seq, frame.pcm);
    void saveFrame(sessionId, seq, frame.pcm).catch(() => undefined);
    const outcome = nextTurn(
      turnRef.current,
      frame.rms,
      frame.frameMs,
      clockRef.current,
      limitsRef.current.vadSilenceMs,
      limitsRef.current.maxUtteranceMs,
    );
    turnRef.current = outcome.state;
    if (outcome.commit) {
      socketRef.current?.sendJson({
        type: 'commit',
        startMs: Math.round(outcome.commit.startMs),
        endMs: Math.round(outcome.commit.endMs),
      });
    }
  }

  function commitOpenTurn() {
    if (!turnRef.current.speaking) return;
    socketRef.current?.sendJson({
      type: 'commit',
      startMs: Math.round(turnRef.current.startMs),
      endMs: Math.round(clockRef.current),
    });
    turnRef.current = idleTurn();
  }

  function handleEvent(event: ServerEvent) {
    if (event.type === 'ready' && event.limits) {
      limitsRef.current = event.limits;
      setAdapter(event.adapter ?? '');
    } else if (event.type === 'status') {
      setStatus(event.status === 'listening' ? 'Listening' : 'Saving');
    } else if (event.type === 'interim') {
      setInterim(event.text ?? '');
    } else if (event.type === 'final') {
      setInterim('');
      setPhrases((current) => [
        ...current,
        {
          id: event.segmentId ?? String(event.seq),
          seq: event.seq ?? current.length + 1,
          startMs: event.startMs ?? 0,
          endMs: event.endMs ?? 0,
          originalText: event.text ?? '',
          editedText: null,
          language: event.language ?? 'latin',
          version: 1,
        },
      ]);
    } else if (event.type === 'ack' && event.lastSeq !== undefined) {
      ackRef.current = event.lastSeq;
      void dropThrough(sessionId, event.lastSeq);
    } else if (event.type === 'error') {
      setError(event.message ?? 'The recording hit a problem.');
    } else if (event.type === 'closed' && event.reason === 'stopped') {
      stateRef.current = 'completed';
      setState('completed');
      navigate(`/library/${sessionId}`);
    } else if (event.type === 'closed') {
      stateRef.current = 'interrupted';
      setState('interrupted');
    }
  }

  function handlePause() {
    commitOpenTurn();
    move('pause');
    socketRef.current?.sendJson({ type: 'pause' });
    setStatus('Paused');
  }

  function handleResume() {
    move('resume');
    socketRef.current?.sendJson({ type: 'resume' });
    setStatus('Listening');
    void audioRef.current?.context.resume();
  }

  function handleStop() {
    closingRef.current = true;
    commitOpenTurn();
    move('stop');
    socketRef.current?.sendJson({ type: 'stop' });
    setStatus('Saving');
    stopMedia();
  }

  function stopMedia() {
    audioRef.current?.stream.getTracks().forEach((track) => track.stop());
    void audioRef.current?.context.close();
    audioRef.current = null;
  }

  const minutes = String(Math.floor(elapsed / 60)).padStart(2, '0');
  const seconds = String(elapsed % 60).padStart(2, '0');

  const canChooseLanguage = state === 'idle' || state === 'interrupted' || state === 'error';
  const showStart = canChooseLanguage;
  const showStop = state === 'recording' || state === 'paused' || state === 'stopping';

  return (
    <main id="main" className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <Link to="/library" className="text-sm font-semibold text-teal">
        Library
      </Link>
      <p className="mt-10 text-sm text-muted" role="status">
        {status}
        {adapter === 'fake' ? ' · Practice mode' : ''}
      </p>
      <p className="mt-2 font-serif text-6xl font-normal tracking-tight">
        {minutes}:{seconds}
      </p>
      <div className="mt-6 h-1.5 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <div className="h-full bg-teal transition-[width]" style={{ width: `${Math.round(level * 100)}%` }} />
      </div>
      {error ? (
        <p className="mt-4 rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
      <p className="mt-8 text-sm font-medium" id="speak-language">
        What will you speak?
      </p>
      <div className="mt-2 flex flex-wrap gap-2" role="group" aria-labelledby="speak-language">
        {SPEAK_CHOICES.map((choice) => (
          <button
            key={choice.value}
            className={`rounded-full border px-3 py-1 text-sm font-semibold ${
              languageMode === choice.value
                ? 'border-teal bg-teal-soft text-teal-ink'
                : 'border-line-strong bg-card'
            }`}
            type="button"
            aria-pressed={languageMode === choice.value}
            disabled={!canChooseLanguage}
            onClick={() => setLanguageMode(choice.value)}
          >
            {choice.label}
          </button>
        ))}
      </div>
      <p className="mt-2 text-sm text-muted">
        The transcript follows this. It is not translated into another language.
      </p>
      <div className="mt-8 flex items-center gap-4">
        {showStart ? (
          <button
            className="flex h-20 w-20 items-center justify-center rounded-full bg-teal text-sm font-semibold text-white hover:bg-teal-ink"
            type="button"
            onClick={() => void handleStart()}
          >
            {state === 'interrupted' ? 'Resume' : 'Start'}
          </button>
        ) : null}
        {state === 'recording' ? (
          <button
            className="flex h-20 w-20 items-center justify-center rounded-full bg-teal text-sm font-semibold text-white"
            type="button"
            onClick={handlePause}
          >
            Pause
          </button>
        ) : null}
        {state === 'paused' ? (
          <button
            className="flex h-20 w-20 items-center justify-center rounded-full bg-teal text-sm font-semibold text-white"
            type="button"
            onClick={handleResume}
          >
            Resume
          </button>
        ) : null}
        {state === 'connecting' || state === 'stopping' ? (
          <span className="flex h-20 w-20 items-center justify-center rounded-full bg-teal text-sm font-semibold text-white">
            {state === 'connecting' ? '…' : 'Saving'}
          </span>
        ) : null}
        {showStop ? (
          <button className="text-sm font-semibold" type="button" onClick={handleStop}>
            Stop and keep
          </button>
        ) : null}
      </div>
      <section className="mt-10" aria-label="Transcript" aria-live="polite">
        {interim ? <p className="font-serif text-3xl leading-snug text-muted">{interim}</p> : null}
        {phrases.length === 0 && !interim ? (
          <p className="text-muted">Words appear here as you speak.</p>
        ) : null}
        {phrases.map((phrase) => (
          <p key={phrase.id} className="mt-4 text-lg leading-relaxed">
            <span className="mb-1 block text-xs text-muted">{scriptLabel(phrase.language)}</span>
            {phrase.originalText}
          </p>
        ))}
      </section>
    </main>
  );
}

function startMessage(caught: unknown): string {
  if (
    caught instanceof DOMException &&
    (caught.name === 'NotAllowedError' || caught.name === 'NotFoundError')
  ) {
    return 'The microphone is blocked. Allow it for this site in the browser, then press Start again.';
  }
  if (caught instanceof ApiError) return caught.message;
  if (caught instanceof Error) return caught.message;
  return 'Could not start the microphone.';
}

function scriptLabel(mode: string): string {
  if (mode === 'devanagari') return 'Devanagari';
  if (mode === 'latin') return 'Latin';
  if (mode === 'mixed') return 'Mixed';
  return mode;
}

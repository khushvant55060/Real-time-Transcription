/** Decide when a phrase ends from loudness and the audio clock. */

export const SILENCE_RMS = 0.015;

export type TurnState = {
  speaking: boolean;
  silenceMs: number;
  utteranceMs: number;
  startMs: number;
};

export type PhraseSpan = { startMs: number; endMs: number };

export const idleTurn = (): TurnState => ({
  speaking: false,
  silenceMs: 0,
  utteranceMs: 0,
  startMs: 0,
});

/** Return the next turn state and a commit when silence or the cap is reached. */
export function nextTurn(
  state: TurnState,
  rms: number,
  frameMs: number,
  clockMs: number,
  silenceLimitMs: number,
  utteranceLimitMs: number,
): { state: TurnState; commit?: PhraseSpan } {
  const loud = rms >= SILENCE_RMS;
  if (!state.speaking) {
    if (!loud) return { state };
    return { state: { speaking: true, silenceMs: 0, utteranceMs: frameMs, startMs: clockMs } };
  }
  const utteranceMs = state.utteranceMs + frameMs;
  if (loud && utteranceMs < utteranceLimitMs) {
    return { state: { ...state, silenceMs: 0, utteranceMs } };
  }
  const silenceMs = loud ? 0 : state.silenceMs + frameMs;
  if (silenceMs >= silenceLimitMs || utteranceMs >= utteranceLimitMs) {
    return { state: idleTurn(), commit: { startMs: state.startMs, endMs: clockMs } };
  }
  return { state: { ...state, silenceMs, utteranceMs } };
}

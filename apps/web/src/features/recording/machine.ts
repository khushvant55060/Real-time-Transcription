/** Recording states from the architecture. Illegal moves throw. */

export type RecState =
  | 'idle'
  | 'connecting'
  | 'recording'
  | 'paused'
  | 'stopping'
  | 'completed'
  | 'interrupted'
  | 'error';

export type RecEvent =
  'start' | 'ready' | 'fail' | 'pause' | 'resume' | 'stop' | 'saved' | 'drop' | 'dismiss';

const NEXT: Record<RecState, Partial<Record<RecEvent, RecState>>> = {
  idle: { start: 'connecting' },
  connecting: { ready: 'recording', fail: 'error' },
  recording: { pause: 'paused', stop: 'stopping', drop: 'interrupted' },
  paused: { resume: 'recording', stop: 'stopping', drop: 'interrupted' },
  stopping: { saved: 'completed', fail: 'error' },
  completed: {},
  interrupted: { start: 'connecting' },
  error: { dismiss: 'idle' },
};

/** Move to the next recording state, or throw when the move is not allowed. */
export function transition(state: RecState, event: RecEvent): RecState {
  const next = NEXT[state][event];
  if (!next) {
    throw new Error(`Cannot ${event} while ${state}.`);
  }
  return next;
}

import { transition } from './machine';

describe('recording state machine', () => {
  it('walks from idle through a saved recording', () => {
    let state = transition('idle', 'start');
    state = transition(state, 'ready');
    state = transition(state, 'pause');
    state = transition(state, 'resume');
    state = transition(state, 'stop');
    state = transition(state, 'saved');
    expect(state).toBe('completed');
  });

  it('refuses pause before the socket is ready', () => {
    expect(() => transition('connecting', 'pause')).toThrow(/Cannot pause/);
  });
});

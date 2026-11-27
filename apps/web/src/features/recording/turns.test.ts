import { idleTurn, nextTurn } from './turns';

describe('phrase commits', () => {
  it('commits after silence and at the utterance cap', () => {
    let state = idleTurn();
    ({ state } = nextTurn(state, 0.2, 100, 100, 700, 25000));
    expect(state.speaking).toBe(true);
    let commit;
    ({ state, commit } = nextTurn(state, 0.001, 700, 900, 700, 25000));
    expect(commit).toEqual({ startMs: 100, endMs: 900 });
    ({ state } = nextTurn(state, 0.2, 100, 1000, 700, 25000));
    ({ state, commit } = nextTurn(state, 0.2, 25000, 26000, 700, 25000));
    expect(commit?.endMs).toBe(26000);
  });
});

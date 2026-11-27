import { describe, expect, it } from 'vitest';

import { readProblem } from './problem';

describe('readProblem', () => {
  it('keeps the server detail and drops nothing required', async () => {
    const response = new Response(
      JSON.stringify({
        type: 'about:blank',
        title: 'VALIDATION_ERROR',
        status: 422,
        detail: 'Check the fields and try again.',
        code: 'VALIDATION_ERROR',
      }),
      { status: 422, headers: { 'content-type': 'application/json' } },
    );
    const problem = await readProblem(response);
    expect(problem.detail).toBe('Check the fields and try again.');
    expect(problem.code).toBe('VALIDATION_ERROR');
  });

  it('uses a generic message when the body is not problem details', async () => {
    const problem = await readProblem(new Response('nope', { status: 500 }));
    expect(problem.code).toBe('REQUEST_FAILED');
    expect(problem.detail).toContain('could not complete');
  });
});

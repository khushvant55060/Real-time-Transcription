/** A problem-details body from the API. */
export type Problem = {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: string;
  errors?: { field: string; message: string }[];
};

/** Read a problem-details response. Falls back to a generic message. */
export async function readProblem(response: Response): Promise<Problem> {
  try {
    const body = (await response.json()) as Partial<Problem>;
    if (typeof body.detail === 'string' && typeof body.code === 'string') {
      return {
        type: typeof body.type === 'string' ? body.type : 'about:blank',
        title: typeof body.title === 'string' ? body.title : body.code,
        status: typeof body.status === 'number' ? body.status : response.status,
        detail: body.detail,
        code: body.code,
        errors: Array.isArray(body.errors) ? body.errors : undefined,
      };
    }
  } catch {
    // The body was not JSON.
  }
  return {
    type: 'about:blank',
    title: 'REQUEST_FAILED',
    status: response.status,
    detail: 'The server could not complete that request.',
    code: 'REQUEST_FAILED',
  };
}

/** Error the screens show from `detail`. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fieldErrors: { field: string; message: string }[];

  constructor(problem: Problem) {
    super(problem.detail);
    this.name = 'ApiError';
    this.status = problem.status;
    this.code = problem.code;
    this.fieldErrors = problem.errors ?? [];
  }
}

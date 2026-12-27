import { z } from 'zod'

const errorBody = z.object({
  error: z.object({ code: z.string(), message: z.string() }),
})

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

type RequestOptions = {
  signal?: AbortSignal
  /** Statuses other than 2xx whose body still matches the schema. */
  alsoAccept?: number[]
}

/** GET a path under /api/v1 and check the response against a schema. */
export async function apiGet<T>(
  path: string,
  schema: z.ZodType<T>,
  { signal, alsoAccept = [] }: RequestOptions = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, { signal, headers: { Accept: 'application/json' } })
  } catch (cause) {
    if (signal?.aborted) throw cause
    throw new ApiError(0, 'network_error', 'The BizLedger API is not reachable.')
  }

  const body: unknown = await response.json().catch(() => null)

  if (response.ok || alsoAccept.includes(response.status)) {
    const parsed = schema.safeParse(body)
    if (parsed.success) return parsed.data
  }

  const known = errorBody.safeParse(body)
  if (known.success) {
    throw new ApiError(response.status, known.data.error.code, known.data.error.message)
  }
  throw new ApiError(
    response.status,
    'unexpected_response',
    'The BizLedger API is not reachable or sent an unexpected response.',
  )
}

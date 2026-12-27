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

/** Text for the user, whatever was thrown. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Try again.'
}

// The access token lives only in memory, never in browser storage, so a script
// that reads storage finds nothing. After a reload the refresh cookie replaces it.
let accessToken: string | null = null
let refreshing: Promise<boolean> | null = null
let refreshAccess: () => Promise<boolean> = async () => false

export function setAccessToken(token: string | null) {
  accessToken = token
}

/** Tell the client how to get a new access token when the current one expires. */
export function setRefreshHandler(handler: () => Promise<boolean>) {
  refreshAccess = handler
}

type RequestOptions = {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  /** Sent as JSON, or as a file upload when it is FormData. */
  body?: unknown
  signal?: AbortSignal
  /** Statuses other than 2xx whose body still matches the schema. */
  alsoAccept?: number[]
  /** For sign-in requests, which must not trigger a refresh themselves. */
  anonymous?: boolean
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const { method = 'GET', body, signal, anonymous } = options
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (accessToken && !anonymous) headers.Authorization = `Bearer ${accessToken}`
  const isForm = body instanceof FormData
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  try {
    return await fetch(`/api/v1${path}`, {
      method,
      headers,
      signal,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    })
  } catch (cause) {
    if (signal?.aborted) throw cause
    throw new ApiError(0, 'network_error', 'BizLedger is not reachable. Check your connection.')
  }
}

async function request(path: string, options: RequestOptions): Promise<Response> {
  let response = await send(path, options)
  if (response.status === 401 && !options.anonymous) {
    // Requests that fail together share one refresh.
    refreshing ??= refreshAccess().finally(() => {
      refreshing = null
    })
    if (await refreshing) response = await send(path, options)
  }
  if (response.ok || options.alsoAccept?.includes(response.status)) return response

  const known = errorBody.safeParse(await response.json().catch(() => null))
  if (known.success) {
    throw new ApiError(response.status, known.data.error.code, known.data.error.message)
  }
  throw unexpected(response.status)
}

function unexpected(status: number) {
  return new ApiError(
    status,
    'unexpected_response',
    'BizLedger is not reachable or sent an unexpected response.',
  )
}

/** Call a path under /api/v1 and check the response against a schema. */
export async function api<T>(
  path: string,
  schema: z.ZodType<T>,
  options: RequestOptions = {},
): Promise<T> {
  const response = await request(path, options)
  const parsed = schema.safeParse(await response.json().catch(() => null))
  if (!parsed.success) throw unexpected(response.status)
  return parsed.data
}

/** Call a path whose response has no body. */
export async function apiVoid(path: string, options: RequestOptions = {}): Promise<void> {
  await request(path, options)
}

export async function apiBlob(path: string, options: RequestOptions = {}): Promise<Blob> {
  return (await request(path, options)).blob()
}

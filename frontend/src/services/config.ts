const DEV_DEFAULT_API_URL = 'http://localhost:8000'

/**
 * Базовый URL backend. В production задаётся через VITE_API_URL при сборке.
 * Пустая строка означает «тот же origin» (например, при обратном прокси).
 */
export const API_URL: string = (
  import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? DEV_DEFAULT_API_URL : '')
).replace(/\/+$/, '')

export const API_PREFIX = '/api/v1'

/** Максимальное время ожидания ответа: исключает бесконечную загрузку. */
export const REQUEST_TIMEOUT_MS = 10_000

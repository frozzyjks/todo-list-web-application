import axios from 'axios'

import type { ApiErrorBody } from '../types/task'

export type ApiErrorKind =
  | 'network'
  | 'timeout'
  | 'validation'
  | 'not_found'
  | 'unavailable'
  | 'server'
  | 'cancelled'
  | 'unknown'

/** Ошибка API с готовым для пользователя русскоязычным сообщением. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status: number | null

  constructor(kind: ApiErrorKind, message: string, status: number | null = null) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
  }
}

const MESSAGES = {
  network: 'Не удаётся связаться с сервером. Проверьте подключение к сети и попробуйте снова.',
  timeout: 'Сервер слишком долго не отвечает. Попробуйте ещё раз.',
  notFound: 'Задача не найдена — возможно, она уже была удалена.',
  unavailable: 'Сервис временно недоступен. Попробуйте чуть позже.',
  server: 'На сервере произошла ошибка. Попробуйте ещё раз.',
  unknown: 'Что-то пошло не так. Попробуйте ещё раз.',
  validation: 'Проверьте введённые данные.',
} as const

function isApiErrorBody(data: unknown): data is ApiErrorBody {
  return typeof data === 'object' && data !== null && 'code' in data && 'detail' in data
}

function validationMessage(body: ApiErrorBody | null): string {
  const field = body?.errors?.[0]?.field
  if (field === 'title') {
    return 'Название задачи должно содержать от 1 до 500 символов.'
  }
  return MESSAGES.validation
}

/** Преобразует любую ошибку (Axios, сетевую, неожиданную) в `ApiError`. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error
  }
  if (!axios.isAxiosError(error)) {
    return new ApiError('unknown', MESSAGES.unknown)
  }
  if (axios.isCancel(error)) {
    return new ApiError('cancelled', '')
  }
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return new ApiError('timeout', MESSAGES.timeout)
  }
  if (!error.response) {
    return new ApiError('network', MESSAGES.network)
  }

  const { status, data } = error.response
  const body = isApiErrorBody(data) ? data : null

  if (status === 404) {
    return new ApiError('not_found', MESSAGES.notFound, status)
  }
  if (status === 400 || status === 422) {
    return new ApiError('validation', validationMessage(body), status)
  }
  if (status === 502 || status === 503 || status === 504) {
    return new ApiError('unavailable', MESSAGES.unavailable, status)
  }
  if (status >= 500) {
    return new ApiError('server', MESSAGES.server, status)
  }
  return new ApiError('unknown', MESSAGES.unknown, status)
}

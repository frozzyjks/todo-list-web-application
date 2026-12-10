import axios from 'axios'

import type { Task, TaskFilter, TaskPatch, TaskStats } from '../types/task'
import { API_PREFIX, API_URL, REQUEST_TIMEOUT_MS } from './config'
import { toApiError } from './errors'

const http = axios.create({
  baseURL: `${API_URL}${API_PREFIX}`,
  timeout: REQUEST_TIMEOUT_MS,
  headers: { Accept: 'application/json' },
})

/** Выполняет запрос и приводит любую ошибку к `ApiError`. */
async function request<T>(call: () => Promise<{ data: T }>): Promise<T> {
  try {
    const { data } = await call()
    return data
  } catch (error) {
    throw toApiError(error)
  }
}

export function listTasks(status: TaskFilter, signal?: AbortSignal): Promise<Task[]> {
  return request(() => http.get<Task[]>('/tasks', { params: { status }, signal }))
}

export function getTaskStats(signal?: AbortSignal): Promise<TaskStats> {
  return request(() => http.get<TaskStats>('/tasks/stats', { signal }))
}

export function createTask(title: string): Promise<Task> {
  return request(() => http.post<Task>('/tasks', { title }))
}

export function updateTask(id: string, patch: TaskPatch): Promise<Task> {
  return request(() => http.patch<Task>(`/tasks/${id}`, patch))
}

export async function deleteTask(id: string): Promise<void> {
  await request(() => http.delete<void>(`/tasks/${id}`))
}

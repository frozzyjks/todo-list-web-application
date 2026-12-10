/** Задача в формате ответа backend API. */
export interface Task {
  id: string
  title: string
  is_completed: boolean
  created_at: string
  updated_at: string
}

/** Сводная статистика задач (`GET /api/v1/tasks/stats`). */
export interface TaskStats {
  total: number
  active: number
  completed: number
}

export type TaskFilter = 'all' | 'active' | 'completed'

/** Поля, доступные для частичного изменения (`PATCH /api/v1/tasks/{id}`). */
export interface TaskPatch {
  title?: string
  is_completed?: boolean
}

/** Единый формат ошибок backend. */
export interface ApiErrorBody {
  detail: string
  code: string
  errors?: Array<{ field: string; message: string }>
}

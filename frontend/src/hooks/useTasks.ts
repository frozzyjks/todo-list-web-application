import { useCallback, useEffect, useRef, useState } from 'react'

import * as tasksApi from '../services/tasksApi'
import { ApiError, toApiError } from '../services/errors'
import type { Task, TaskFilter, TaskStats } from '../types/task'

export type LoadStatus = 'loading' | 'ready' | 'error'

export interface UseTasksResult {
  tasks: Task[]
  stats: TaskStats
  filter: TaskFilter
  loadStatus: LoadStatus
  loadError: ApiError | null
  /** Идёт повторная загрузка списка при уже показанных данных (смена фильтра и т.п.). */
  isRefreshing: boolean
  /** Ошибка последней операции (создание, изменение, удаление). */
  actionError: string | null
  isCreating: boolean
  pendingIds: ReadonlySet<string>
  setFilter: (filter: TaskFilter) => void
  reload: () => void
  dismissActionError: () => void
  addTask: (title: string) => Promise<boolean>
  toggleTask: (task: Task) => Promise<boolean>
  renameTask: (task: Task, title: string) => Promise<boolean>
  removeTask: (task: Task) => Promise<boolean>
}

const EMPTY_STATS: TaskStats = { total: 0, active: 0, completed: 0 }

/**
 * Состояние списка задач. Источник истины — сервер: после каждой операции
 * список и статистика перезапрашиваются, интерфейс никогда не показывает
 * результат, который сервер не подтвердил.
 */
export function useTasks(): UseTasksResult {
  const [tasks, setTasks] = useState<Task[]>([])
  const [stats, setStats] = useState<TaskStats>(EMPTY_STATS)
  const [filter, setFilterState] = useState<TaskFilter>('all')
  const [loadStatus, setLoadStatus] = useState<LoadStatus>('loading')
  const [loadError, setLoadError] = useState<ApiError | null>(null)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [isCreating, setIsCreating] = useState(false)
  const [pendingIds, setPendingIds] = useState<ReadonlySet<string>>(new Set())

  const abortRef = useRef<AbortController | null>(null)
  const filterRef = useRef(filter)
  filterRef.current = filter
  const hasDataRef = useRef(false)

  const refresh = useCallback(async (targetFilter: TaskFilter): Promise<void> => {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller

    if (hasDataRef.current) {
      setIsRefreshing(true)
    } else {
      setLoadStatus('loading')
    }

    try {
      const [nextTasks, nextStats] = await Promise.all([
        tasksApi.listTasks(targetFilter, controller.signal),
        tasksApi.getTaskStats(controller.signal),
      ])
      if (controller.signal.aborted) return
      setTasks(nextTasks)
      setStats(nextStats)
      setLoadError(null)
      setLoadStatus('ready')
      hasDataRef.current = true
    } catch (error) {
      const apiError = toApiError(error)
      // Запрос заменён более новым — результат устарел, ошибку не показываем.
      if (controller.signal.aborted || apiError.kind === 'cancelled') return
      setLoadError(apiError)
      setLoadStatus('error')
    } finally {
      if (abortRef.current === controller) {
        setIsRefreshing(false)
      }
    }
  }, [])

  useEffect(() => {
    void refresh(filter)
  }, [filter, refresh])

  useEffect(() => () => abortRef.current?.abort(), [])

  const setFilter = useCallback((next: TaskFilter) => {
    setActionError(null)
    setFilterState(next)
  }, [])

  const reload = useCallback(() => {
    void refresh(filterRef.current)
  }, [refresh])

  const dismissActionError = useCallback(() => setActionError(null), [])

  const setPending = useCallback((id: string, isPending: boolean) => {
    setPendingIds((current) => {
      const next = new Set(current)
      if (isPending) next.add(id)
      else next.delete(id)
      return next
    })
  }, [])

  /** Выполняет мутацию, затем синхронизирует данные с сервером. */
  const runMutation = useCallback(
    async (id: string, mutation: () => Promise<unknown>): Promise<boolean> => {
      setActionError(null)
      setPending(id, true)
      try {
        await mutation()
      } catch (error) {
        const apiError = toApiError(error)
        setActionError(apiError.message)
        // Задачу могли удалить в другой вкладке — приводим список в актуальное состояние.
        if (apiError.kind === 'not_found') {
          await refresh(filterRef.current)
        }
        return false
      } finally {
        setPending(id, false)
      }
      await refresh(filterRef.current)
      return true
    },
    [refresh, setPending],
  )

  const addTask = useCallback(
    async (title: string): Promise<boolean> => {
      setActionError(null)
      setIsCreating(true)
      try {
        await tasksApi.createTask(title)
      } catch (error) {
        setActionError(toApiError(error).message)
        return false
      } finally {
        setIsCreating(false)
      }
      if (filterRef.current === 'completed') {
        // Новая задача активна: показываем её, переключившись на «Все».
        setFilterState('all')
      } else {
        await refresh(filterRef.current)
      }
      return true
    },
    [refresh],
  )

  const toggleTask = useCallback(
    (task: Task) =>
      runMutation(task.id, () => tasksApi.updateTask(task.id, { is_completed: !task.is_completed })),
    [runMutation],
  )

  const renameTask = useCallback(
    (task: Task, title: string) => runMutation(task.id, () => tasksApi.updateTask(task.id, { title })),
    [runMutation],
  )

  const removeTask = useCallback(
    (task: Task) => runMutation(task.id, () => tasksApi.deleteTask(task.id)),
    [runMutation],
  )

  return {
    tasks,
    stats,
    filter,
    loadStatus,
    loadError,
    isRefreshing,
    actionError,
    isCreating,
    pendingIds,
    setFilter,
    reload,
    dismissActionError,
    addTask,
    toggleTask,
    renameTask,
    removeTask,
  }
}

import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import { ApiError } from './services/errors'
import * as tasksApi from './services/tasksApi'
import type { Task, TaskFilter, TaskStats } from './types/task'

vi.mock('./services/tasksApi')

const api = vi.mocked(tasksApi)

let serverTasks: Task[] = []
let nextId = 1

function makeTask(title: string, isCompleted = false): Task {
  const id = `task-${nextId++}`
  const now = new Date().toISOString()
  return { id, title, is_completed: isCompleted, created_at: now, updated_at: now }
}

function computeStats(): TaskStats {
  const completed = serverTasks.filter((task) => task.is_completed).length
  return { total: serverTasks.length, completed, active: serverTasks.length - completed }
}

/** In-memory реализация контракта API: поведение сервера, а не его заглушка в компонентах. */
function installFakeServer(initial: Task[] = []) {
  serverTasks = [...initial]
  api.listTasks.mockImplementation(async (status: TaskFilter) =>
    serverTasks.filter((task) =>
      status === 'all' ? true : status === 'completed' ? task.is_completed : !task.is_completed,
    ),
  )
  api.getTaskStats.mockImplementation(async () => computeStats())
  api.createTask.mockImplementation(async (title: string) => {
    const task = makeTask(title)
    serverTasks = [task, ...serverTasks]
    return task
  })
  api.updateTask.mockImplementation(async (id, patch) => {
    const index = serverTasks.findIndex((task) => task.id === id)
    if (index === -1) throw new ApiError('not_found', 'Задача не найдена — возможно, она уже была удалена.', 404)
    const updated = { ...serverTasks[index]!, ...patch }
    serverTasks[index] = updated
    return updated
  })
  api.deleteTask.mockImplementation(async (id) => {
    serverTasks = serverTasks.filter((task) => task.id !== id)
  })
}

describe('App', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    nextId = 1
  })

  it('показывает индикатор загрузки, затем задачи с сервера и статистику', async () => {
    installFakeServer([makeTask('Купить молоко'), makeTask('Сделать зарядку', true)])

    render(<App />)

    expect(screen.getByRole('status')).toHaveTextContent('Загружаем задачи')
    expect(await screen.findByText('Купить молоко')).toBeInTheDocument()
    expect(screen.getByText('Сделать зарядку')).toBeInTheDocument()
    expect(screen.getByTestId('stat-total')).toHaveTextContent('2')
    expect(screen.getByTestId('stat-active')).toHaveTextContent('1')
    expect(screen.getByTestId('stat-completed')).toHaveTextContent('1')
  })

  it('показывает пустое состояние, когда задач нет', async () => {
    installFakeServer()

    render(<App />)

    expect(await screen.findByText('Задач пока нет')).toBeInTheDocument()
  })

  it('добавляет задачу через API и очищает поле', async () => {
    installFakeServer()
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText('Задач пока нет')

    await user.type(screen.getByLabelText('Название новой задачи'), '  Изучить FastAPI  ')
    await user.click(screen.getByRole('button', { name: 'Добавить' }))

    expect(await screen.findByText('Изучить FastAPI')).toBeInTheDocument()
    expect(api.createTask).toHaveBeenCalledWith('Изучить FastAPI')
    expect(screen.getByLabelText('Название новой задачи')).toHaveValue('')
    expect(screen.getByTestId('stat-total')).toHaveTextContent('1')
  })

  it('не отправляет пустое название и показывает подсказку', async () => {
    installFakeServer()
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText('Задач пока нет')

    await user.type(screen.getByLabelText('Название новой задачи'), '    ')
    await user.click(screen.getByRole('button', { name: 'Добавить' }))

    expect(screen.getByText('Введите название задачи')).toBeInTheDocument()
    expect(api.createTask).not.toHaveBeenCalled()
  })

  it('отмечает задачу выполненной и возвращает в активные', async () => {
    installFakeServer([makeTask('Позвонить маме')])
    const user = userEvent.setup()
    render(<App />)
    const checkbox = await screen.findByRole('checkbox', { name: 'Позвонить маме' })

    await user.click(checkbox)
    await waitFor(() => expect(checkbox).toBeChecked())
    expect(api.updateTask).toHaveBeenLastCalledWith('task-1', { is_completed: true })
    expect(screen.getByTestId('stat-completed')).toHaveTextContent('1')

    await user.click(checkbox)
    await waitFor(() => expect(checkbox).not.toBeChecked())
    expect(api.updateTask).toHaveBeenLastCalledWith('task-1', { is_completed: false })
    expect(screen.getByTestId('stat-active')).toHaveTextContent('1')
  })

  it('удаляет задачу после подтверждения', async () => {
    installFakeServer([makeTask('Лишняя задача')])
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: /Удалить задачу/ }))
    expect(api.deleteTask).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Да' }))

    await waitFor(() => expect(screen.queryByText('Лишняя задача')).not.toBeInTheDocument())
    expect(api.deleteTask).toHaveBeenCalledWith('task-1')
    expect(await screen.findByText('Задач пока нет')).toBeInTheDocument()
  })

  it('переименовывает задачу', async () => {
    installFakeServer([makeTask('Старое имя')])
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: /Редактировать задачу/ }))
    const input = screen.getByLabelText('Название задачи')
    await user.clear(input)
    await user.type(input, 'Новое имя{Enter}')

    expect(await screen.findByText('Новое имя')).toBeInTheDocument()
    expect(api.updateTask).toHaveBeenCalledWith('task-1', { title: 'Новое имя' })
  })

  it('фильтрует задачи по статусу запросом к API', async () => {
    installFakeServer([makeTask('Активная'), makeTask('Готовая', true)])
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText('Активная')

    await user.click(screen.getByRole('button', { name: /Выполненные/ }))

    await waitFor(() => expect(screen.queryByText('Активная')).not.toBeInTheDocument())
    expect(screen.getByText('Готовая')).toBeInTheDocument()
    expect(api.listTasks).toHaveBeenLastCalledWith('completed', expect.anything())
  })

  it('показывает пустое состояние для фильтра без задач', async () => {
    installFakeServer([makeTask('Только активная')])
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText('Только активная')

    await user.click(screen.getByRole('button', { name: /Выполненные/ }))

    expect(await screen.findByText('Нет выполненных задач')).toBeInTheDocument()
  })

  it('показывает ошибку соединения и позволяет повторить загрузку', async () => {
    installFakeServer([makeTask('После восстановления')])
    api.listTasks.mockRejectedValueOnce(
      new ApiError('network', 'Не удаётся связаться с сервером. Проверьте подключение к сети и попробуйте снова.'),
    )
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByText('Не удалось загрузить задачи')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Не удаётся связаться с сервером')

    await user.click(screen.getByRole('button', { name: 'Повторить' }))

    expect(await screen.findByText('После восстановления')).toBeInTheDocument()
  })

  it('не показывает успех, если сервер отклонил изменение', async () => {
    installFakeServer([makeTask('Важная задача')])
    api.updateTask.mockRejectedValueOnce(new ApiError('server', 'На сервере произошла ошибка. Попробуйте ещё раз.', 500))
    const user = userEvent.setup()
    render(<App />)
    const checkbox = await screen.findByRole('checkbox', { name: 'Важная задача' })

    await user.click(checkbox)

    const alert = await screen.findByRole('alert')
    expect(within(alert).getByText('На сервере произошла ошибка. Попробуйте ещё раз.')).toBeInTheDocument()
    expect(checkbox).not.toBeChecked()
    expect(screen.getByTestId('stat-completed')).toHaveTextContent('0')
  })

  it('сохраняет введённый текст, если создание не удалось', async () => {
    installFakeServer()
    api.createTask.mockRejectedValueOnce(new ApiError('network', 'Нет связи с сервером.'))
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText('Задач пока нет')

    await user.type(screen.getByLabelText('Название новой задачи'), 'Не потерять текст')
    await user.click(screen.getByRole('button', { name: 'Добавить' }))

    expect(await screen.findByText('Нет связи с сервером.')).toBeInTheDocument()
    expect(screen.getByLabelText('Название новой задачи')).toHaveValue('Не потерять текст')
    expect(screen.queryByTestId('task-item')).not.toBeInTheDocument()
  })
})

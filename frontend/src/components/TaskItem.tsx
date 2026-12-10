import { Check, Pencil, Trash2, X } from 'lucide-react'
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'

import { TITLE_MAX_LENGTH } from '../constants'
import type { Task } from '../types/task'
import styles from './TaskItem.module.css'

interface TaskItemProps {
  task: Task
  isPending: boolean
  onToggle: (task: Task) => Promise<boolean>
  onRename: (task: Task, title: string) => Promise<boolean>
  onDelete: (task: Task) => Promise<boolean>
}

export function TaskItem({ task, isPending, onToggle, onRename, onDelete }: TaskItemProps) {
  const [isEditing, setIsEditing] = useState(false)
  const [draft, setDraft] = useState(task.title)
  const [isConfirmingDelete, setIsConfirmingDelete] = useState(false)
  const editInputRef = useRef<HTMLInputElement>(null)
  const checkboxId = useId()

  useEffect(() => {
    if (isEditing) editInputRef.current?.select()
  }, [isEditing])

  function startEditing() {
    setDraft(task.title)
    setIsConfirmingDelete(false)
    setIsEditing(true)
  }

  async function saveEdit(event?: FormEvent) {
    event?.preventDefault()
    const trimmed = draft.trim()
    if (!trimmed || trimmed === task.title) {
      setIsEditing(false)
      return
    }
    const isSaved = await onRename(task, trimmed)
    if (isSaved) setIsEditing(false)
  }

  function handleEditKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape') setIsEditing(false)
  }

  const className = [
    styles.item,
    task.is_completed ? styles.completed : '',
    isPending ? styles.pending : '',
  ]
    .filter(Boolean)
    .join(' ')

  if (isEditing) {
    return (
      <li className={className}>
        <form className={styles.editForm} onSubmit={saveEdit}>
          <input
            ref={editInputRef}
            className={styles.editInput}
            value={draft}
            maxLength={TITLE_MAX_LENGTH}
            aria-label="Название задачи"
            disabled={isPending}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleEditKeyDown}
            autoFocus
          />
          <button
            type="submit"
            className={`${styles.iconButton} ${styles.confirm}`}
            aria-label="Сохранить"
            disabled={isPending}
          >
            <Check size={18} aria-hidden="true" />
          </button>
          <button
            type="button"
            className={styles.iconButton}
            aria-label="Отменить редактирование"
            onClick={() => setIsEditing(false)}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </form>
      </li>
    )
  }

  return (
    <li className={className} data-testid="task-item">
      <span className={styles.checkWrapper}>
        <input
          id={checkboxId}
          type="checkbox"
          className={styles.checkbox}
          checked={task.is_completed}
          disabled={isPending}
          onChange={() => void onToggle(task)}
        />
        <span className={styles.checkMark} aria-hidden="true">
          <Check size={14} strokeWidth={3.5} />
        </span>
      </span>

      <label htmlFor={checkboxId} className={styles.title}>
        {task.title}
      </label>

      {isConfirmingDelete ? (
        <div className={styles.confirmDelete} role="group" aria-label="Подтверждение удаления">
          <span className={styles.confirmText}>Удалить?</span>
          <button
            type="button"
            className={styles.dangerButton}
            disabled={isPending}
            onClick={() => void onDelete(task)}
          >
            Да
          </button>
          <button
            type="button"
            className={styles.ghostButton}
            disabled={isPending}
            onClick={() => setIsConfirmingDelete(false)}
          >
            Нет
          </button>
        </div>
      ) : (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.iconButton}
            aria-label={`Редактировать задачу «${task.title}»`}
            disabled={isPending}
            onClick={startEditing}
          >
            <Pencil size={17} aria-hidden="true" />
          </button>
          <button
            type="button"
            className={`${styles.iconButton} ${styles.danger}`}
            aria-label={`Удалить задачу «${task.title}»`}
            disabled={isPending}
            onClick={() => setIsConfirmingDelete(true)}
          >
            <Trash2 size={17} aria-hidden="true" />
          </button>
        </div>
      )}
    </li>
  )
}

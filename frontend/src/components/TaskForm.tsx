import { LoaderCircle, Plus } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'

import { TITLE_MAX_LENGTH } from '../constants'
import styles from './TaskForm.module.css'

interface TaskFormProps {
  isSubmitting: boolean
  onSubmit: (title: string) => Promise<boolean>
}

const COUNTER_VISIBLE_FROM = TITLE_MAX_LENGTH - 80

export function TaskForm({ isSubmitting, onSubmit }: TaskFormProps) {
  const [title, setTitle] = useState('')
  const [validationError, setValidationError] = useState<string | null>(null)
  const errorId = useId()

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isSubmitting) return
    const trimmed = title.trim()
    if (!trimmed) {
      setValidationError('Введите название задачи')
      return
    }
    setValidationError(null)
    // Поле очищается только после подтверждения сервера, иначе текст остаётся для повтора.
    const isCreated = await onSubmit(trimmed)
    if (isCreated) setTitle('')
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit} noValidate>
      <div className={styles.row}>
        <input
          className={styles.input}
          type="text"
          name="title"
          value={title}
          maxLength={TITLE_MAX_LENGTH}
          placeholder="Что нужно сделать?"
          aria-label="Название новой задачи"
          aria-invalid={validationError !== null}
          aria-describedby={validationError ? errorId : undefined}
          autoComplete="off"
          readOnly={isSubmitting}
          onChange={(event) => {
            setTitle(event.target.value)
            if (validationError) setValidationError(null)
          }}
        />
        <button className={styles.submit} type="submit" disabled={isSubmitting}>
          {isSubmitting ? (
            <LoaderCircle className={styles.spinner} size={18} aria-hidden="true" />
          ) : (
            <Plus size={18} strokeWidth={2.5} aria-hidden="true" />
          )}
          <span>Добавить</span>
        </button>
      </div>
      <div className={styles.meta}>
        {validationError ? (
          <p id={errorId} className={styles.error} role="alert">
            {validationError}
          </p>
        ) : (
          <span />
        )}
        {title.length >= COUNTER_VISIBLE_FROM && (
          <span className={styles.counter}>
            {title.length} / {TITLE_MAX_LENGTH}
          </span>
        )}
      </div>
    </form>
  )
}

import { CloudOff, LoaderCircle, RotateCw } from 'lucide-react'

import styles from './StateMessage.module.css'

interface ErrorStateProps {
  message: string
  isRetrying: boolean
  onRetry: () => void
}

export function ErrorState({ message, isRetrying, onRetry }: ErrorStateProps) {
  return (
    <div className={styles.state} role="alert">
      <span className={`${styles.icon} ${styles.iconDanger}`} aria-hidden="true">
        <CloudOff size={26} />
      </span>
      <h2 className={styles.title}>Не удалось загрузить задачи</h2>
      <p className={styles.text}>{message}</p>
      <button type="button" className={styles.button} onClick={onRetry} disabled={isRetrying}>
        {isRetrying ? (
          <LoaderCircle className={styles.spin} size={16} aria-hidden="true" />
        ) : (
          <RotateCw size={16} aria-hidden="true" />
        )}
        Повторить
      </button>
    </div>
  )
}

import { TriangleAlert, X } from 'lucide-react'

import styles from './ActionAlert.module.css'

interface ActionAlertProps {
  message: string
  onDismiss: () => void
}

export function ActionAlert({ message, onDismiss }: ActionAlertProps) {
  return (
    <div className={styles.alert} role="alert">
      <TriangleAlert className={styles.icon} size={18} aria-hidden="true" />
      <p className={styles.message}>{message}</p>
      <button type="button" className={styles.close} aria-label="Закрыть сообщение" onClick={onDismiss}>
        <X size={16} aria-hidden="true" />
      </button>
    </div>
  )
}

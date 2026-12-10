import { LoaderCircle } from 'lucide-react'

import styles from './StateMessage.module.css'

export function LoadingState() {
  return (
    <div className={styles.state} role="status" aria-live="polite">
      <LoaderCircle className={`${styles.spin} ${styles.loader}`} size={30} aria-hidden="true" />
      <p className={styles.text}>Загружаем задачи…</p>
    </div>
  )
}

import { ListChecks } from 'lucide-react'

import styles from './Header.module.css'

export function Header() {
  return (
    <header className={styles.header}>
      <span className={styles.logo} aria-hidden="true">
        <ListChecks size={26} strokeWidth={2.2} />
      </span>
      <div>
        <h1 className={styles.title}>Todo List</h1>
        <p className={styles.subtitle}>Планируйте день, отмечайте сделанное и ничего не забывайте.</p>
      </div>
    </header>
  )
}

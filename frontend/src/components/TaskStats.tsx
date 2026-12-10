import type { TaskStats as TaskStatsData } from '../types/task'
import styles from './TaskStats.module.css'

interface TaskStatsProps {
  stats: TaskStatsData
}

export function TaskStats({ stats }: TaskStatsProps) {
  const progress = stats.total === 0 ? 0 : Math.round((stats.completed / stats.total) * 100)

  return (
    <section className={styles.stats} aria-label="Статистика задач">
      <dl className={styles.grid}>
        <div className={styles.item}>
          <dt>Всего</dt>
          <dd data-testid="stat-total">{stats.total}</dd>
        </div>
        <div className={styles.item}>
          <dt>Активные</dt>
          <dd data-testid="stat-active">{stats.active}</dd>
        </div>
        <div className={styles.item}>
          <dt>Выполнено</dt>
          <dd data-testid="stat-completed" className={styles.success}>
            {stats.completed}
          </dd>
        </div>
      </dl>
      <div
        className={styles.progress}
        role="progressbar"
        aria-label="Доля выполненных задач"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
      >
        <div className={styles.bar} style={{ width: `${progress}%` }} />
      </div>
    </section>
  )
}

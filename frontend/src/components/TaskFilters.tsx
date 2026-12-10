import type { TaskFilter, TaskStats } from '../types/task'
import styles from './TaskFilters.module.css'

interface TaskFiltersProps {
  value: TaskFilter
  /** `null`, пока данные не загружены: счётчики не показываются. */
  stats: TaskStats | null
  onChange: (filter: TaskFilter) => void
}

const OPTIONS: ReadonlyArray<{ value: TaskFilter; label: string }> = [
  { value: 'all', label: 'Все' },
  { value: 'active', label: 'Активные' },
  { value: 'completed', label: 'Выполненные' },
]

function countFor(filter: TaskFilter, stats: TaskStats): number {
  if (filter === 'active') return stats.active
  if (filter === 'completed') return stats.completed
  return stats.total
}

export function TaskFilters({ value, stats, onChange }: TaskFiltersProps) {
  return (
    <div className={styles.filters} role="group" aria-label="Фильтр задач">
      {OPTIONS.map((option) => {
        const isActive = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            className={isActive ? `${styles.button} ${styles.active}` : styles.button}
            aria-pressed={isActive}
            onClick={() => onChange(option.value)}
          >
            {option.label}
            {stats && <span className={styles.count}>{countFor(option.value, stats)}</span>}
          </button>
        )
      })}
    </div>
  )
}

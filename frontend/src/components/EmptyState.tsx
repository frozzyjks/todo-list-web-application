import { Inbox, PartyPopper, SearchX } from 'lucide-react'

import type { TaskFilter } from '../types/task'
import styles from './StateMessage.module.css'

interface EmptyStateProps {
  filter: TaskFilter
}

const CONTENT = {
  all: {
    icon: Inbox,
    title: 'Задач пока нет',
    text: 'Добавьте первую задачу в поле выше — она сохранится на сервере.',
  },
  active: {
    icon: PartyPopper,
    title: 'Всё сделано!',
    text: 'Активных задач нет. Самое время отдохнуть или добавить новую.',
  },
  completed: {
    icon: SearchX,
    title: 'Нет выполненных задач',
    text: 'Отмечайте задачи выполненными — они появятся здесь.',
  },
} as const

export function EmptyState({ filter }: EmptyStateProps) {
  const { icon: Icon, title, text } = CONTENT[filter]

  return (
    <div className={styles.state} data-testid="empty-state">
      <span className={styles.icon} aria-hidden="true">
        <Icon size={26} />
      </span>
      <h2 className={styles.title}>{title}</h2>
      <p className={styles.text}>{text}</p>
    </div>
  )
}

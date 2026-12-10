import type { Task } from '../types/task'
import { TaskItem } from './TaskItem'
import styles from './TaskList.module.css'

interface TaskListProps {
  tasks: Task[]
  pendingIds: ReadonlySet<string>
  onToggle: (task: Task) => Promise<boolean>
  onRename: (task: Task, title: string) => Promise<boolean>
  onDelete: (task: Task) => Promise<boolean>
}

export function TaskList({ tasks, pendingIds, onToggle, onRename, onDelete }: TaskListProps) {
  return (
    <ul className={styles.list} aria-label="Список задач">
      {tasks.map((task) => (
        <TaskItem
          key={task.id}
          task={task}
          isPending={pendingIds.has(task.id)}
          onToggle={onToggle}
          onRename={onRename}
          onDelete={onDelete}
        />
      ))}
    </ul>
  )
}

import { ActionAlert } from './components/ActionAlert'
import { EmptyState } from './components/EmptyState'
import { ErrorState } from './components/ErrorState'
import { Header } from './components/Header'
import { LoadingState } from './components/LoadingState'
import { TaskFilters } from './components/TaskFilters'
import { TaskForm } from './components/TaskForm'
import { TaskList } from './components/TaskList'
import { TaskStats } from './components/TaskStats'
import { useTasks } from './hooks/useTasks'
import styles from './styles/app.module.css'

export default function App() {
  const {
    tasks,
    stats,
    filter,
    loadStatus,
    loadError,
    isRefreshing,
    actionError,
    isCreating,
    pendingIds,
    setFilter,
    reload,
    dismissActionError,
    addTask,
    toggleTask,
    renameTask,
    removeTask,
  } = useTasks()

  const isReady = loadStatus === 'ready'

  return (
    <main className={styles.page}>
      <Header />
      {isReady && <TaskStats stats={stats} />}
      <TaskForm isSubmitting={isCreating} onSubmit={addTask} />
      {actionError && <ActionAlert message={actionError} onDismiss={dismissActionError} />}

      <div className={styles.toolbar}>
        <TaskFilters value={filter} stats={isReady ? stats : null} onChange={setFilter} />
      </div>

      <section
        className={isRefreshing && isReady ? `${styles.listCard} ${styles.refreshing}` : styles.listCard}
        aria-busy={loadStatus === 'loading' || isRefreshing}
      >
        {loadStatus === 'loading' && <LoadingState />}
        {loadStatus === 'error' && (
          <ErrorState
            message={loadError?.message ?? ''}
            isRetrying={isRefreshing}
            onRetry={reload}
          />
        )}
        {isReady && tasks.length === 0 && <EmptyState filter={filter} />}
        {isReady && tasks.length > 0 && (
          <TaskList
            tasks={tasks}
            pendingIds={pendingIds}
            onToggle={toggleTask}
            onRename={renameTask}
            onDelete={removeTask}
          />
        )}
      </section>

      <p className={styles.footer}>Данные хранятся в PostgreSQL и доступны после перезагрузки.</p>
    </main>
  )
}

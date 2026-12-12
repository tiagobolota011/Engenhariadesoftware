import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listTraceability } from '../api/stories'
import type { TraceRow } from '../api/types'
import Badge from '../components/Badge'

// Nomes dos estados das tarefas do backlog.
const TASK_LABELS: Record<string, string> = { todo: 'To do', in_progress: 'In progress', review: 'Review', done: 'Done' }

/** WF-08 · Traceability: Pedido → User Story → Tarefas, com o contexto do cliente (UC-11). */
export default function Traceability() {
  const [rows, setRows] = useState<TraceRow[] | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    listTraceability()
      .then(setRows)
      .catch(() => setError(true))
  }, [])

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Traceability</h1>
          <p className="page-subtitle">Request → User story → Tasks. Work in progress comes first.</p>
        </div>
      </div>
      {error && (
        <p className="banner banner-error" role="alert">
          The traceability view could not be loaded. Reload the page to try again.
        </p>
      )}
      {rows === null && !error && <p className="muted">Loading…</p>}
      {rows !== null && rows.length === 0 && <p className="empty">No user stories yet.</p>}
      {rows?.map(({ request, story, latest_customer_comment: latest, tasks }) => (
        <section key={request.id} className="panel panel-plain" aria-label={`${request.key} chain`}>
          <div className="board">
            <div className="board-column">
              <div className="board-title">Request</div>
              <div className="card">
                <Link to={`/requests/${request.id}`} className="card-title">
                  {request.key} · {request.title}
                </Link>
                <div className="request-meta">
                  <Badge status={request.status}>{request.status_label}</Badge> {request.votes} votes
                </div>
              </div>
            </div>
            <div className="board-column">
              <div className="board-title">User story</div>
              <div className="card">
                <Link to={`/user-stories/${request.id}`} className="card-title">
                  {story.key}
                </Link>{' '}
                <Badge variant={story.status === 'approved' ? 'success' : 'dashed'}>
                  {story.status_label} · {story.criteria.length} criteria
                </Badge>
                <p className="request-meta">{story.text}</p>
                <ul className="request-meta">
                  {story.criteria.map((criterion) => (
                    <li key={criterion}>{criterion}</li>
                  ))}
                </ul>
              </div>
            </div>
            <div className="board-column">
              <div className="board-title">Tasks</div>
              {tasks.length === 0 ? (
                <p className="muted">No tasks linked yet. Tasks come from the backlog.</p>
              ) : (
                tasks.map((task) => (
                  <div key={task.id} className="card">
                    {task.title} <Badge>{TASK_LABELS[task.status] ?? task.status}</Badge>
                    <div className="muted">{task.assignee ?? 'Unassigned'}</div>
                  </div>
                ))
              )}
            </div>
          </div>
          {latest && (
            <p className="card">
              <strong>Context</strong> · {request.key} · {request.votes} votes · Latest comment — {latest.author_name}: “
              {latest.body}”
            </p>
          )}
        </section>
      ))}
    </>
  )
}

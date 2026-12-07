import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api/client'
import { addTask, createSprint, createTeam, getBacklog, updateItem, updateTask } from '../api/backlog'
import type { Backlog as Data, BacklogItem, BacklogTask, TaskStatus } from '../api/types'
import { useUser } from '../auth/AuthContext'
import Badge from '../components/Badge'
import { formatDate, plural } from '../format'

const TASK_STATUSES: [TaskStatus, string][] = [
  ['todo', 'To do'],
  ['in_progress', 'In progress'],
  ['review', 'Review'],
  ['done', 'Done'],
]

function errorText(caught: unknown, fallback: string) {
  if (caught instanceof ApiError && [400, 403].includes(caught.status)) {
    const fields = Object.values(caught.fieldErrors()).join(' ')
    return fields || (typeof caught.data.detail === 'string' ? caught.data.detail : fallback)
  }
  return fallback
}

const idOrNull = (value: string) => (value ? Number(value) : null)

/** WF-06 · Backlog Management: backlog geral, sprint backlog, equipas e tarefas (UC-05, UC-11). */
export default function Backlog() {
  const me = useUser()
  const [data, setData] = useState<Data | null>(null)
  const [failed, setFailed] = useState(false)
  const [error, setError] = useState('')
  const [sprintForm, setSprintForm] = useState({ name: '', start_date: '', end_date: '' })
  const [teamForm, setTeamForm] = useState({ name: '', member: '' })
  const [taskForms, setTaskForms] = useState<Record<number, { title: string; assignee: string }>>({})

  const load = useCallback(
    () =>
      getBacklog()
        .then(setData)
        .catch(() => setFailed(true)),
    [],
  )

  useEffect(() => {
    void load()
  }, [load])

  async function run(action: () => Promise<unknown>, fallback: string) {
    setError('')
    try {
      await action()
      await load()
      return true
    } catch (caught) {
      setError(errorText(caught, fallback))
      return false
    }
  }

  if (failed) {
    return (
      <p className="banner banner-error" role="alert">
        The backlog could not be loaded. Reload the page to try again.
      </p>
    )
  }
  if (!data) return <p className="muted">Loading backlog…</p>

  const { can_plan: canPlan, sprints, teams, people } = data
  const developers = people.filter((p) => p.role === 'developer')

  function canMove(task: BacklogTask) {
    return canPlan || task.assignee_id === me.id || task.reviewer_id === me.id
  }

  async function newTask(event: FormEvent, item: BacklogItem) {
    event.preventDefault()
    const form = taskForms[item.id] ?? { title: '', assignee: '' }
    const body = { title: form.title, assignee: idOrNull(form.assignee), reviewer: null }
    if (await run(() => addTask(item.id, body), 'The task was not added. Try again.')) {
      setTaskForms({ ...taskForms, [item.id]: { title: '', assignee: '' } })
    }
  }

  async function newSprint(event: FormEvent) {
    event.preventDefault()
    if (await run(() => createSprint(sprintForm), 'The sprint was not created. Try again.')) {
      setSprintForm({ name: '', start_date: '', end_date: '' })
    }
  }

  async function newTeam(event: FormEvent) {
    event.preventDefault()
    const body = { name: teamForm.name, members: teamForm.member ? [Number(teamForm.member)] : [] }
    if (await run(() => createTeam(body), 'The team was not created. Try again.')) {
      setTeamForm({ name: '', member: '' })
    }
  }

  function taskRow(task: BacklogTask, open: boolean) {
    return (
      <li key={task.id} className="task">
        <span className="grow">{task.title}</span>
        <span className="muted">{task.assignee ?? 'Unassigned'}</span>
        {canPlan && open ? (
          <select
            className="select"
            aria-label={`${task.title} reviewer`}
            value={task.reviewer_id ?? ''}
            onChange={(e) => void run(() => updateTask(task.id, { reviewer: idOrNull(e.target.value) }), 'The reviewer was not changed.')}
          >
            <option value="">No reviewer</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                Review: {p.name}
              </option>
            ))}
          </select>
        ) : (
          <span className="muted">{task.reviewer ? `Review: ${task.reviewer}` : 'No reviewer'}</span>
        )}
        {open && canMove(task) ? (
          <select
            className="select"
            aria-label={`${task.title} status`}
            value={task.status}
            onChange={(e) => void run(() => updateTask(task.id, { status: e.target.value as TaskStatus }), 'The task was not updated.')}
          >
            {TASK_STATUSES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        ) : (
          <Badge>{task.status_label}</Badge>
        )}
      </li>
    )
  }

  function itemCard(item: BacklogItem) {
    const form = taskForms[item.id] ?? { title: '', assignee: '' }
    const open = item.status !== 'released'
    return (
      <div key={item.id} className="card backlog-item">
        <div className="backlog-head">
          <div className="grow">
            <Link to={`/requests/${item.id}`} className="card-title">
              {item.key} · {item.title}
            </Link>
            <div className="request-meta">
              {plural(item.votes, 'vote')} · {item.team ?? 'No team'} · {plural(item.tasks.length, 'task')}
            </div>
          </div>
          <Badge status={item.status}>{item.status_label}</Badge>
          {canPlan && open && (
            <>
              <select
                className="select"
                aria-label={`${item.title} team`}
                value={item.team_id ?? ''}
                onChange={(e) => void run(() => updateItem(item.id, { team: idOrNull(e.target.value) }), 'The team was not changed.')}
              >
                <option value="">No team</option>
                {teams.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
              <select
                className="select"
                aria-label={`${item.title} sprint`}
                value={item.sprint_id ?? ''}
                onChange={(e) => void run(() => updateItem(item.id, { sprint: idOrNull(e.target.value) }), 'The request was not moved.')}
              >
                <option value="">Product backlog</option>
                {sprints.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </>
          )}
        </div>
        {item.tasks.length > 0 && <ul className="task-list">{item.tasks.map((t) => taskRow(t, open))}</ul>}
        {canPlan && open && (
          <form className="task-form" onSubmit={(e) => void newTask(e, item)}>
            <input
              className="input grow"
              aria-label={`New task for ${item.title}`}
              placeholder="New task…"
              value={form.title}
              onChange={(e) => setTaskForms({ ...taskForms, [item.id]: { ...form, title: e.target.value } })}
            />
            <select
              className="select"
              aria-label={`Assignee for the new task of ${item.title}`}
              value={form.assignee}
              onChange={(e) => setTaskForms({ ...taskForms, [item.id]: { ...form, assignee: e.target.value } })}
            >
              <option value="">Unassigned</option>
              {developers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <button className="btn" disabled={!form.title.trim()}>
              Add task
            </button>
          </form>
        )}
      </div>
    )
  }

  return (
    <>
      <div className="page-head">
        <h1 className="page-title">Backlog</h1>
      </div>
      {error && (
        <p className="banner banner-error" role="alert">
          {error}
        </p>
      )}

      {data.my_tasks.length > 0 && (
        <section>
          <h2 className="section-title">My tasks</h2>
          {data.my_tasks.map((task) => (
            <div key={task.id} className="card">
              <div className="backlog-head">
                <div className="grow">
                  <strong>{task.title}</strong>
                  <div className="request-meta">
                    <Link to={`/requests/${task.request.id}`}>
                      {task.request.key} · {task.request.title}
                    </Link>{' '}
                    · {task.reviewer ? `Review: ${task.reviewer}` : 'No reviewer'}
                  </div>
                  <p className="prose">{task.request.description}</p>
                </div>
                <Badge>{task.status_label}</Badge>
              </div>
            </div>
          ))}
        </section>
      )}

      {sprints.map((sprint) => (
        <section key={sprint.id}>
          <h2 className="section-title">
            {sprint.name}{' '}
            <span className="muted">
              {formatDate(sprint.start_date)} – {formatDate(sprint.end_date)} · {plural(sprint.items.length, 'request')}
            </span>
          </h2>
          {sprint.items.length ? sprint.items.map(itemCard) : <p className="muted">No requests in this sprint yet.</p>}
        </section>
      ))}

      <section>
        <h2 className="section-title">
          Product backlog <span className="muted">Approved, planned and in-progress requests not in a sprint</span>
        </h2>
        {data.backlog.length ? data.backlog.map(itemCard) : <p className="empty">The product backlog is empty.</p>}
      </section>

      {canPlan && (
        <div className="board backlog-forms">
          <form className="board-column" onSubmit={newSprint}>
            <h2 className="board-title">New sprint</h2>
            <label className="field">
              <span className="field-label">Name</span>
              <input className="input" placeholder="Sprint 13" value={sprintForm.name} onChange={(e) => setSprintForm({ ...sprintForm, name: e.target.value })} />
            </label>
            <div className="field-pair">
              <label className="field">
                <span className="field-label">Start</span>
                <input className="input" type="date" value={sprintForm.start_date} onChange={(e) => setSprintForm({ ...sprintForm, start_date: e.target.value })} />
              </label>
              <label className="field">
                <span className="field-label">End</span>
                <input className="input" type="date" value={sprintForm.end_date} onChange={(e) => setSprintForm({ ...sprintForm, end_date: e.target.value })} />
              </label>
            </div>
            <button className="btn">Create sprint</button>
          </form>
          <form className="board-column" onSubmit={newTeam}>
            <h2 className="board-title">New team</h2>
            <label className="field">
              <span className="field-label">Name</span>
              <input className="input" placeholder="Team Beta" value={teamForm.name} onChange={(e) => setTeamForm({ ...teamForm, name: e.target.value })} />
            </label>
            <label className="field">
              <span className="field-label">Developer</span>
              <select className="select" value={teamForm.member} onChange={(e) => setTeamForm({ ...teamForm, member: e.target.value })}>
                <option value="">Nobody yet</option>
                {developers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <button className="btn">Create team</button>
            {teams.length > 0 && (
              <p className="muted">
                Teams: {teams.map((t) => `${t.name} (${t.members.join(', ') || 'no members'})`).join(' · ')}
              </p>
            )}
          </form>
        </div>
      )}
    </>
  )
}

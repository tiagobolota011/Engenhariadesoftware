import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api/client'
import { addMilestone, createRelease, getRoadmap, planFeature, removeFeature, setDependency } from '../api/roadmap'
import type { Release, Roadmap as Data } from '../api/types'
import Badge from '../components/Badge'
import { formatDate } from '../format'

const DAY = 24 * 60 * 60 * 1000
const MONTH = new Intl.DateTimeFormat('en-GB', { month: 'short', year: 'numeric' })
const time = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00`).getTime()

/** Meses da timeline: do início da primeira release ao fim da última. */
function months(releases: Release[]): { from: number; to: number; labels: string[] } {
  const dates = releases.flatMap((r) => [r.start_date, r.release_date, ...r.milestones.map((m) => m.date)]).map(time)
  const first = new Date(Math.min(...dates))
  const last = new Date(Math.max(...dates))
  const from = new Date(first.getFullYear(), first.getMonth(), 1)
  const to = new Date(last.getFullYear(), last.getMonth() + 1, 1)
  const labels: string[] = []
  for (const d = new Date(from); d < to; d.setMonth(d.getMonth() + 1)) labels.push(MONTH.format(d))
  return { from: from.getTime(), to: to.getTime(), labels }
}

function errorText(caught: unknown, fallback: string) {
  if (caught instanceof ApiError && caught.status === 400) return Object.values(caught.fieldErrors()).join(' ') || fallback
  return fallback
}

/** WF-09 · Roadmap: releases, milestones, funcionalidades e dependências (UC-04). */
export default function Roadmap() {
  const [data, setData] = useState<Data | null>(null)
  const [failed, setFailed] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({ name: '', start_date: '', release_date: '' })
  const [plan, setPlan] = useState({ release: '', request: '' })
  const [milestone, setMilestone] = useState({ release: '', name: '', date: '' })

  const load = useCallback(
    () =>
      getRoadmap()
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
        The roadmap could not be loaded. Reload the page to try again.
      </p>
    )
  }
  if (!data) return <p className="muted">Loading roadmap…</p>

  const { releases, unplanned, can_edit: canEdit } = data
  const span = releases.length ? months(releases) : null
  const at = (iso: string) => (span ? ((time(iso) - span.from) / (span.to - span.from)) * 100 : 0)
  const width = (start: string, end: string) => Math.max(at(end) - at(start) + DAY / (span ? span.to - span.from : 1) * 100, 1)
  const planned = releases.flatMap((r) => r.features)

  async function newRelease(event: FormEvent) {
    event.preventDefault()
    if (await run(() => createRelease(form), 'The release was not created. Try again.')) {
      setForm({ name: '', start_date: '', release_date: '' })
    }
  }

  async function addToRelease(event: FormEvent) {
    event.preventDefault()
    if (await run(() => planFeature(Number(plan.release), Number(plan.request)), 'The request was not planned. Try again.')) {
      setPlan({ release: plan.release, request: '' })
    }
  }

  async function newMilestone(event: FormEvent) {
    event.preventDefault()
    const body = { name: milestone.name, date: milestone.date }
    if (await run(() => addMilestone(Number(milestone.release), body), 'The milestone was not added. Try again.')) {
      setMilestone({ release: milestone.release, name: '', date: '' })
    }
  }

  return (
    <>
      <div className="page-head">
        <h1 className="page-title">Roadmap</h1>
      </div>
      {releases
        .filter((r) => r.at_risk)
        .map((r) => (
          <p key={r.id} className="banner risk" role="status">
            <strong>{r.name} at risk</strong> — {r.risks.join(' ')}
          </p>
        ))}
      {error && (
        <p className="banner banner-error" role="alert">
          {error}
        </p>
      )}
      {!span && <p className="empty">No releases yet.{canEdit && ' Create the first one below.'}</p>}
      {span && (
        <div className="timeline" role="table" aria-label="Roadmap timeline">
          <div className="timeline-row timeline-head" role="row">
            <div className="timeline-label">Release / feature</div>
            <div className="timeline-track timeline-months">
              {span.labels.map((label) => (
                <span key={label}>{label}</span>
              ))}
            </div>
          </div>
          {releases.map((release) => (
            <div key={release.id} role="rowgroup">
              <div className="timeline-row timeline-release" role="row">
                <div className="timeline-label">
                  <strong>{release.name}</strong> {release.at_risk && <Badge>At risk</Badge>}
                </div>
                <div className="timeline-track">
                  <span
                    className="bar bar-release"
                    style={{ left: `${at(release.start_date)}%`, width: `${width(release.start_date, release.release_date)}%` }}
                  />
                  <span className="diamond" style={{ left: `${at(release.release_date)}%` }} title={`Release ${formatDate(release.release_date)}`} />
                  <span className="bar-note" style={{ left: `${at(release.release_date)}%` }}>
                    Release {formatDate(release.release_date)}
                  </span>
                  {release.milestones.map((m) => (
                    <span key={m.id} className="diamond diamond-small" style={{ left: `${at(m.date)}%` }} title={`${m.name} · ${formatDate(m.date)}`} />
                  ))}
                </div>
              </div>
              {release.milestones.length > 0 && (
                <div className="timeline-row" role="row">
                  <div className="timeline-label muted">
                    Milestones: {release.milestones.map((m) => `${m.name} (${formatDate(m.date)})`).join(' · ')}
                  </div>
                  <div className="timeline-track" />
                </div>
              )}
              {release.features.map((feature) => (
                <div key={feature.id} className="timeline-row" role="row">
                  <div className="timeline-label">
                    <Link to={`/requests/${feature.id}`} className={feature.blocked ? 'strong' : undefined}>
                      {feature.title}
                    </Link>{' '}
                    <Badge status={feature.status}>{feature.status_label}</Badge> {feature.blocked && <Badge variant="filled">Blocked</Badge>}
                    {canEdit ? (
                      <div className="feature-edit">
                        <select
                          className="select"
                          aria-label={`${feature.title} depends on`}
                          value={feature.depends_on?.id ?? ''}
                          onChange={(event) =>
                            void run(
                              () => setDependency(feature.id, event.target.value ? Number(event.target.value) : null),
                              'The dependency was not saved.',
                            )
                          }
                        >
                          <option value="">No dependency</option>
                          {planned
                            .filter((other) => other.id !== feature.id)
                            .map((other) => (
                              <option key={other.id} value={other.id}>
                                depends on {other.title}
                              </option>
                            ))}
                        </select>
                        <button
                          type="button"
                          className="link-button"
                          onClick={() => void run(() => removeFeature(feature.id), 'The feature was not removed.')}
                        >
                          Remove
                        </button>
                      </div>
                    ) : (
                      feature.depends_on && <div className="muted">depends on {feature.depends_on.title}</div>
                    )}
                  </div>
                  <div className="timeline-track">
                    <span
                      className={feature.blocked ? 'bar bar-blocked' : `bar bar-feature bar-${feature.status}`}
                      style={{ left: `${at(release.start_date)}%`, width: `${width(release.start_date, release.release_date)}%` }}
                    >
                      {feature.blocked && feature.depends_on && `depends on ${feature.depends_on.title}`}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
      {span && (
        <p className="muted legend">
          <span className="bar-key" /> Release window · <span className="diamond-key" /> Release date / milestone ·{' '}
          <span className="bar-key bar-key-blocked" /> Blocked feature
        </p>
      )}

      {canEdit && (
        <div className="board roadmap-forms">
          <form className="board-column" onSubmit={newRelease}>
            <div className="board-title">New release</div>
            <label className="field">
              <span className="field-label">Name</span>
              <input className="input" placeholder="v2.5" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </label>
            <div className="field-pair">
              <label className="field">
                <span className="field-label">Start</span>
                <input className="input" type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
              </label>
              <label className="field">
                <span className="field-label">Release date</span>
                <input className="input" type="date" value={form.release_date} onChange={(e) => setForm({ ...form, release_date: e.target.value })} />
              </label>
            </div>
            <button className="btn btn-primary">Create release</button>
          </form>
          <form className="board-column" onSubmit={addToRelease}>
            <div className="board-title">Plan a request</div>
            <label className="field">
              <span className="field-label">Approved request</span>
              <select className="select" value={plan.request} onChange={(e) => setPlan({ ...plan, request: e.target.value })}>
                <option value="">Choose…</option>
                {unplanned.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.key} · {item.title} ({item.status_label})
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span className="field-label">Release</span>
              <select className="select" value={plan.release} onChange={(e) => setPlan({ ...plan, release: e.target.value })}>
                <option value="">Choose…</option>
                {releases.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
            </label>
            <button className="btn btn-primary" disabled={!plan.request || !plan.release}>
              Add to release
            </button>
            {unplanned.length === 0 && <p className="muted">No approved requests waiting for a release.</p>}
          </form>
          <form className="board-column" onSubmit={newMilestone}>
            <div className="board-title">New milestone</div>
            <label className="field">
              <span className="field-label">Release</span>
              <select className="select" value={milestone.release} onChange={(e) => setMilestone({ ...milestone, release: e.target.value })}>
                <option value="">Choose…</option>
                {releases.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
            </label>
            <div className="field-pair">
              <label className="field">
                <span className="field-label">Name</span>
                <input className="input" placeholder="Beta testing" value={milestone.name} onChange={(e) => setMilestone({ ...milestone, name: e.target.value })} />
              </label>
              <label className="field">
                <span className="field-label">Date</span>
                <input className="input" type="date" value={milestone.date} onChange={(e) => setMilestone({ ...milestone, date: e.target.value })} />
              </label>
            </div>
            <button className="btn btn-primary" disabled={!milestone.release}>
              Add milestone
            </button>
          </form>
        </div>
      )}
    </>
  )
}

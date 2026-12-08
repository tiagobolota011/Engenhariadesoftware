import { useEffect, useState } from 'react'
import { getDashboard } from '../api/analytics'
import type { Dashboard as Data, TimeSummary } from '../api/types'
import { useUser } from '../auth/AuthContext'
import './Dashboard.css'

const WEEK = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' })

function days(time: TimeSummary) {
  return time.average === null ? '—' : `${time.average} d`
}

function Stat({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {note && <div className="muted">{note}</div>}
    </div>
  )
}

type Row = { label: string; value: number; text?: string }

/** Barras horizontais: a largura é proporcional ao maior valor (ou a 100 se `max` for dado). */
function Bars({ title, rows, max, empty }: { title: string; rows: Row[]; max?: number; empty: string }) {
  const top = max ?? Math.max(1, ...rows.map((r) => r.value))
  return (
    <section className="panel panel-plain" aria-label={title}>
      <h2 className="panel-title">{title}</h2>
      {rows.length === 0 && <p className="muted">{empty}</p>}
      {rows.map((row) => (
        <div className="chart-row" key={row.label}>
          <span className="chart-label" title={row.label}>
            {row.label}
          </span>
          <span className="chart-track">
            <span className="chart-fill" style={{ width: `${(row.value / top) * 100}%`, display: 'block' }} />
          </span>
          <span className="chart-value">{row.text ?? row.value}</span>
        </div>
      ))}
    </section>
  )
}

/** WF-10/11 · Dashboard de métricas (UC-06): só o PO e o gestor de projeto. */
export default function Dashboard() {
  const user = useUser()
  const allowed = user.role === 'product_owner' || user.role === 'project_manager'
  const [data, setData] = useState<Data | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!allowed) return
    getDashboard()
      .then(setData)
      .catch(() => setFailed(true))
  }, [allowed])

  if (!allowed) return <p className="empty">Only the Product Owner and the Project Manager can see the dashboard.</p>

  if (failed) {
    return (
      <p className="banner banner-error" role="alert">
        The dashboard could not be loaded. Reload the page to try again.
      </p>
    )
  }
  if (!data) return <p className="muted">Loading dashboard…</p>

  const { decisions } = data
  const decided = decisions.approved + decisions.rejected
  const weekMax = Math.max(1, ...data.released_per_week.map((w) => w.count))

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">Analytics Dashboard</h1>
          <p className="page-subtitle">Requests, delivery times, team load and roadmap progress.</p>
        </div>
      </div>

      <div className="stats">
        <Stat label="Requests" value={data.total} />
        <Stat
          label="Approved vs rejected"
          value={`${decisions.approved} / ${decisions.rejected}`}
          note={decided ? `${Math.round((decisions.approved / decided) * 100)}% approved` : undefined}
        />
        <Stat label="Lead time (avg)" value={days(data.lead_time)} note={`submitted → released · ${data.lead_time.count} requests`} />
        <Stat label="Cycle time (avg)" value={days(data.cycle_time)} note={`in progress → released · ${data.cycle_time.count} requests`} />
        <Stat label="Roadmap progress" value={`${data.roadmap_progress}%`} />
      </div>

      <h2 className="section-title">Requests</h2>
      <div className="charts">
        <Bars
          title="By status"
          empty="No requests yet."
          rows={data.by_status.map((s) => ({ label: s.label, value: s.count }))}
        />
        <Bars title="By category" empty="No requests yet." rows={data.by_category.map((c) => ({ label: c.name, value: c.count }))} />
        <section className="panel panel-plain" aria-label="Released per week">
          <h2 className="panel-title">Released per week</h2>
          <div className="columns">
            {data.released_per_week.map((w) => (
              <div className="column" key={w.week} title={`${w.count} released in the week of ${w.week}`}>
                <span>{w.count}</span>
                <span className="column-fill" style={{ height: `${(w.count / weekMax) * 100}%` }} />
                <span className="column-label">{WEEK.format(new Date(`${w.week}T00:00:00`))}</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <h2 className="section-title">Delivery</h2>
      <div className="charts">
        <Bars
          title="Team load (open tasks)"
          empty="No teams yet."
          rows={data.team_load.map((t) => ({ label: t.team, value: t.open_tasks }))}
        />
        <Bars
          title="Roadmap progress by release"
          empty="No releases yet."
          max={100}
          rows={data.releases.map((r) => ({
            label: r.name,
            value: r.progress,
            text: `${r.released}/${r.features}`,
          }))}
        />
      </div>
    </>
  )
}

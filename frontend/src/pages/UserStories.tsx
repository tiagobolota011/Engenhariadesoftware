import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listStories } from '../api/stories'
import type { StoryListRow } from '../api/types'
import Badge from '../components/Badge'

/** WF-07 · Lista dos pedidos aprovados e o estado da sua User Story. */
export default function UserStories() {
  const [rows, setRows] = useState<StoryListRow[] | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    listStories()
      .then(setRows)
      .catch(() => setError(true))
  }, [])

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">User Stories</h1>
          <p className="page-subtitle">Approved requests become user stories with acceptance criteria.</p>
        </div>
      </div>
      {error && (
        <p className="banner banner-error" role="alert">
          The user stories could not be loaded. Reload the page to try again.
        </p>
      )}
      {rows === null && !error && <p className="muted">Loading…</p>}
      {rows !== null && rows.length === 0 && (
        <p className="empty">No approved requests yet. Approve a request first to write its user story.</p>
      )}
      {rows !== null && rows.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th>Request</th>
              <th>Status</th>
              <th>Votes</th>
              <th>User story</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ request, story }) => (
              <tr key={request.id}>
                <td>
                  <Link to={`/user-stories/${request.id}`} className="request-title">
                    {request.key} · {request.title}
                  </Link>
                </td>
                <td>
                  <Badge status={request.status}>{request.status_label}</Badge>
                </td>
                <td>{request.votes}</td>
                <td>
                  {story ? (
                    <>
                      <Badge variant={story.status === 'approved' ? 'success' : 'dashed'}>
                        {story.key} · {story.status_label}
                      </Badge>{' '}
                      <span className="muted">{story.criteria.length} criteria</span>
                    </>
                  ) : (
                    <span className="muted">Not written yet</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

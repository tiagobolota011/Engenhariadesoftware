import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { mockApi } from '../test/mockApi'
import Roadmap from './Roadmap'

const roadmap = {
  can_edit: true,
  unplanned: [{ id: 4, key: 'REQ-004', title: 'Pay with MB WAY', status_label: 'Approved' }],
  releases: [
    {
      id: 1,
      name: 'v2.3',
      start_date: '2026-11-01',
      release_date: '2027-01-23',
      milestones: [{ id: 1, name: 'Beta testing', date: '2026-12-17' }],
      at_risk: true,
      risks: ['"Schedule an order in advance" is blocked by "Time slot service".'],
      features: [
        { id: 1, key: 'REQ-001', title: 'Time slot service', status: 'in_progress', status_label: 'In progress', depends_on: null, blocked: false },
        {
          id: 5,
          key: 'REQ-005',
          title: 'Schedule an order in advance',
          status: 'planned',
          status_label: 'Planned',
          depends_on: { id: 1, key: 'REQ-001', title: 'Time slot service' },
          blocked: true,
        },
      ],
    },
  ],
}

const show = () =>
  render(
    <MemoryRouter>
      <Roadmap />
    </MemoryRouter>,
  )

describe('Roadmap', () => {
  it('shows releases, the risk banner and the blocked feature', async () => {
    mockApi({ 'GET /api/roadmap/': { body: roadmap } })
    show()
    expect(await screen.findByText('v2.3 at risk')).toBeInTheDocument()
    expect(screen.getByText('Blocked')).toBeInTheDocument()
    expect(screen.getByText('depends on Time slot service', { selector: '.bar' })).toBeInTheDocument()
    expect(screen.getByText('Release 23 Jan 2027')).toBeInTheDocument()
    expect(screen.getByText(/Beta testing \(17 Dec 2026\)/)).toBeInTheDocument()
  })

  it('plans an approved request in a release', async () => {
    const api = mockApi({
      'GET /api/roadmap/': { body: roadmap },
      'POST /api/roadmap/releases/1/features/': { status: 204 },
    })
    show()
    await userEvent.selectOptions(await screen.findByLabelText('Approved request'), '4')
    await userEvent.selectOptions(screen.getAllByLabelText('Release')[0], '1')
    await userEvent.click(screen.getByRole('button', { name: 'Add to release' }))
    expect(api.calls.find((c) => c.key === 'POST /api/roadmap/releases/1/features/')?.body).toEqual({ request: 4 })
  })

  it('hides the editing forms from developers', async () => {
    mockApi({ 'GET /api/roadmap/': { body: { ...roadmap, can_edit: false } } })
    show()
    expect(await screen.findByText('v2.3 at risk')).toBeInTheDocument()
    expect(screen.queryByText('New release')).not.toBeInTheDocument()
    expect(screen.getByText('depends on Time slot service', { selector: 'div' })).toBeInTheDocument()
  })
})

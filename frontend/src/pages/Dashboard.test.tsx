import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { User } from '../api/types'
import { AuthContext } from '../auth/AuthContext'
import { mariana, mockApi, rui } from '../test/mockApi'
import Dashboard from './Dashboard'

function renderAs(user: unknown) {
  return render(
    <AuthContext.Provider value={{ user: user as User, signIn: async () => {}, signOut: async () => {} }}>
      <Dashboard />
    </AuthContext.Provider>,
  )
}

const data = {
  total: 10,
  by_status: [
    { status: 'submitted', label: 'Submitted', count: 4 },
    { status: 'released', label: 'Released', count: 2 },
  ],
  by_category: [{ name: 'Ordering', count: 6 }],
  decisions: { approved: 3, rejected: 1 },
  lead_time: { average: 12.5, median: 11, count: 2 },
  cycle_time: { average: null, median: null, count: 0 },
  released_per_week: [
    { week: '2026-11-30', count: 0 },
    { week: '2026-12-07', count: 2 },
  ],
  team_load: [{ team: 'Team Alpha', open_tasks: 4 }],
  releases: [{ name: 'v2.3', release_date: '2027-01-02', features: 4, released: 1, progress: 25 }],
  roadmap_progress: 25,
}

describe('Dashboard', () => {
  it('shows the numbers and the bars', async () => {
    mockApi({ 'GET /api/analytics/': { body: data } })
    renderAs(rui)

    expect(await screen.findByText('3 / 1')).toBeInTheDocument()
    expect(screen.getByText('75% approved')).toBeInTheDocument()
    expect(screen.getByText('12.5 d')).toBeInTheDocument()
    // Sem pedidos entregues a partir de "in progress", o cycle time fica vazio.
    expect(screen.getByText('—')).toBeInTheDocument()

    const byStatus = screen.getByRole('region', { name: 'By status' })
    expect(within(byStatus).getByText('Submitted')).toBeInTheDocument()
    // A maior barra ocupa a largura toda; as outras são proporcionais.
    const fills = byStatus.querySelectorAll<HTMLElement>('.chart-fill')
    expect(fills[0].style.width).toBe('100%')
    expect(fills[1].style.width).toBe('50%')

    const releases = screen.getByRole('region', { name: 'Roadmap progress by release' })
    expect(within(releases).getByText('1/4')).toBeInTheDocument()
    expect(releases.querySelector<HTMLElement>('.chart-fill')!.style.width).toBe('25%')

    const team = screen.getByRole('region', { name: 'Team load (open tasks)' })
    expect(within(team).getByText('Team Alpha')).toBeInTheDocument()
  })

  it('is only for the Product Owner and the Project Manager', () => {
    const api = mockApi({ 'GET /api/analytics/': { body: data } })
    renderAs({ ...mariana, role: 'developer' })
    expect(screen.getByText(/Only the Product Owner and the Project Manager/)).toBeInTheDocument()
    expect(api.count('GET /api/analytics/')).toBe(0)
  })

  it('says so when the dashboard cannot be loaded', async () => {
    mockApi({ 'GET /api/analytics/': { status: 403, body: { detail: 'Forbidden' } } })
    renderAs(rui)
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
  })
})

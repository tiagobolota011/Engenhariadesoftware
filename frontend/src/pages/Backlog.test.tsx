import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { AuthContext } from '../auth/AuthContext'
import type { User } from '../api/types'
import { mariana, mockApi, rui } from '../test/mockApi'
import Backlog from './Backlog'

const catarina = { ...mariana, id: 4, username: 'catarina', name: 'Catarina Reis', role: 'developer', role_label: 'Developer' }

const slotTask: Record<string, unknown> = {
  id: 11,
  title: 'Slot picker in checkout',
  status: 'in_progress',
  status_label: 'In progress',
  assignee: 'Catarina Reis',
  assignee_id: 4,
  reviewer: 'Rui Almeida',
  reviewer_id: 3,
}

function backlog(over: Record<string, unknown> = {}) {
  return {
    backlog: [
      { id: 44, key: 'REQ-004', title: 'Pay with MB WAY', status: 'approved', status_label: 'Approved', votes: 8, sprint_id: null, team_id: null, team: null, position: 0, tasks: [] },
    ],
    sprints: [
      {
        id: 2,
        name: 'Sprint 12',
        start_date: '2026-11-27',
        end_date: '2026-12-11',
        items: [
          { id: 41, key: 'REQ-001', title: 'Delivery time slots', status: 'in_progress', status_label: 'In progress', votes: 7, sprint_id: 2, team_id: 1, team: 'Team Alpha', position: 0, tasks: [slotTask] },
        ],
      },
    ],
    teams: [{ id: 1, name: 'Team Alpha', members: ['Catarina Reis'] }],
    people: [
      { id: 4, name: 'Catarina Reis', role: 'developer', role_label: 'Developer' },
      { id: 3, name: 'Rui Almeida', role: 'product_owner', role_label: 'Product Owner' },
    ],
    my_tasks: [],
    can_plan: true,
    ...over,
  }
}

function renderAs(user: unknown) {
  return render(
    <AuthContext.Provider value={{ user: user as User, signIn: async () => {}, signOut: async () => {} }}>
      <MemoryRouter initialEntries={['/backlog']}>
        <Routes>
          <Route path="/backlog" element={<Backlog />} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe('Backlog', () => {
  it('shows the sprint backlog with tasks and the product backlog', async () => {
    mockApi({ 'GET /api/backlog/': { body: backlog() } })
    renderAs(rui)
    expect(await screen.findByRole('heading', { name: /Sprint 12/ })).toHaveTextContent('1 request')
    const card = screen.getByText('REQ-001 · Delivery time slots').closest('.card') as HTMLElement
    expect(card).toHaveTextContent('7 votes · Team Alpha · 1 task')
    expect(within(card).getByText('Slot picker in checkout')).toBeInTheDocument()
    expect(screen.getByText('REQ-004 · Pay with MB WAY')).toBeInTheDocument()
  })

  it('lets the product owner move a request into a sprint and add a task', async () => {
    const api = mockApi({
      'GET /api/backlog/': { body: backlog() },
      'GET /api/auth/csrf/': { body: {} },
      'PATCH /api/backlog/items/44/': { status: 204 },
      'POST /api/backlog/items/44/tasks/': { status: 201, body: slotTask },
    })
    renderAs(rui)
    await userEvent.selectOptions(await screen.findByLabelText('Pay with MB WAY sprint'), '2')
    expect(api.calls.find((c) => c.key === 'PATCH /api/backlog/items/44/')?.body).toEqual({ sprint: 2 })
    await userEvent.type(screen.getByLabelText('New task for Pay with MB WAY'), 'MB WAY API')
    await userEvent.selectOptions(screen.getByLabelText('Assignee for the new task of Pay with MB WAY'), '4')
    await userEvent.click(within(screen.getByText('REQ-004 · Pay with MB WAY').closest('.card') as HTMLElement).getByRole('button', { name: 'Add task' }))
    expect(api.calls.find((c) => c.key === 'POST /api/backlog/items/44/tasks/')?.body).toEqual({ title: 'MB WAY API', assignee: 4, reviewer: null })
  })

  it('shows the server rule when a task cannot be done yet', async () => {
    mockApi({
      'GET /api/backlog/': { body: backlog() },
      'GET /api/auth/csrf/': { body: {} },
      'PATCH /api/backlog/tasks/11/': { status: 400, body: { status: ['A task can only be marked done from Review.'] } },
    })
    renderAs(rui)
    await userEvent.selectOptions(await screen.findByLabelText('Slot picker in checkout status'), 'done')
    expect(await screen.findByRole('alert')).toHaveTextContent('A task can only be marked done from Review.')
  })

  it('shows a developer their tasks with context and lets them update only their own', async () => {
    const other = { ...slotTask, id: 12, title: 'Slot capacity rules', assignee: null, assignee_id: null, reviewer: null, reviewer_id: null, status: 'todo', status_label: 'To do' }
    const data = backlog({ can_plan: false, my_tasks: [{ ...slotTask, request: { id: 41, key: 'REQ-001', title: 'Delivery time slots', description: 'Choose a two-hour window.' } }] })
    data.sprints[0].items[0].tasks = [slotTask, other] as never[]
    const api = mockApi({
      'GET /api/backlog/': { body: data },
      'GET /api/auth/csrf/': { body: {} },
      'PATCH /api/backlog/tasks/11/': { body: { ...slotTask, status: 'review', status_label: 'Review' } },
    })
    renderAs(catarina)
    expect(await screen.findByRole('heading', { name: 'My tasks' })).toBeInTheDocument()
    expect(screen.getByText('Choose a two-hour window.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Pay with MB WAY sprint')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Slot capacity rules status')).not.toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Slot picker in checkout status'), 'review')
    expect(api.calls.find((c) => c.key === 'PATCH /api/backlog/tasks/11/')?.body).toEqual({ status: 'review' })
  })

  it('keeps the tasks of a released request read-only', async () => {
    const data = backlog()
    data.sprints[0].items[0] = { ...data.sprints[0].items[0], status: 'released', status_label: 'Released', tasks: [{ ...slotTask, status: 'done', status_label: 'Done' }] }
    mockApi({ 'GET /api/backlog/': { body: data } })
    renderAs(rui)
    expect(await screen.findByText('Slot picker in checkout')).toBeInTheDocument()
    expect(screen.queryByLabelText('Slot picker in checkout status')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Delivery time slots sprint')).not.toBeInTheDocument()
  })

  it('says so when the backlog cannot be loaded', async () => {
    mockApi({ 'GET /api/backlog/': { status: 500, body: {} } })
    renderAs(rui)
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
  })
})

import { api } from './client'
import type { Backlog, BacklogTask, TaskStatus } from './types'

export const getBacklog = () => api<Backlog>('/api/backlog/')

export const createSprint = (body: { name: string; start_date: string; end_date: string }) =>
  api<{ id: number }>('/api/backlog/sprints/', { method: 'POST', body })

export const createTeam = (body: { name: string; members: number[] }) =>
  api<{ id: number }>('/api/backlog/teams/', { method: 'POST', body })

/** Move o pedido para um sprint (`null` = backlog geral) e/ou atribui a equipa. */
export const updateItem = (requestId: number, body: { sprint?: number | null; team?: number | null }) =>
  api<void>(`/api/backlog/items/${requestId}/`, { method: 'PATCH', body })

export const addTask = (requestId: number, body: { title: string; assignee: number | null; reviewer: number | null }) =>
  api<BacklogTask>(`/api/backlog/items/${requestId}/tasks/`, { method: 'POST', body })

export const updateTask = (
  taskId: number,
  body: { status?: TaskStatus; assignee?: number | null; reviewer?: number | null },
) => api<BacklogTask>(`/api/backlog/tasks/${taskId}/`, { method: 'PATCH', body })

import { api } from './client'
import type { Roadmap } from './types'

export const getRoadmap = () => api<Roadmap>('/api/roadmap/')

export const createRelease = (body: { name: string; start_date: string; release_date: string }) =>
  api<{ id: number }>('/api/roadmap/', { method: 'POST', body })

export const addMilestone = (releaseId: number, body: { name: string; date: string }) =>
  api<{ id: number }>(`/api/roadmap/releases/${releaseId}/milestones/`, { method: 'POST', body })

/** Põe o pedido na release; um pedido aprovado passa a "Planned". */
export const planFeature = (releaseId: number, requestId: number) =>
  api<void>(`/api/roadmap/releases/${releaseId}/features/`, { method: 'POST', body: { request: requestId } })

export const setDependency = (requestId: number, dependsOn: number | null) =>
  api<void>(`/api/roadmap/features/${requestId}/`, { method: 'PATCH', body: { depends_on: dependsOn } })

export const removeFeature = (requestId: number) =>
  api<void>(`/api/roadmap/features/${requestId}/`, { method: 'DELETE' })

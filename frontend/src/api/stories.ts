import { api } from './client'
import type { Story, StoryDraft, StoryListRow, StoryPage, TraceRow } from './types'

export const listStories = () => api<StoryListRow[]>('/api/stories/')

export const getStory = (requestId: number | string) => api<StoryPage>(`/api/requests/${requestId}/story/`)

/** Rascunho do Claude (ou um formulário vazio se a IA não responder); não guarda nada. */
export const generateStory = (requestId: number) =>
  api<StoryDraft>(`/api/requests/${requestId}/story/generate/`, { method: 'POST' })

export const saveStory = (
  requestId: number,
  body: { text: string; criteria: string[]; approve: boolean; generated_by_ai: boolean },
) => api<Story>(`/api/requests/${requestId}/story/`, { method: 'PUT', body })

export const listTraceability = () => api<TraceRow[]>('/api/traceability/')

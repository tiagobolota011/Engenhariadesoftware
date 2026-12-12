export type Role = 'customer' | 'product_owner' | 'developer' | 'project_manager'

export type User = {
  id: number
  username: string
  name: string
  role: Role
  role_label: string
  workspace: { id: number; name: string }
}

export type Category = { id: number; name: string }

export type RequestStatus =
  | 'submitted'
  | 'under_review'
  | 'approved'
  | 'rejected'
  | 'planned'
  | 'in_progress'
  | 'released'

export type RequestSummary = {
  id: number
  key: string
  title: string
  category: Category
  tags: string[]
  status: RequestStatus
  status_label: string
  votes: number
  voted: boolean
  my_role: 'created' | 'voted' | null
  author_name: string
  created_at: string
  updated_at: string
}

export type Comment = {
  id: number
  author_name: string
  author_role: string
  body: string
  is_decision: boolean
  created_at: string
}

export type RequestDetail = RequestSummary & {
  description: string
  importance: string
  version: number
  comments: Comment[]
  versions: { number: number; actor_name: string; summary: string; created_at: string }[]
  assessment: { impact: number | null; effort: number | null } | null
  can_assess: boolean
  can_edit: boolean
  next_statuses: { value: RequestStatus; label: string }[]
}

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] }

export type PriorityRow = {
  id: number
  key: string
  title: string
  category: string
  category_id: number
  votes: number
  impact: number | null
  effort: number | null
  score: number | null
  manual: boolean
  manual_rank: number | null
  override_reason: string
}

export type Suggestion = {
  /** 'ai' = ordem proposta pelo Claude; 'rules' = ordem por pontuação (sem IA). */
  source: 'ai' | 'rules'
  basis: string
  items: { id: number; key: string; title: string; reason: string }[]
}

export type PublicRoadmap = Record<
  'planned' | 'in_progress' | 'released',
  { id: number; title: string; category: string }[]
>

export type NotificationKind = 'mention' | 'status' | 'decision'

export type AppNotification = {
  id: number
  kind: NotificationKind
  kind_label: string
  message: string
  actor_name: string
  request_id: number
  read: boolean
  created_at: string
}

export type NotificationList = { unread: number; results: AppNotification[] }

export type Member = { username: string; name: string; role_label: string }

/** User Story de um pedido (UC-07). */
export type Story = {
  id: number
  key: string
  text: string
  status: 'draft' | 'approved'
  status_label: string
  generated_by_ai: boolean
  criteria: string[]
  approved_by: string | null
  approved_at: string | null
  updated_at: string
}

export type StoryRequest = {
  id: number
  key: string
  title: string
  status: RequestStatus
  status_label: string
  votes: number
}

export type StoryListRow = { request: StoryRequest; story: Story | null }

export type StoryPage = {
  request: StoryRequest & {
    description: string
    category: string
    tags: string[]
    impact: number | null
    effort: number | null
    decision: string
  }
  story: Story | null
  can_edit: boolean
}

export type StoryDraft = { available: boolean; text: string; criteria: string[]; generated_by_ai: boolean }

/** Linha da vista de rastreabilidade: Pedido → User Story → Tarefas (WF-08). */
export type TraceRow = {
  request: StoryRequest
  story: Story
  latest_customer_comment: { author_name: string; body: string } | null
  tasks: { id: number; title: string; status: string; assignee: string | null }[]
}

/** Roadmap (UC-04, WF-09). */
export type RoadmapFeature = {
  id: number
  key: string
  title: string
  status: RequestStatus
  status_label: string
  depends_on: { id: number; key: string; title: string } | null
  blocked: boolean
}

export type Release = {
  id: number
  name: string
  start_date: string
  release_date: string
  milestones: { id: number; name: string; date: string }[]
  features: RoadmapFeature[]
  at_risk: boolean
  risks: string[]
}

export type Roadmap = {
  releases: Release[]
  unplanned: { id: number; key: string; title: string; status_label: string }[]
  can_edit: boolean
}

/** Backlog (UC-05, UC-11, WF-06). */
export type TaskStatus = 'todo' | 'in_progress' | 'review' | 'done'

export type BacklogTask = {
  id: number
  title: string
  status: TaskStatus
  status_label: string
  assignee: string | null
  assignee_id: number | null
  reviewer: string | null
  reviewer_id: number | null
}

export type BacklogItem = {
  id: number
  key: string
  title: string
  status: RequestStatus
  status_label: string
  votes: number
  sprint_id: number | null
  team_id: number | null
  team: string | null
  position: number
  tasks: BacklogTask[]
}

export type BacklogSprint = { id: number; name: string; start_date: string; end_date: string; items: BacklogItem[] }

export type Backlog = {
  backlog: BacklogItem[]
  sprints: BacklogSprint[]
  teams: { id: number; name: string; members: string[] }[]
  people: { id: number; name: string; role: Role; role_label: string }[]
  my_tasks: (BacklogTask & { request: { id: number; key: string; title: string; description: string } })[]
  can_plan: boolean
}

/** Tempo em dias (média e mediana) e quantos pedidos entraram no cálculo. */
export type TimeSummary = { average: number | null; median: number | null; count: number }

export type Dashboard = {
  total: number
  by_status: { status: RequestStatus; label: string; count: number }[]
  by_category: { name: string; count: number }[]
  decisions: { approved: number; rejected: number }
  lead_time: TimeSummary
  cycle_time: TimeSummary
  released_per_week: { week: string; count: number }[]
  team_load: { team: string; open_tasks: number }[]
  releases: { name: string; release_date: string; features: number; released: number; progress: number }[]
  roadmap_progress: number
}

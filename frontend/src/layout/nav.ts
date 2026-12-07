import type { Role } from '../api/types'

const TEAM: Role[] = ['product_owner', 'developer', 'project_manager']
const EVERYONE: Role[] = ['customer', ...TEAM]

/** As nove entradas do menu dos wireframes e os papéis que as veem. */
export const NAV: { to: string; label: string; icon: string; roles: Role[] }[] = [
  { to: '/requests', icon: 'requests', label: 'Requests', roles: EVERYONE },
  { to: '/my-requests', icon: 'mine', label: 'My Requests', roles: EVERYONE },
  { to: '/prioritization', icon: 'prioritization', label: 'Prioritization', roles: ['product_owner'] },
  { to: '/backlog', icon: 'backlog', label: 'Backlog', roles: TEAM },
  { to: '/user-stories', icon: 'stories', label: 'User Stories', roles: ['product_owner', 'developer'] },
  { to: '/traceability', icon: 'traceability', label: 'Traceability', roles: TEAM },
  { to: '/roadmap', icon: 'roadmap', label: 'Roadmap', roles: TEAM },
  { to: '/dashboard', icon: 'dashboard', label: 'Dashboard', roles: ['product_owner', 'project_manager'] },
  { to: '/notifications', icon: 'notifications', label: 'Notifications', roles: EVERYONE },
]

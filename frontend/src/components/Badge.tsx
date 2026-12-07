import type { ReactNode } from 'react'

type Props = {
  variant?: 'outline' | 'filled' | 'dashed' | 'success'
  /** Estado de um pedido (ex.: "under_review"): dá a cor desse estado ao selo. */
  status?: string
  children: ReactNode
}

/** Selo dos wireframes: contorno, preenchido, tracejado, sucesso ou com a cor do estado. */
export default function Badge({ variant = 'outline', status, children }: Props) {
  if (status) return <span className={`badge badge-status status-${status}`}>{children}</span>
  return <span className={`badge badge-${variant}`}>{children}</span>
}

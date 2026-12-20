import type { CSSProperties } from 'react'

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  const first = parts[parts.length - 2][0] ?? ''
  const last = parts[parts.length - 1][0] ?? ''
  return (first + last).toUpperCase()
}

export function avatarTone(id: string): number {
  let hash = 0
  for (let i = 0; i < id.length; i++) {
    hash = (hash * 31 + id.charCodeAt(i)) | 0
  }
  return Math.abs(hash) % 8
}

export function Avatar({
  id,
  name,
  size = 'md',
}: {
  id: string
  name: string
  size?: 'sm' | 'md' | 'lg'
}) {
  return (
    <span
      className={`avatar avatar-${size} tone-${avatarTone(id)}`}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  )
}

export type StatTone = 'jade' | 'warm' | 'warn' | 'calm'

export function StatRow({
  label,
  value,
  tone = 'jade',
}: {
  label: string
  value: number | null | undefined
  tone?: StatTone
}) {
  const num = typeof value === 'number' ? Math.max(0, Math.min(100, value)) : null
  const style = num != null ? ({ '--pct': `${num}%` } as CSSProperties) : undefined
  return (
    <div className="stat-row">
      <span className="stat-label">{label}</span>
      {num != null ? (
        <span className={`stat-track tone-${tone}`}>
          <span className="stat-fill" style={style} />
          <meter className="sr-meter" min={0} max={100} value={num} aria-label={label} />
        </span>
      ) : (
        <span className="stat-empty" aria-hidden="true" />
      )}
      <b className="stat-num">{num ?? '—'}</b>
    </div>
  )
}

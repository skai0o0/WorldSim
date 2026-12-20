import { useState } from 'react'
import { CaretDown, LockSimple, Check, ArrowRight } from '@phosphor-icons/react'
import { rules } from './ZoneEditor'
import { at } from './lifeText'
import type { components } from './schema'
type View = components['schemas']['PlayView']
type Place = components['schemas']['Place']
type Props = { v: View; send: (text: string) => Promise<void> }

export function area(v: View, site: unknown, key: unknown) {
  return v.package.places.find((p) => p.id === site)?.zones?.find((z) => z.id === key)?.name
}

export function LocationBar({ v, send, site, locked }: { site: Place; locked: boolean } & Props) {
  const [open, setOpen] = useState(false)
  const me = v.residents.find((r) => r.id === v.actor)!
  const t = v.table
  if (!me.zone || !site.zones?.length || !t) return null
  const objects = t.objects.map((i) => i.name)
  const summary = [
    t.water ? t.water + ' ly nước' : '',
    t.empty ? t.empty + ' ly rỗng' : '',
    t.refills ? 'Bình còn ' + t.refills + ' ly' : '',
    ...objects,
  ].filter(Boolean)
  return (
    <section className="play-zones" aria-label="Các khu trong địa điểm">
      <div className="zone-row">
        {site.zones.map((z) => {
          const path = v.paths[z.id]
          const here = z.id === me.zone
          return (
            <button
              key={z.id}
              type="button"
              disabled={locked || !!v.phone_call || here || !path}
              aria-label={
                here ? 'Đang ở ' + z.name : path ? 'Đi tới ' + z.name : 'Không thể vào ' + z.name
              }
              aria-current={here ? 'location' : undefined}
              title={
                path?.length ? path.map((k) => area(v, site.id, k)).join(' → ') : rules[z.access]
              }
              onClick={() => {
                setOpen(false)
                void send('*Tôi đi đến ' + z.name + '.*')
              }}
            >
              {here ? <Check size={14} weight="bold" /> : !path ? <LockSimple size={14} /> : null}
              {z.name}
              {!here && <small>{path ? path.length + ' phút' : rules[z.access]}</small>}
            </button>
          )
        })}
      </div>
      <button className="zone-summary" aria-expanded={open} onClick={() => setOpen(!open)}>
        <b>Trên bàn</b>
        <span>{summary.join(' · ') || 'Không có gì'}</span>
        {(t.held || v.glass) && (
          <b>Cầm {t.held?.name ?? (v.glass === 'full' ? 'ly nước' : 'ly rỗng')}</b>
        )}
        <CaretDown size={15} />
      </button>
      {open && (
        <fieldset className="zone-table" disabled={locked || !!v.phone_call}>
          <ObjectActions v={v} send={send} />
        </fieldset>
      )}
    </section>
  )
}

export function ObjectActions({ v, send }: Props) {
  const t = v.table
  if (!t) return null
  const free = !v.glass && !t.held
  return (
    <>
      <button onClick={() => void send('*Tôi nhìn quanh.*')}>Nhìn quanh</button>
      {free && (
        <button onClick={() => void send('*Tôi cầm ly nước trên bàn lên.*')}>Cầm ly nước</button>
      )}
      {free && !!t.empty && (
        <button onClick={() => void send('*Tôi cầm ly rỗng.*')}>Cầm ly rỗng</button>
      )}
      {v.glass === 'empty' && (
        <button onClick={() => void send('*Tôi rót nước vào ly.*')}>Rót nước</button>
      )}
      {v.glass === 'full' && (
        <button onClick={() => void send('*Tôi uống nước.*')}>Uống nước</button>
      )}
      {v.glass && <button onClick={() => void send('*Tôi đặt ly xuống.*')}>Đặt ly xuống</button>}
      {t.objects.map((item) => (
        <span key={item.id}>
          <button onClick={() => void send('*Tôi xem ' + item.name + '.*')}>Xem {item.name}</button>
          {item.readable_text && (
            <button onClick={() => void send('*Tôi đọc ' + item.name + '.*')}>
              Đọc {item.name}
            </button>
          )}
          {free && item.portable && (
            <button onClick={() => void send('*Tôi cầm ' + item.name + '.*')}>
              Cầm {item.name}
            </button>
          )}
          {free && item.wearable && (
            <button onClick={() => void send('*Tôi mặc ' + item.name + '.*')}>
              Mặc {item.name}
            </button>
          )}
          {item.affordances?.map((aff) => (
            <button
              key={aff.id}
              onClick={() =>
                void send('*Tôi ' + (aff.aliases?.[0] || aff.label.toLowerCase()) + '.*')
              }
            >
              {aff.label}
            </button>
          ))}
        </span>
      ))}
      {t.held && (
        <button onClick={() => void send('*Tôi đặt ' + t.held!.name + ' xuống.*')}>
          Đặt {t.held.name} xuống
        </button>
      )}
    </>
  )
}

type Stock = Record<'water' | 'refills' | 'empty', number>
type Indoor = {
  actor: string
  at: number
  site: string
  zone: string
  kind: string
  witnesses: string[]
  before?: Stock
  after?: Stock
}
const activity: Record<string, string> = {
  entry: 'Vào',
  leave: 'Rời',
  arrive: 'Tới',
  defer: 'Hoãn nghỉ uống nước',
  unreachable: 'Không có lối tới chỗ uống nước',
  shift_due: 'Không kịp quay về trước khi hết ca',
  drink: 'Uống nước',
  empty: 'Không có ly đầy và không rót được',
}

function IndoorLog({ v, rows }: { v: View; rows: Indoor[] }) {
  const name = (id: string) => v.residents.find((p) => p.id === id)?.name
  return (
    <details open={rows.length <= 10} className="play-episode indoor-log">
      <summary>Sinh hoạt trong khu · {rows.length}</summary>
      {rows.map((e, i) => {
        const others = e.witnesses.filter((a) => a !== e.actor)
        return (
          <div key={i}>
            <time>{at(e.at % 1440)}</time>
            <div>
              <b>{name(e.actor)}</b> · {activity[e.kind]} · {area(v, e.site, e.zone)}
              {e.kind === 'drink' && e.before && e.after && (
                <small>
                  {e.after.water < e.before.water
                    ? 'Ly đầy ' +
                      e.before.water +
                      ' → ' +
                      e.after.water +
                      ' · Ly rỗng ' +
                      e.before.empty +
                      ' → ' +
                      e.after.empty
                    : 'Bình nước ' + e.before.refills + ' → ' + e.after.refills + ' lần rót'}
                </small>
              )}
              {e.witnesses.length > 0 && (
                <small>
                  {others.length
                    ? 'Người thấy · ' + others.map(name).join(', ')
                    : 'Chỉ ' + name(e.actor) + ' biết'}
                </small>
              )}
            </div>
          </div>
        )
      })}
    </details>
  )
}

export function SpaceTrace({ v, step }: { v: View; step: View['trace'][number] }) {
  const path = step.route as { site: string; zones: string[]; minutes: number } | undefined
  const change = step.surface as
    | { site: string; zone?: string; before: Record<string, number>; after: Record<string, number> }
    | undefined
  const indoor = Array.isArray(step.indoor) ? <IndoorLog v={v} rows={step.indoor} /> : null
  if (!path && !change) return indoor
  return (
    <>
      <div className="play-episode">
        {path && (
          <>
            <b>Đường đi · {path.minutes} phút</b>
            <div className="zone-trace">
              {path.zones.map((id, i) => (
                <span key={id}>
                  {i > 0 && <ArrowRight size={12} />} {area(v, path.site, id)}
                </span>
              ))}
            </div>
          </>
        )}
        {change && (
          <>
            <b>
              Trên bàn ·{' '}
              {area(v, change.site, change.zone) ??
                v.package.places.find((p) => p.id === change.site)?.name}
            </b>
            {Object.entries({ water: 'Ly nước', empty: 'Ly rỗng', refills: 'Bình nước' }).map(
              ([key, title]) => (
                <p key={key}>
                  {title} · {change.before[key]} → {change.after[key]}
                  {key === 'refills' ? ' lần rót' : ''}
                </p>
              ),
            )}
          </>
        )}
      </div>
      {indoor}
    </>
  )
}

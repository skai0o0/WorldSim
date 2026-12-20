import { useState } from 'react'
import type { components } from './schema'
import type { Package } from './worldDraft'
import './zones.css'

type Schema = components['schemas']
type Zone = Schema['Zone']
type Place = Schema['Place']
type Prop = Schema['Furnishing']

export const rules: Record<Zone['access'], string> = {
  public: 'Mọi người',
  staff: 'Người làm tại đây',
  home: 'Người sống tại đây',
  listed: 'Theo danh sách',
  closed: 'Đóng cửa',
}

function newKey(prefix: string) {
  return prefix + '_' + crypto.randomUUID().replaceAll('-', '').slice(0, 18)
}
function blank(name: string, links: string[] = []): Zone {
  return {
    id: newKey('area'),
    name,
    links,
    access: 'public',
    water: 0,
    refills: 0,
    water_point: false,
    privacy: 'public',
    lockable: false,
    locked: false,
  }
}
function flip(values: string[] = [], id: string) {
  return values.includes(id) ? values.filter((x) => x !== id) : [...values, id]
}

export function restaurant(): Zone[] {
  return [
    { ...blank('Cửa quán'), id: 'entrance', links: ['counter', 'store'] },
    { ...blank('Quầy cơm'), id: 'counter', links: ['window', 'water'], stations: ['resident_01'] },
    {
      ...blank('Bàn sát cửa'),
      id: 'window',
      stations: ['resident_03'],
      water: 1,
      refills: 1,
      objects: [
        {
          id: 'menu',
          name: 'Thực đơn',
          description: 'Mực tím ghi món hôm nay là cá kho tộ với canh chua.',
          portable: true,
          initial_state: '',
          readable_text: '',
          wearable: false,
        },
        {
          id: 'lamp',
          name: 'Đèn bàn',
          description: 'Chân đèn bắt vít vào mặt bàn.',
          portable: false,
          initial_state: '',
          readable_text: '',
          wearable: false,
        },
      ],
    },
    { ...blank('Kệ nước'), id: 'water', water_point: true, water: 1, refills: 2 },
    { ...blank('Kho riêng'), id: 'store', access: 'listed', allowed: ['resident_01'] },
  ]
}

export default function ZoneEditor({
  place,
  people,
  change,
}: {
  place: Place
  people: Package['people']
  change: (zones: Zone[]) => void
}) {
  const zones = place.zones ?? []
  const [current, setCurrent] = useState(0)
  const index = Math.min(current, Math.max(zones.length - 1, 0))
  const zone = zones[index]
  const objects = zone?.objects ?? []
  function update(fields: Partial<Zone>) {
    change(zones.map((z, i) => (i === index ? { ...z, ...fields } : z)))
  }
  function edit(item: Prop, patch: Partial<Prop>) {
    update({ objects: objects.map((o) => (o === item ? { ...o, ...patch } : o)) })
  }
  function toggleLink(other: Zone) {
    const exists = zone.links?.includes(other.id) || other.links?.includes(zone.id)
    change(
      zones.map((z) =>
        z === zone
          ? {
              ...z,
              links: exists
                ? z.links?.filter((k) => k !== other.id)
                : [...(z.links ?? []), other.id],
            }
          : z === other
            ? { ...z, links: z.links?.filter((k) => k !== zone.id) }
            : z,
      ),
    )
  }
  function add() {
    change([
      ...zones,
      blank(zones.length ? 'Khu ' + (zones.length + 1) : 'Lối vào', zone ? [zone.id] : []),
    ])
    setCurrent(zones.length)
  }
  function remove() {
    change(
      zones
        .filter((z) => z !== zone)
        .map((z) => ({ ...z, links: z.links?.filter((k) => k !== zone.id) })),
    )
    setCurrent(0)
  }
  return (
    <details className="zone-editor">
      <summary>Chia khu và đặt đồ · {zones.length}/16</summary>
      <p>
        Áp dụng khi vào vai. Mỗi lối đi mất một phút. Cư dân chỉ nghe và nhìn thấy người trong cùng
        khu. Bản chạy thử theo ngày vẫn gộp mỗi địa điểm thành một khu.
      </p>
      <div className="zone-choices">
        {zones.map((z, i) => (
          <button key={z.id} type="button" aria-pressed={i === index} onClick={() => setCurrent(i)}>
            {z.name || 'Chưa đặt tên'}
          </button>
        ))}
        <button type="button" disabled={zones.length >= 16} onClick={add}>
          {zones.length ? '+ Thêm khu' : 'Tạo khu lối vào'}
        </button>
      </div>
      {zone && (
        <>
          <div className="zone-fields">
            <label>
              Tên khu
              <input
                maxLength={80}
                value={zone.name}
                onChange={(e) => update({ name: e.target.value })}
              />
            </label>
            <label>
              Ai được vào
              <select
                disabled={!index}
                value={zone.access}
                onChange={(e) => update({ access: e.target.value as Zone['access'] })}
              >
                {Object.entries(rules).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Mức riêng tư
              <select
                value={zone.privacy ?? 'public'}
                onChange={(e) =>
                  update({ privacy: e.target.value as NonNullable<Zone['privacy']> })
                }
              >
                <option value="public">Công cộng</option>
                <option value="semi_private">Bán riêng tư</option>
                <option value="private">Riêng tư</option>
              </select>
            </label>
            <label>
              <input
                type="checkbox"
                disabled={!index}
                checked={!!zone.lockable}
                onChange={(e) =>
                  update({
                    lockable: e.target.checked,
                    locked: e.target.checked ? zone.locked : false,
                  })
                }
              />{' '}
              Có khóa cửa
            </label>
          </div>
          {!index && <small>Đây là lối ra vào chung. Nhân vật bạn điều khiển bắt đầu ở đây.</small>}
          {zone.access === 'listed' && (
            <>
              <b>Người được phép vào</b>
              <div className="zone-choices">
                {people.map((p) => (
                  <button
                    type="button"
                    key={p.id}
                    aria-pressed={zone.allowed?.includes(p.id) ?? false}
                    onClick={() => update({ allowed: flip(zone.allowed, p.id) })}
                  >
                    {p.name}
                  </button>
                ))}
              </div>
            </>
          )}
          {zones.length > 1 && (
            <>
              <b>Nối hai chiều với</b>
              <div className="zone-choices">
                {zones
                  .filter((z) => z !== zone)
                  .map((o) => (
                    <button
                      key={o.id}
                      type="button"
                      aria-pressed={!!(zone.links?.includes(o.id) || o.links?.includes(zone.id))}
                      onClick={() => toggleLink(o)}
                    >
                      {o.name}
                    </button>
                  ))}
              </div>
            </>
          )}
          <b>Cư dân thường ở khu này</b>
          <small>
            Chọn lại để chuyển từ khu cũ. Nếu không được phép vào, người đó ở lối vào chung.
          </small>
          <div className="zone-choices">
            {people
              .filter((p) => p.home === place.id || p.work === place.id)
              .map((p) => (
                <button
                  type="button"
                  key={p.id}
                  aria-pressed={zone.stations?.includes(p.id) ?? false}
                  onClick={() =>
                    change(
                      zones.map((z) => ({
                        ...z,
                        stations:
                          z === zone
                            ? flip(z.stations, p.id)
                            : z.stations?.filter((id) => id !== p.id),
                      })),
                    )
                  }
                >
                  {p.name}
                </button>
              ))}
          </div>
          <div className="zone-fields">
            <label>
              Ly nước trên bàn
              <input
                type="number"
                min={0}
                max={100}
                value={zone.water}
                onChange={(e) =>
                  update({ water: Math.max(0, Math.min(100, Math.trunc(+e.target.value))) })
                }
              />
            </label>
            <label>
              Số ly còn rót được từ bình
              <input
                type="number"
                min={0}
                max={100}
                value={zone.refills}
                onChange={(e) =>
                  update({ refills: Math.max(0, Math.min(100, Math.trunc(+e.target.value))) })
                }
              />
            </label>
          </div>
          <div className="zone-choices">
            <button
              type="button"
              aria-pressed={!!zone.water_point}
              onClick={() => update({ water_point: !zone.water_point })}
            >
              Chỗ uống nước giữa ca
            </button>
          </div>
          <small>
            {zone.water_point
              ? 'Người làm ở đây có thể ghé uống nước trong ca dài. Họ dùng chung ly và nước trên bàn này.'
              : 'Bật để người làm ở đây biết có thể ghé lấy nước. Họ vẫn cần có lối vào.'}
          </small>
          {objects.map((o) => (
            <div className="zone-item" key={o.id}>
              <label>
                Tên đồ vật
                <input
                  value={o.name}
                  maxLength={80}
                  onChange={(e) => edit(o, { name: e.target.value })}
                />
              </label>
              <label>
                Khi xem kỹ
                <input
                  value={o.description}
                  maxLength={180}
                  onChange={(e) => edit(o, { description: e.target.value })}
                />
              </label>
              <div className="zone-choices">
                <button
                  type="button"
                  aria-pressed={o.portable}
                  onClick={() => edit(o, { portable: !o.portable })}
                >
                  {o.portable ? 'Có thể cầm' : 'Chỉ để xem'}
                </button>
                <button
                  type="button"
                  onClick={() => update({ objects: objects.filter((x) => x !== o) })}
                >
                  Bỏ đồ vật
                </button>
              </div>
            </div>
          ))}
          <div className="zone-choices">
            <button
              type="button"
              disabled={objects.length >= 12}
              onClick={() =>
                update({
                  objects: [
                    ...objects,
                    {
                      id: newKey('item'),
                      name: '',
                      description: '',
                      portable: false,
                      initial_state: '',
                      readable_text: '',
                      wearable: false,
                    },
                  ],
                })
              }
            >
              Thêm đồ vật
            </button>
            {(index > 0 || zones.length === 1) && (
              <button type="button" onClick={remove}>
                Bỏ khu này
              </button>
            )}
          </div>
        </>
      )}
    </details>
  )
}

import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowCounterClockwise,
  ArrowUp,
  BowlFood,
  ClockCounterClockwise,
  CalendarBlank,
  ChatCircleText,
  Check,
  Copy,
  EnvelopeSimple,
  FlowArrow,
  MapTrifold,
  Plus,
  SidebarSimple,
  Stop,
  X,
} from '@phosphor-icons/react'
import '@fontsource-variable/newsreader'
import '@fontsource-variable/plus-jakarta-sans'
import {
  api,
  ApiError,
  issue,
  time,
  type Chat,
  type Command,
  type History,
  type Profile,
  type Receipt,
  type Snapshot,
} from './api'
import Inspector from './Inspector'
import Neighborhood from './Neighborhood'
import Play from './Play'
import ModelSettings, { modelName, restoreProfile } from './ModelSettings'
import './style.css'

const ScenePlayer = lazy(() => import('./ScenePlayer'))

const examples = [
  {
    icon: BowlFood,
    label: 'Vào quán cơm',
    text: null,
  },
  {
    icon: EnvelopeSimple,
    label: 'Tin nhắn cho chị',
    text: 'Chị Mai nhắn “Khoan chuyển cọc nha em. Giờ chị gọi được không?”. Giúp mình nhắn chị là mình đang đứng quầy, lát mình gọi lại.',
  },
  {
    icon: CalendarBlank,
    label: 'Chuyện đổi ca',
    text: 'Mình muốn nhờ anh Huy đứng quầy thay chiều mai mà hơi ngại. Nói thế nào cho tự nhiên nhỉ?',
  },
]

function App() {
  const [route, setRoute] = useState(location.hash)
  useEffect(() => {
    const navigate = () => setRoute(location.hash)
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  function enterScene() {
    location.hash = 'counter'
  }
  const [profile, setProfile] = useState<Profile>()
  const [profiles, setProfiles] = useState<Profile[]>([])
  const [chats, setChats] = useState<Chat[]>([])
  const [chat, setChat] = useState<History>()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [reconnecting, setReconnecting] = useState(false)
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [sidebar, setSidebar] = useState(window.innerWidth > 850)
  const [inspector, setInspector] = useState(false)
  const [selected, setSelected] = useState<string>()
  const [copied, setCopied] = useState('')
  const [pending, setPending] = useState<{ cid: string; command: Command }>()
  const input = useRef<HTMLTextAreaElement>(null)
  const scroll = useRef<HTMLDivElement>(null)
  const current = useRef('')
  const follow = useRef(true)
  const active = chat?.active_turn_id
  const messages = chat?.messages ?? []
  const last = messages.at(-1)
  const focusId = selected ?? last?.turn_id
  const mobile = () => window.innerWidth <= 850

  async function reload(cid: string) {
    const [data, list] = await Promise.all([
      api<History>('conversations/' + cid),
      api<Chat[]>('conversations'),
    ])
    if (current.current === cid) {
      setChat(data)
      setChats(list)
    }
  }

  function select(cid = '') {
    if (pending) return
    current.current = cid
    follow.current = true
    localStorage.setItem('worldsim.chat', cid)
    setChat(undefined)
    setSelected(undefined)
    setText('')
    setSnapshot(undefined)
    setError('')
    if (mobile()) setSidebar(false)
    if (!cid) {
      input.current?.focus()
      return
    }
    setBusy(true)
    reload(cid)
      .catch(() => setError(issue('not_found')))
      .finally(() => setBusy(false))
  }

  useEffect(() => {
    const small = window.matchMedia('(max-width: 850px)')
    const resize = () => {
      setSidebar(!small.matches)
      if (small.matches) setInspector(false)
    }
    small.addEventListener('change', resize)
    async function start() {
      const models = await api<Profile[]>('profiles')
      setProfiles(models)
      setProfile(restoreProfile(models))
      const list = await api<Chat[]>('conversations')
      setChats(list)
      const cid = localStorage.getItem('worldsim.chat')
      if (cid && list.some((c) => c.id === cid)) {
        current.current = cid
        await reload(cid)
      }
    }
    start()
      .catch(() => setError('Chưa kết nối được máy chủ. Hãy tải lại trang.'))
      .finally(() => setBusy(false))
    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape' && !document.querySelector('dialog[open]')) {
        setInspector(false)
        if (mobile()) setSidebar(false)
      }
    }
    window.addEventListener('keydown', escape)
    return () => {
      window.removeEventListener('keydown', escape)
      small.removeEventListener('change', resize)
    }
  }, [])

  useEffect(() => {
    setReconnecting(false)
    setSnapshot(undefined)
    if (!active) return
    const cid = current.current
    const source = new EventSource('/api/turns/' + active + '/events')
    source.addEventListener('snapshot', (event) => {
      setReconnecting(false)
      setSnapshot(JSON.parse(event.data))
    })
    source.addEventListener('terminal', () => {
      source.close()
      setReconnecting(false)
      reload(cid).catch(() => setError('Hãy tải lại để xem kết quả đã lưu.'))
    })
    source.onerror = () => {
      setReconnecting(true)
      if (source.readyState === EventSource.CLOSED) {
        reload(cid).catch(() => setError('Hãy tải lại trang để kết nối với máy chủ.'))
      }
    }
    return () => source.close()
  }, [active])

  useEffect(() => {
    const box = scroll.current
    if (box && follow.current) box.scrollTop = box.scrollHeight
  }, [messages, snapshot, inspector])
  useEffect(() => {
    const el = input.current
    if (el) {
      el.style.height = 'auto'
      el.style.height = Math.min(156, el.scrollHeight) + 'px'
    }
  }, [text])

  async function send(retryOf?: string, retryText?: string) {
    const value = (retryText ?? text).trim()
    if (busy || active || !profile?.configured || (!pending && !value)) return
    setBusy(true)
    setError('')
    setSelected(undefined)
    follow.current = true
    let attempt = pending
    try {
      if (!attempt) {
        const target = chat ?? (await api<Chat>('conversations', {}))
        current.current = target.id
        localStorage.setItem('worldsim.chat', target.id)
        attempt = {
          cid: target.id,
          command: {
            client_turn_id: crypto.randomUUID(),
            text: value,
            expected_revision: target.revision,
            retry_of: retryOf,
            profile_id: profile.id,
            reasoning: profile.reasoning,
            reasoning_budget: profile.budget,
            max_tokens: profile.max_tokens,
          },
        }
      }
      await api<Receipt>('conversations/' + attempt.cid + '/turns', attempt.command)
      if (!attempt.command.retry_of)
        setText((previous) => (previous.trim() === attempt?.command.text ? '' : previous))
      await reload(attempt.cid)
      setPending(undefined)
      input.current?.focus()
    } catch (e) {
      if (e instanceof ApiError && (e.status < 500 || e.message === 'missing_key')) {
        setPending(undefined)
        setError(issue(e.message))
        if (attempt) await reload(attempt.cid).catch(() => {})
      } else if (attempt) {
        setPending(attempt)
        setError('Chưa xác nhận được kết quả. Kiểm tra lại bằng cùng mã gửi.')
      } else setError(issue())
    } finally {
      setBusy(false)
    }
  }

  async function stop() {
    if (!active) return
    try {
      await api('turns/' + active + '/cancel', {})
      await reload(current.current)
    } catch {
      setError('Chưa xác nhận được yêu cầu dừng.')
    }
  }

  function inspect(tid?: string) {
    setSelected(tid)
    setInspector(true)
    if (mobile()) setSidebar(false)
  }

  if (!route || route.startsWith('#play') || route === '#create') {
    if (!profile) return <p role="status">{error || 'Đang mở WorldSim…'}</p>
    return <Play key={route} route={route} />
  }
  if (route === '#worlds' && profile) return <Neighborhood />
  if ((route === '#counter' || route === '#reunion') && profile)
    return (
      <Suspense fallback={<p role="status">Đang mở cảnh…</p>}>
        <ScenePlayer
          key={route}
          reunion={route === '#reunion'}
          exit={() => {
            location.hash = 'chat'
          }}
        />
      </Suspense>
    )

  return (
    <div className={'app' + (sidebar ? ' with-sidebar' : '') + (inspector ? ' with-trace' : '')}>
      {(sidebar || inspector) && (
        <button
          className="scrim"
          aria-label="Đóng bảng"
          onClick={() => {
            setSidebar(false)
            setInspector(false)
          }}
        />
      )}
      {sidebar && (
        <aside className="sidebar">
          <div className="brand">
            <img src="/mark.svg" width="34" alt="" />
            WorldSim
            <button
              className="icon hide-sidebar"
              aria-label="Thu gọn lịch sử"
              onClick={() => setSidebar(false)}
            >
              <SidebarSimple />
            </button>
          </div>
          <button className="new" disabled={busy || !!pending} onClick={() => select()}>
            <Plus weight="bold" />
            Trò chuyện mới
          </button>
          <button
            className="enter-scene"
            onClick={() => {
              location.hash = 'play'
            }}
          >
            <MapTrifold size={20} /> Vào WorldSim
          </button>
          <button className="enter-scene" disabled={busy || !!pending} onClick={enterScene}>
            <BowlFood size={20} /> Cảnh quán cơm
          </button>
          <button
            className="enter-scene"
            disabled={busy || !!pending}
            onClick={() => {
              location.hash = 'reunion'
            }}
          >
            <ClockCounterClockwise size={20} /> Gặp lại bạn cũ
          </button>
          <button
            className="enter-scene"
            disabled={busy || !!pending}
            onClick={() => {
              location.hash = 'worlds'
            }}
          >
            <MapTrifold size={20} /> Khu phố
          </button>
          <section className="library">
            <h2>Lịch sử</h2>
            {!chats.length && !busy && (
              <p className="empty-library">Chưa có cuộc trò chuyện nào.</p>
            )}
            {chats.map((c) => (
              <button
                key={c.id}
                aria-current={c.id === chat?.id}
                disabled={busy || !!pending}
                title={c.title}
                onClick={() => select(c.id)}
              >
                <ChatCircleText />
                <span>{c.title || 'Trò chuyện mới'}</span>
              </button>
            ))}
          </section>
          {profile && (
            <ModelSettings
              profile={profile}
              profiles={profiles}
              disabled={busy || !!active || !!pending}
              apply={(choice) => {
                setProfile(choice)
                if (mobile()) setSidebar(false)
              }}
            />
          )}
        </aside>
      )}
      <main>
        <header className="bar">
          {!sidebar && (
            <button
              className="icon"
              aria-label="Mở lịch sử"
              onClick={() => {
                setSidebar(true)
                if (mobile()) setInspector(false)
              }}
            >
              <SidebarSimple />
            </button>
          )}
          <span className="title">
            {chat?.title
              ? chat.title.slice(0, 49) + (chat.title.length > 49 ? '…' : '')
              : 'Cuộc trò chuyện mới'}
          </span>
          <button
            className="toggle"
            aria-label="Luồng xử lý"
            aria-pressed={inspector}
            onClick={() => (inspector ? setInspector(false) : inspect())}
          >
            <FlowArrow size={19} />
            <span>Luồng xử lý</span>
          </button>
        </header>
        <div
          className="scroll"
          ref={scroll}
          onScroll={(e) => {
            const b = e.currentTarget
            follow.current = b.scrollHeight - b.scrollTop - b.clientHeight < 90
          }}
        >
          {!messages.length ? (
            <section className="welcome">
              <img className="shop" src="/shop.svg" alt="Quán cơm trong hẻm" />
              <h1>Hôm nay mình nói chuyện gì?</h1>
              <div className="samples">
                {examples.map((item) => (
                  <button
                    key={item.label}
                    onClick={() => {
                      if (item.text === null) {
                        enterScene()
                        return
                      }
                      setText(item.text)
                      input.current?.focus()
                    }}
                  >
                    <item.icon size={18} />
                    {item.label}
                  </button>
                ))}
              </div>
            </section>
          ) : (
            <div className="messages">
              {messages.map((m) => (
                <article key={m.id} className={m.role}>
                  {m.role === 'assistant' && (
                    <b>
                      <img src="/mark.svg" width="25" alt="" />
                      {modelName(m.model)}
                    </b>
                  )}
                  <div className="line">{m.content}</div>
                  <div className="actions">
                    <time>{time(m.created_at)}</time>
                    <button
                      aria-label="Sao chép"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(m.content)
                          setCopied(m.id)
                          setTimeout(() => setCopied(''), 1500)
                        } catch {
                          setError('Không thể sao chép.')
                        }
                      }}
                    >
                      {copied === m.id ? <Check /> : <Copy />}
                    </button>
                    <button aria-label="Xem luồng của tin nhắn" onClick={() => inspect(m.turn_id)}>
                      <FlowArrow />
                    </button>
                  </div>
                  {m.role === 'user' && m.error && (
                    <div className="failure">
                      {issue(m.error)}
                      {!active && (
                        <button
                          disabled={busy || !!pending}
                          onClick={() => send(m.turn_id, m.content)}
                        >
                          <ArrowCounterClockwise />
                          Thử lại
                        </button>
                      )}
                    </div>
                  )}
                </article>
              ))}
              {active && (
                <article className="assistant">
                  <b>
                    <img src="/mark.svg" width="25" alt="" />
                    {last && modelName(last.model)}
                  </b>
                  <div className="line draft">
                    {snapshot?.draft || (reconnecting ? 'Đang kết nối lại…' : 'Đang viết…')}
                  </div>
                </article>
              )}
            </div>
          )}
        </div>
        <footer>
          {(error || profile?.configured === false) && (
            <div className="warning" role="alert">
              {error || issue('missing_key')}
              {pending ? (
                <button disabled={busy} onClick={() => send()}>
                  Kiểm tra lại
                </button>
              ) : (
                error && (
                  <button aria-label="Đóng thông báo" onClick={() => setError('')}>
                    <X />
                  </button>
                )
              )}
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault()
              if (active) void stop()
              else void send()
            }}
          >
            <textarea
              ref={input}
              rows={1}
              maxLength={6000}
              aria-label="Tin nhắn"
              placeholder="Viết tin nhắn…"
              value={text}
              readOnly={!!pending}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  if (!active && !pending) void send()
                }
              }}
            />
            <button
              className="send"
              aria-label={active ? 'Dừng' : 'Gửi'}
              disabled={!active && (busy || !text.trim() || !profile?.configured || !!pending)}
            >
              {active ? <Stop weight="fill" size={18} /> : <ArrowUp size={21} weight="bold" />}
            </button>
          </form>
          <div className="hint">
            {active ? (
              'Đang tạo câu trả lời · Có thể dừng bất cứ lúc nào'
            ) : (
              <>
                <kbd>Enter</kbd> để gửi <span>·</span> <kbd>Shift + Enter</kbd> để xuống dòng
              </>
            )}
          </div>
        </footer>
      </main>
      {inspector && (
        <Inspector
          id={focusId}
          messages={messages}
          tick={String(snapshot?.stage) + String(active)}
          close={() => setInspector(false)}
        />
      )}
    </div>
  )
}
const creatorTrial = new URLSearchParams(location.search).get('trial') === 'creator'
createRoot(document.getElementById('root')!).render(creatorTrial ? <Neighborhood trial /> : <App />)

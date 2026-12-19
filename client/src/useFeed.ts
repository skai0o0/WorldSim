import { useLayoutEffect, useRef } from 'react'

// A browser can dispatch a scroll event during reflow before ResizeObserver
// reports the new geometry. Only a scroll in the same layout changes intent.
export function useFeed(session?: string, revision?: number, submitting = false) {
  const feed = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = feed.current
    if (!el) return
    let following = true
    let width = el.clientWidth
    let height = el.clientHeight
    let content = el.scrollHeight
    const track = () => {
      if (width === el.clientWidth && height === el.clientHeight && content === el.scrollHeight)
        following = content - el.scrollTop - height <= 24
    }
    const fit = () => {
      width = el.clientWidth
      height = el.clientHeight
      content = el.scrollHeight
      if (following) el.scrollTop = content
    }
    const observer = new ResizeObserver(fit)
    observer.observe(el)
    if (el.firstElementChild) observer.observe(el.firstElementChild)
    fit()
    el.addEventListener('scroll', track)
    return () => {
      el.removeEventListener('scroll', track)
      observer.disconnect()
    }
  }, [session, revision, submitting])
  return feed
}

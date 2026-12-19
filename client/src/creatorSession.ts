import type { components } from './schema'
import type { Package } from './worldDraft'

export type TrialProgress = components['schemas']['CreatorProgress']
export type EditorDraft = { draft: Package; person: number; site: number }
export type TrialTab = {
  id: string
  creationId: string
  recoveries: number
  editor?: EditorDraft
  pending?: components['schemas']['Advance']
}

const key = 'worldsim.creator.v1'
const isId = (s: unknown) =>
  typeof s === 'string' && /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(s)

export function readTrialTab(): TrialTab | undefined {
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) ?? 'null') as TrialTab | null
    if (
      !saved ||
      !isId(saved.id) ||
      !isId(saved.creationId) ||
      !Number.isSafeInteger(saved.recoveries) ||
      saved.recoveries < 0
    )
      return
    if (saved.editor) {
      const { draft, person, site } = saved.editor
      if (
        !Array.isArray(draft.people) ||
        !draft.people[person] ||
        !Array.isArray(draft.places) ||
        !draft.places[site] ||
        !Array.isArray(draft.bonds) ||
        !Array.isArray(draft.boards)
      )
        return
    }
    if (saved.pending && !isId(saved.pending.id)) return
    return saved
  } catch {
    return
  }
}

// The clipboard, review answers and replay results never enter tab storage.
export function storeTrialTab(tab: TrialTab) {
  try {
    sessionStorage.setItem(key, JSON.stringify(tab))
    return true
  } catch {
    return false
  }
}

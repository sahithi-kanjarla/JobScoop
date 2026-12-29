import { Check, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { answered, toAsk, type Asked } from '../lib/groupAsk'
import type { JobSnapshot, TrackerData } from '../lib/tracker'

/** "Which ones did you apply to?" after forms were opened together. Asked when the user is back. */
export function GroupPrompt({ tracker, onApplied }: { tracker: TrackerData; onApplied: (job: JobSnapshot) => void }) {
  const [list, setList] = useState<Asked[]>([])
  const latest = useRef(tracker)
  useEffect(() => {
    latest.current = tracker
  }, [tracker])
  useEffect(() => {
    const back = () => document.visibilityState === 'visible' && setList(toAsk(latest.current, new Date()))
    back()
    window.addEventListener('focus', back)
    document.addEventListener('visibilitychange', back)
    return () => {
      window.removeEventListener('focus', back)
      document.removeEventListener('visibilitychange', back)
    }
  }, [])
  const left = list.filter((a) => (tracker.items[a.id]?.stage ?? 'saved') === 'saved')
  if (!left.length) return null
  const done = (a: Asked, applied: boolean) => {
    answered(a.id)
    setList((l) => l.filter((x) => x.id !== a.id))
    if (applied) onApplied({ id: a.id, title: a.title, company: a.company, apply_url: a.apply_url, location: a.location })
  }
  return (
    <div role="dialog" aria-label="Which ones did you apply to?" className="fixed inset-x-3 bottom-3 z-[65] mx-auto flex max-h-[70dvh] max-w-md flex-col rounded-xl border border-line bg-surface shadow-xl sm:right-6 sm:left-auto sm:bottom-6">
      <div className="flex items-start gap-3 px-4 pt-4 pb-2">
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-ink">{left.length === 1 ? 'Did you apply?' : 'Which ones did you apply to?'}</p>
          <p className="text-[13px] text-muted">Applied ones go to your Tracker with the resume.</p>
        </div>
        <button type="button" onClick={() => setList([])} aria-label="Ask me later" title="Ask me later" className="grid size-9 shrink-0 place-items-center rounded-lg text-muted hover:bg-subtle">
          <X className="size-4" aria-hidden />
        </button>
      </div>
      <ul className="divide-y divide-line overflow-y-auto px-4 pb-2">
        {left.map((a) => (
          <li key={a.id} className="flex flex-wrap items-center gap-x-3 gap-y-2 py-2.5">
            <span className="min-w-0 flex-1 basis-44 text-sm">
              <span className="block font-medium break-words text-ink">{a.title}</span>
              <span className="block text-[13px] text-muted">{a.company}</span>
            </span>
            <span className="flex gap-2">
              <button type="button" onClick={() => done(a, true)} aria-label={`Yes, I applied for ${a.title} at ${a.company}`} className="inline-flex h-9 items-center gap-1 rounded-lg bg-brand px-3 text-[13px] font-semibold text-white hover:bg-[#27272a]">
                <Check className="size-4" aria-hidden /> Applied
              </button>
              <button type="button" onClick={() => done(a, false)} aria-label={`No, I did not apply for ${a.title} at ${a.company}`} className="h-9 rounded-lg border border-line px-3 text-[13px] font-medium text-ink hover:bg-subtle">
                No
              </button>
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

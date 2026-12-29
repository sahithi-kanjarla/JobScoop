// The jobs whose forms were opened together, until the user says for each whether they applied.
// Kept in this browser, so the question also comes after the tab was closed.
import type { JobSnapshot, TrackerData } from './tracker'

const KEY = 'jobscoop:group-asked'
const DAYS = 14
export interface Asked extends JobSnapshot {
  at: string
}

function read(now: Date): Asked[] {
  try {
    const all = JSON.parse(localStorage.getItem(KEY) ?? '[]') as Asked[]
    return all.filter((a) => a?.id && now.getTime() - Date.parse(a.at) < DAYS * 86_400_000)
  } catch {
    return []
  }
}
const write = (all: Asked[]) => localStorage.setItem(KEY, JSON.stringify(all))

export function askLater(jobs: JobSnapshot[], now: Date) {
  const at = now.toISOString()
  write([...read(now).filter((a) => !jobs.some((j) => j.id === a.id)), ...jobs.map((j) => ({ ...j, at }))])
}
export const answered = (id: string, now = new Date()) => write(read(now).filter((a) => a.id !== id))

/** Jobs to ask about now. `seconds`: time to fill and send first. Leaves out what the Tracker already knows. */
export const toAsk = (t: TrackerData, now: Date, seconds = 45): Asked[] =>
  read(now).filter((a) => now.getTime() - Date.parse(a.at) >= seconds * 1000 && (t.items[a.id]?.stage ?? 'saved') === 'saved')

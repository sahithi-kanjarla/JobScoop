import { beforeEach, expect, it, vi } from 'vitest'
import { answered, askLater, toAsk } from './groupAsk'
import { emptyTracker, move } from './tracker'

const job = (id: string) => ({ id, title: `Role ${id}`, company: 'Acme', apply_url: 'https://x.example' })
const at = (s: number) => new Date(Date.parse('2026-12-29T10:00:00Z') + s * 1000)
beforeEach(() => {
  const m = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v) })
})

it('asks about every job of a group, after some time, until it is answered', () => {
  askLater([job('a'), job('b'), job('c')], at(0))
  expect(toAsk(emptyTracker(), at(10))).toEqual([])
  expect(toAsk(emptyTracker(), at(60)).map((a) => a.id)).toEqual(['a', 'b', 'c'])
  answered('a', at(60))
  // The helper already told the Tracker about this one.
  const t = move(emptyTracker(), 'b', 'applied', at(50), job('b'))
  expect(toAsk(t, at(60)).map((a) => a.id)).toEqual(['c'])
  askLater([job('c')], at(100))
  expect(toAsk(t, at(120))).toEqual([])
  expect(toAsk(t, at(20 * 86_400))).toEqual([])
})
it('survives a damaged entry', () => {
  localStorage.setItem('jobscoop:group-asked', '{oops')
  expect(toAsk(emptyTracker(), at(0))).toEqual([])
})

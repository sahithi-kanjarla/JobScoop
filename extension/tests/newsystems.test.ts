// Trimmed copies of a real Keka and a real Zoho Recruit form, read on 2026-12-24.
import { readFileSync } from 'node:fs'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { formUrl, isPageOf, keyFromUrl } from '../../shared/job.ts'
import { fillForm } from '../src/fill.ts'
import { asksSecret, findForm, scan } from '../src/scan.ts'
import { captchaAsks } from '../src/submit.ts'
import { EMPTY, type Details, type Row } from '../src/types.ts'

const ASHA: Details = { ...EMPTY, firstName: 'Asha', lastName: 'Example', email: 'asha@example.com', phone: '+91 90000 00000', city: 'Hyderabad', country: 'India', linkedin: 'https://www.linkedin.com/in/asha-example', portfolio: 'https://asha.example.com', currentCompany: 'Example Labs', currentTitle: 'Intern', yearsExperience: '1', noticePeriod: 'Immediate', currentPay: '4.5 LPA', expectedPay: '10 LPA' }
const page = (n: string) => { document.documentElement.innerHTML = readFileSync(`tests/fixtures/${n}.html`, 'utf8') }
const get = (rows: Row[], label: string, kind?: string) => rows.find((r) => r.label === label && (!kind || r.kind === kind))
const value = (css: string) => document.querySelector<HTMLInputElement>(css)!.value

beforeEach(() => {
  vi.stubGlobal('DataTransfer', class { files: File[] = []; items = { add: (f: File) => void this.files.push(f) } })
  Object.defineProperty(HTMLInputElement.prototype, 'files', { configurable: true, get() { return (this as { f?: File[] }).f ?? [] }, set(v) { (this as { f?: File[] }).f = v } })
})
const fill = async (details = ASHA) => {
  let sent = 0
  document.addEventListener('submit', () => sent++, true)
  const rows = (await fillForm(document, { details, answers: {}, resume: { name: 'asha.pdf', type: 'application/pdf', base64: btoa('%PDF-') } }))!
  expect(sent).toBe(0)
  return rows
}

describe('Keka', () => {
  it('knows its pages', () => {
    const job = { id: 'keka:scimplify:101795', applyUrl: 'https://scimplify.keka.com/careers/jobdetails/101795' }
    expect(formUrl(job)).toBe('https://scimplify.keka.com/careers/applyjob/101795')
    expect(isPageOf(formUrl(job), job)).toBe(true)
    expect(isPageOf('https://other.keka.com/careers/applyjob/101795', job)).toBe(false)
    expect(keyFromUrl('https://scimplify.keka.com/ats/101795')).toBeNull()
    expect(keyFromUrl('https://keka.com.evil.example/careers/applyjob/1')).toBeNull()
  })
  it('fills the basics and leaves the rest to the user', async () => {
    page('keka')
    const rows = await fill()
    expect(get(rows, 'Resume')).toMatchObject({ status: 'filled', value: 'asha.pdf', required: true })
    expect([value('#firstName'), value('#lastName'), value('#email')]).toEqual(['Asha', 'Example', 'asha@example.com'])
    expect([value('[name="mobilePhone.countryCode"]').replace(/\D/g, ''), value('[name="mobilePhone.number"]')]).toEqual(['91', '9000000000'])
    expect(value('#expectedSalary')).toBe('1000000')
    expect(get(rows, 'Expected Salary')?.status).toBe('check')
    expect(value('#availability')).toBe('0')
    expect(value('#workExperience')).toBe('1')
    for (const l of ['Gender', 'Date of Birth']) expect(get(rows, l)?.status).toBe('yours')
    expect(rows.find((r) => r.kind === 'tick')).toMatchObject({ status: 'yours', label: expect.stringMatching(/^By applying/) })
    expect(document.querySelector<HTMLInputElement>('#candidateConsent')!.checked).toBe(false)
  })
})

describe('Zoho Recruit', () => {
  it('knows its pages', () => {
    const job = { id: 'zoho_recruit:cheq.zohorecruit.in:83182000010167019', applyUrl: 'https://cheq.zohorecruit.in/jobs/Careers/83182000010167019/Associate?source=CareerSite' }
    expect(isPageOf(formUrl(job), job)).toBe(true)
    expect(isPageOf('https://cheq.zohorecruit.com/jobs/Careers/83182000010167019/x', job)).toBe(false)
    expect(keyFromUrl('https://cheq.zohorecruit.in/recruit/Apply.na')).toBeNull()
  })
  it('fills the basics, never the autofill box above the form', async () => {
    page('zoho')
    const rows = await fill()
    expect(rows.filter((r) => r.kind === 'file').map((r) => [r.label, r.status])).toEqual([['Resume', 'filled']])
    expect(document.querySelector<HTMLInputElement>('[name="rec-easyresume_file"]')!.files).toHaveLength(0)
    expect([get(rows, 'First Name')?.value, get(rows, 'Last Name')?.value, get(rows, 'Email')?.value, get(rows, 'Current Employer')?.value]).toEqual(['Asha', 'Example', 'asha@example.com', 'Example Labs'])
    // The page shows +1: the helper cannot change that menu, so it says so.
    expect(get(rows, 'Mobile')).toMatchObject({ value: '9000000000', status: 'check', note: expect.stringContaining('+91') })
    expect(get(rows, 'Current Salary')).toMatchObject({ value: '450000', status: 'check' })
    expect(get(rows, 'Title (Mr, Ms)')?.status).toBe('yours')
    expect(get(rows, 'Current Job Title')).toMatchObject({ kind: 'other', note: 'Choose this one on the page' })
    expect(get(rows, 'Referrer name')?.status).toBe('needs')
  })
})

describe('Freshteam', () => {
  const job = { id: 'freshteam:ninjacart:1d8yS9-LquXv', applyUrl: 'https://ninjacart.freshteam.com/jobs/1d8yS9-LquXv/sales-hrbp' }
  it('knows its pages', () => {
    expect(formUrl(job)).toBe(job.applyUrl) // the form is on the job's own page
    expect(isPageOf(job.applyUrl, job)).toBe(true)
    expect(isPageOf('https://other.freshteam.com/jobs/1d8yS9-LquXv/sales-hrbp', job)).toBe(false)
    expect(isPageOf('https://ninjacart.freshteam.com/jobs/0bdmJtWXfWSR/x', job)).toBe(false)
    expect(keyFromUrl('https://ninjacart.freshteam.com/hire/jobs/1')).toBeNull() // where its staff work
  })
  it('fills the basics, one link, and leaves the company question', async () => {
    page('freshteam')
    const rows = await fill({ ...ASHA, github: 'https://github.com/asha-example' })
    expect(rows.find((r) => r.kind === 'file')).toMatchObject({ status: 'filled', value: 'asha.pdf', required: true })
    for (const [label, v] of [['First Name', 'Asha'], ['Last Name', 'Example'], ['Email', 'asha@example.com'], ['Mobile', '+91 90000 00000']]) {
      expect(get(rows, label), label).toMatchObject({ status: 'filled', value: v })
    }
    expect(get(rows, 'First Name')?.required).toBe(true)
    expect(get(rows, 'Middle Name')?.status).toBe('optional')
    expect(get(rows, 'Social Network and Web Links')).toMatchObject({ status: 'check', value: 'https://github.com/asha-example' })
    expect(rows.find((r) => r.label.startsWith('Referred by'))).toMatchObject({ status: 'needs', required: true })
    expect(rows).toHaveLength(9)
  })
  it('stops at its captcha', () => {
    page('freshteam')
    expect(scan(findForm(document)!).some((q) => /captcha/i.test((q.controls[0] as HTMLInputElement).name))).toBe(false)
  })
})

describe('Workable', () => {
  const job = { id: 'workable:deltaexchange:C906F4C4EC', applyUrl: 'https://apply.workable.com/j/C906F4C4EC' }
  it('knows its pages, and the short link of the same job', () => {
    expect(formUrl(job)).toBe('https://apply.workable.com/deltaexchange/j/C906F4C4EC/apply/')
    expect(isPageOf(formUrl(job), job)).toBe(true)
    expect(isPageOf(job.applyUrl, job)).toBe(true)
    expect(isPageOf('https://apply.workable.com/j/AAAAAAAAAA', job)).toBe(false)
    expect(isPageOf('https://apply.workable.com/other/j/C906F4C4EC/apply/', job)).toBe(false)
  })
  it('fills the basics and never vouches for the address the site guessed', async () => {
    page('workable')
    const rows = await fill()
    expect(get(rows, 'Resume')).toMatchObject({ status: 'filled', required: true })
    for (const [l, v] of [['First name', 'Asha'], ['Last name', 'Example'], ['Email', 'asha@example.com']]) expect(get(rows, l), l).toMatchObject({ status: 'filled', value: v })
    expect(get(rows, 'Phone')).toMatchObject({ status: 'check', note: 'Check the country code next to it' }) // the copy's menu still says +1
    expect(get(rows, 'Address')).toMatchObject({ status: 'check', note: expect.stringMatching(/guessed this/) })
    expect(rows.find((r) => /CTC details/.test(r.label))).toMatchObject({ status: 'needs', value: '' }) // three things in one box
    expect(rows.filter((r) => r.status === 'needs')).toHaveLength(5)
  })
})

describe('Kula', () => {
  const job = { id: 'kula:plumhq:71898', applyUrl: 'https://careers.kula.ai/plumhq/71898-enterprise-am-associate' }
  it('knows its pages', () => {
    expect(formUrl(job)).toBe(`${job.applyUrl}/apply/`)
    expect(isPageOf(formUrl(job), job)).toBe(true)
    expect(isPageOf('https://careers.kula.ai/plumhq/718980-other/apply/', job)).toBe(false)
    expect(keyFromUrl('https://careers.kula.ai/plumhq')).toBeNull()
  })
  it('fills the basics, and shows its drop-down lists', async () => {
    page('kula')
    const rows = await fill({ ...ASHA, noticePeriod: '' }) // a saved copy's list never opens
    expect(rows.filter((r) => r.required)).toHaveLength(13)
    for (const [l, v] of [['First name', 'Asha'], ['Email', 'asha@example.com'], ['LinkedIn URL', 'https://www.linkedin.com/in/asha-example']]) expect(get(rows, l), l).toMatchObject({ status: 'filled', value: v })
    expect(get(rows, 'Phone')).toMatchObject({ status: 'check', value: '9000000000', note: expect.stringContaining('+91') })
    expect(get(rows, 'Are you willing to come to office 5 days a week ?')).toMatchObject({ kind: 'combo', status: 'needs' })
  })
})

it.each(['keka', 'zoho'])('%s: the captcha is never read or filled, and stops auto apply', async (n) => {
  page(n)
  expect(scan(findForm(document)!).some((q) => /captcha/i.test(q.label + (q.controls[0] as HTMLInputElement).name))).toBe(false)
  expect(captchaAsks(document)).toBe(true)
  expect(asksSecret(document)).toBe(n === 'keka' || n === 'zoho')
  await fill()
  for (const e of document.querySelectorAll<HTMLInputElement>('input[name*="captcha" i], rec-captcha-component input')) expect(e.value).toBe('')
})

it('does not guess a pay or phone it cannot write', async () => {
  page('keka')
  const rows = await fill({ ...ASHA, expectedPay: '50000 a month', phone: '+91 90000 00000', country: '' })
  expect(value('#expectedSalary')).toBe('')
  expect(value('[name="mobilePhone.number"]')).toBe('')
  expect(get(rows, 'Mobile Phone')?.status).toBe('needs')
})

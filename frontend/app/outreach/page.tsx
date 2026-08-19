'use client'

import { useState, useEffect } from 'react'
import { prospectApi, outreachApi } from '@/lib/api'
import type { Prospect, OutreachRequest, OutreachResult } from '@/types'

const AGENTS = [
  { value: 'stan', label: 'Stan — SDR' },
  { value: 'cara', label: 'Cara — Support' },
  { value: 'penny', label: 'Penny — Writer' },
  { value: 'eva', label: 'Eva — Scheduler' },
  { value: 'sonny', label: 'Sonny' },
]

const OBJECTIVES = [
  { value: 'first_touch', label: 'First Touch' },
  { value: 'follow_up', label: 'Follow Up' },
  { value: 'reply', label: 'Reply to message' },
  { value: 'nurture', label: 'Nurture' },
]

export default function OutreachPage() {
  const [prospects, setProspects] = useState<Prospect[]>([])
  const [form, setForm] = useState<Partial<OutreachRequest>>({
    channel: 'linkedin',
    objective: 'first_touch',
    agent: 'stan',
  })
  const [replyTo, setReplyTo] = useState('')
  const [maxChars, setMaxChars] = useState('')
  const [tone, setTone] = useState('')
  const [result, setResult] = useState<OutreachResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [search, setSearch] = useState('')

  useEffect(() => {
    prospectApi.list({ limit: 200 }).then(setProspects).catch(() => {})
  }, [])

  const filtered = search
    ? prospects.filter(p =>
        `${p.name} ${p.company ?? ''} ${p.email ?? ''}`.toLowerCase().includes(search.toLowerCase())
      )
    : prospects

  const generate = async () => {
    if (!form.prospect_external_id) { setError('Select a prospect first'); return }
    setError('')
    setResult(null)
    setLoading(true)
    try {
      const req: OutreachRequest = {
        prospect_external_id: form.prospect_external_id!,
        channel: form.channel as 'linkedin' | 'email',
        objective: form.objective as OutreachRequest['objective'],
        agent: form.agent,
        reply_to: replyTo || undefined,
        max_chars: maxChars ? Number(maxChars) : undefined,
        tone: tone || undefined,
      }
      const data = await outreachApi.generate(req)
      setResult(data)
    } catch (e: any) {
      setError(e.message ?? 'Generation failed')
    } finally {
      setLoading(false)
    }
  }

  const copy = () => {
    if (!result) return
    const text = result.subject ? `Subject: ${result.subject}\n\n${result.copy}` : result.copy
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  const set = (k: keyof OutreachRequest, v: string) =>
    setForm(f => ({ ...f, [k]: v }))

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Outreach Playground</h1>
        <p className="text-gray-500 text-sm mt-1">Generate personalised outreach copy using prospect memory</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Form */}
        <div className="space-y-4">
          {/* Prospect picker */}
          <div>
            <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">
              Prospect
            </label>
            <input
              type="text"
              placeholder="Search…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="w-full border border-gray-300 rounded-t-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
            <select
              size={5}
              value={form.prospect_external_id ?? ''}
              onChange={e => set('prospect_external_id', e.target.value)}
              className="w-full border border-gray-300 border-t-0 rounded-b-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"
            >
              {filtered.map(p => (
                <option key={p.external_id} value={p.external_id}>
                  {p.name}{p.company ? ` · ${p.company}` : ''}
                </option>
              ))}
            </select>
          </div>

          {/* Channel + Objective */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Channel</label>
              <select
                value={form.channel}
                onChange={e => set('channel', e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"
              >
                <option value="linkedin">LinkedIn</option>
                <option value="email">Email</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Objective</label>
              <select
                value={form.objective}
                onChange={e => set('objective', e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"
              >
                {OBJECTIVES.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            </div>
          </div>

          {/* Agent + Tone */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Agent</label>
              <select
                value={form.agent}
                onChange={e => set('agent', e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"
              >
                {AGENTS.map(a => <option key={a.value} value={a.value}>{a.label}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">
                Tone <span className="text-gray-300 font-normal">(optional)</span>
              </label>
              <input
                type="text"
                placeholder="e.g. friendly, direct"
                value={tone}
                onChange={e => setTone(e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
              />
            </div>
          </div>

          {/* Max chars */}
          <div>
            <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">
              Max characters <span className="text-gray-300 font-normal">(optional)</span>
            </label>
            <input
              type="number"
              placeholder="e.g. 300"
              value={maxChars}
              onChange={e => setMaxChars(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
          </div>

          {/* Reply-to context */}
          {form.objective === 'reply' && (
            <div>
              <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">
                Message you're replying to
              </label>
              <textarea
                rows={3}
                value={replyTo}
                onChange={e => setReplyTo(e.target.value)}
                placeholder="Paste their message here…"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 resize-none"
              />
            </div>
          )}

          {error && <p className="text-sm text-red-500">{error}</p>}

          <button
            onClick={generate}
            disabled={loading || !form.prospect_external_id}
            className="w-full bg-indigo-600 text-white py-2.5 rounded-lg font-medium text-sm hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? 'Generating…' : 'Generate Copy'}
          </button>
        </div>

        {/* Result */}
        <div>
          {result ? (
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                    Generated by {result.agent_used}
                  </span>
                  {result.quality_score != null && (
                    <span className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                      result.quality_score >= 7 ? 'bg-green-100 text-green-700'
                      : result.quality_score >= 5 ? 'bg-amber-100 text-amber-700'
                      : 'bg-red-100 text-red-700'
                    }`}>
                      {result.quality_score}/10
                    </span>
                  )}
                </div>
                <button
                  onClick={copy}
                  className="text-xs px-3 py-1.5 rounded-lg border border-gray-300 hover:bg-gray-50 transition-colors font-medium"
                >
                  {copied ? '✓ Copied' : 'Copy'}
                </button>
              </div>
              {result.subject && (
                <div className="pb-3 border-b border-gray-100">
                  <span className="text-xs font-semibold text-gray-400 uppercase tracking-wide block mb-1">Subject</span>
                  <p className="text-sm text-gray-800 font-medium">{result.subject}</p>
                </div>
              )}
              <p className="text-sm text-gray-800 whitespace-pre-wrap leading-relaxed">{result.copy}</p>
              {result.copy.length > 0 && (
                <p className="text-xs text-gray-400 text-right">{result.copy.length} chars</p>
              )}
            </div>
          ) : (
            <div className="h-full min-h-48 bg-white rounded-xl border border-dashed border-gray-300 flex items-center justify-center text-sm text-gray-400">
              {loading ? (
                <span className="animate-pulse">Asking {form.agent}…</span>
              ) : (
                'Generated copy will appear here'
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

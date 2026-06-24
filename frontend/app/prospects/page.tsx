'use client'

import { useState, useEffect, useCallback } from 'react'
import { prospectApi } from '@/lib/api'
import type { Prospect, Interaction, NextAction } from '@/types'

const SOURCE_COLORS: Record<string, string> = {
  sse: 'bg-blue-100 text-blue-700',
  signal: 'bg-purple-100 text-purple-700',
  manual: 'bg-gray-100 text-gray-600',
}

const INTENT_COLORS: Record<string, string> = {
  interested: 'bg-green-100 text-green-700',
  objection: 'bg-yellow-100 text-yellow-700',
  unsubscribe: 'bg-red-100 text-red-700',
  question: 'bg-blue-100 text-blue-700',
  out_of_office: 'bg-gray-100 text-gray-600',
  other: 'bg-gray-100 text-gray-500',
}

function scoreBadgeClasses(score: number): string {
  if (score <= 30) return 'bg-red-100 text-red-700'
  if (score <= 60) return 'bg-amber-100 text-amber-700'
  return 'bg-green-100 text-green-700'
}

function scoreDotColor(score: number): string {
  if (score <= 30) return 'bg-red-500'
  if (score <= 60) return 'bg-amber-400'
  return 'bg-green-500'
}

const ACTION_STYLES: Record<string, string> = {
  book_call:        'border-green-300 bg-green-50',
  reply:            'border-blue-300 bg-blue-50',
  objection_handle: 'border-yellow-300 bg-yellow-50',
  stop:             'border-red-300 bg-red-50',
  wait:             'border-gray-300 bg-gray-50',
  follow_up:        'border-indigo-300 bg-indigo-50',
  first_touch:      'border-indigo-300 bg-indigo-50',
  cool_off:         'border-gray-300 bg-gray-50',
}

export default function ProspectsPage() {
  const [prospects, setProspects] = useState<Prospect[]>([])
  const [selected, setSelected] = useState<Prospect | null>(null)
  const [interactions, setInteractions] = useState<Interaction[]>([])
  const [nextAction, setNextAction] = useState<NextAction | null>(null)
  const [search, setSearch] = useState('')
  const [source, setSource] = useState('')
  const [loading, setLoading] = useState(true)
  const [interactionsLoading, setInteractionsLoading] = useState(false)
  const [nextActionLoading, setNextActionLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await prospectApi.list({ q: search || undefined, source: source || undefined })
      setProspects(data)
    } finally {
      setLoading(false)
    }
  }, [search, source])

  useEffect(() => { load() }, [load])

  const selectProspect = async (p: Prospect) => {
    setSelected(p)
    setNextAction(null)
    setInteractionsLoading(true)
    setNextActionLoading(true)
    try {
      const [interactionsData, nextActionData] = await Promise.all([
        prospectApi.interactions(p.external_id),
        prospectApi.nextAction(p.external_id).catch(() => null),
      ])
      setInteractions(interactionsData)
      setNextAction(nextActionData)
    } finally {
      setInteractionsLoading(false)
      setNextActionLoading(false)
    }
  }

  return (
    <div className="flex h-[calc(100vh-3.5rem)]">
      {/* Sidebar */}
      <div className="w-80 flex-shrink-0 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-100 space-y-2">
          <input
            type="text"
            placeholder="Search name, company, email…"
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
          />
          <select
            value={source}
            onChange={e => setSource(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 bg-white"
          >
            <option value="">All sources</option>
            <option value="sse">SSE (LinkedIn)</option>
            <option value="signal">Signal (Email)</option>
            <option value="manual">Manual</option>
          </select>
        </div>

        <div className="flex-1 overflow-y-auto">
          {loading ? (
            <div className="p-4 text-sm text-gray-400 text-center">Loading…</div>
          ) : prospects.length === 0 ? (
            <div className="p-6 text-sm text-gray-400 text-center space-y-1">
              <p className="font-medium">No prospects found</p>
              {source && <p className="text-xs">No data from {source.toUpperCase()} yet — send a webhook to add prospects.</p>}
            </div>
          ) : (
            prospects.map(p => (
              <button
                key={p.external_id}
                onClick={() => selectProspect(p)}
                className={`w-full text-left px-4 py-3 border-b border-gray-100 hover:bg-indigo-50 transition-colors ${
                  selected?.external_id === p.external_id ? 'bg-indigo-50 border-l-2 border-l-indigo-500' : ''
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 min-w-0">
                    {/* Score dot */}
                    <span
                      className={`w-2 h-2 rounded-full flex-shrink-0 ${scoreDotColor(p.score ?? 50)}`}
                      title={`Score: ${p.score ?? 50}`}
                    />
                    <span className="font-medium text-sm text-gray-900 truncate">{p.name}</span>
                  </div>
                  <div className="flex items-center gap-1.5 flex-shrink-0 ml-2">
                    <span className={`text-xs px-1.5 py-0.5 rounded font-semibold ${scoreBadgeClasses(p.score ?? 50)}`}>
                      {p.score ?? 50}
                    </span>
                    <span className={`text-xs px-1.5 py-0.5 rounded font-medium ${SOURCE_COLORS[p.source] ?? 'bg-gray-100 text-gray-500'}`}>
                      {p.source}
                    </span>
                  </div>
                </div>
                <div className="text-xs text-gray-500 truncate mt-0.5 pl-3.5">
                  {[p.title, p.company].filter(Boolean).join(' · ')}
                </div>
              </button>
            ))
          )}
        </div>

        <div className="p-3 border-t border-gray-100 text-xs text-gray-400 text-center">
          {prospects.length} prospect{prospects.length !== 1 ? 's' : ''}
        </div>
      </div>

      {/* Detail */}
      {selected ? (
        <div className="flex-1 overflow-y-auto p-6">
          <div className="max-w-2xl">
            {/* Profile */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-4">
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-xl font-bold text-gray-900">{selected.name}</h2>
                  <p className="text-gray-500 mt-0.5">{[selected.title, selected.company].filter(Boolean).join(' · ')}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`text-sm px-2.5 py-1 rounded-full font-semibold ${scoreBadgeClasses(selected.score ?? 50)}`}>
                    Score {selected.score ?? 50}
                  </span>
                  <span className={`text-xs px-2 py-1 rounded-full font-medium ${SOURCE_COLORS[selected.source] ?? 'bg-gray-100 text-gray-500'}`}>
                    {selected.source}
                  </span>
                </div>
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
                {selected.email && (
                  <div>
                    <span className="text-gray-400 text-xs uppercase tracking-wide">Email</span>
                    <p className="text-gray-700">{selected.email}</p>
                  </div>
                )}
                {selected.linkedin_url && (
                  <div>
                    <span className="text-gray-400 text-xs uppercase tracking-wide">LinkedIn</span>
                    <p className="text-gray-700 truncate">{selected.linkedin_url}</p>
                  </div>
                )}
                <div>
                  <span className="text-gray-400 text-xs uppercase tracking-wide">Added</span>
                  <p className="text-gray-700">{new Date(selected.created_at).toLocaleDateString()}</p>
                </div>
              </div>
            </div>

            {/* Next Action card */}
            <div className="mb-6">
              {nextActionLoading ? (
                <div className="rounded-xl border border-gray-200 p-4 text-sm text-gray-400 bg-white">Loading next action…</div>
              ) : nextAction ? (
                <div className={`rounded-xl border p-4 ${ACTION_STYLES[nextAction.action] ?? 'border-gray-200 bg-gray-50'}`}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-semibold uppercase tracking-wide text-gray-500">Next Action</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-semibold ${scoreBadgeClasses(nextAction.score)}`}>
                      Score {nextAction.score}
                    </span>
                  </div>
                  <p className="text-sm font-medium text-gray-800">{nextAction.message}</p>
                  {nextAction.last_intent && (
                    <span className={`mt-2 inline-block text-xs px-2 py-0.5 rounded-full font-medium ${INTENT_COLORS[nextAction.last_intent] ?? 'bg-gray-100 text-gray-500'}`}>
                      Last intent: {nextAction.last_intent}
                    </span>
                  )}
                </div>
              ) : null}
            </div>

            {/* Interaction timeline */}
            <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">
              Interaction Timeline
            </h3>

            {interactionsLoading ? (
              <div className="text-sm text-gray-400">Loading…</div>
            ) : interactions.length === 0 ? (
              <div className="text-sm text-gray-400 bg-white rounded-lg border border-gray-200 p-4">
                No interactions recorded yet.
              </div>
            ) : (
              <div className="space-y-3">
                {interactions.map(ix => (
                  <div key={ix.id} className="bg-white rounded-lg border border-gray-200 p-4">
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center space-x-2">
                        <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                          ix.direction === 'outbound' ? 'bg-indigo-100 text-indigo-700' : 'bg-emerald-100 text-emerald-700'
                        }`}>
                          {ix.direction}
                        </span>
                        <span className="text-xs text-gray-500 capitalize">{ix.channel}</span>
                        {ix.sequence_name && (
                          <span className="text-xs text-gray-400">
                            {ix.sequence_name} · step {ix.sequence_step}
                          </span>
                        )}
                      </div>
                      <span className="text-xs text-gray-400">
                        {new Date(ix.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">{ix.content}</p>
                    {ix.reply_intent && (
                      <div className="mt-2 flex items-center space-x-2">
                        <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${INTENT_COLORS[ix.reply_intent] ?? 'bg-gray-100 text-gray-500'}`}>
                          {ix.reply_intent}
                        </span>
                        {ix.reply_summary && (
                          <span className="text-xs text-gray-500 italic">{ix.reply_summary}</span>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="flex-1 flex items-center justify-center text-gray-400 text-sm">
          Select a prospect to view their profile and interaction history
        </div>
      )}
    </div>
  )
}

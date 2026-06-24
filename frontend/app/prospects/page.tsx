'use client'

import { useState, useEffect, useCallback } from 'react'
import { prospectApi } from '@/lib/api'
import type { Prospect, Interaction } from '@/types'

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

export default function ProspectsPage() {
  const [prospects, setProspects] = useState<Prospect[]>([])
  const [selected, setSelected] = useState<Prospect | null>(null)
  const [interactions, setInteractions] = useState<Interaction[]>([])
  const [search, setSearch] = useState('')
  const [source, setSource] = useState('')
  const [loading, setLoading] = useState(true)
  const [interactionsLoading, setInteractionsLoading] = useState(false)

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
    setInteractionsLoading(true)
    try {
      const data = await prospectApi.interactions(p.external_id)
      setInteractions(data)
    } finally {
      setInteractionsLoading(false)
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
                  <span className="font-medium text-sm text-gray-900 truncate">{p.name}</span>
                  <span className={`text-xs px-1.5 py-0.5 rounded font-medium ml-2 flex-shrink-0 ${SOURCE_COLORS[p.source] ?? 'bg-gray-100 text-gray-500'}`}>
                    {p.source}
                  </span>
                </div>
                <div className="text-xs text-gray-500 truncate mt-0.5">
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
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-xl font-bold text-gray-900">{selected.name}</h2>
                  <p className="text-gray-500 mt-0.5">{[selected.title, selected.company].filter(Boolean).join(' · ')}</p>
                </div>
                <span className={`text-xs px-2 py-1 rounded-full font-medium ${SOURCE_COLORS[selected.source] ?? 'bg-gray-100 text-gray-500'}`}>
                  {selected.source}
                </span>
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

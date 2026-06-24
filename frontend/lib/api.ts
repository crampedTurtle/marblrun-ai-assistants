const BASE = process.env.NEXT_PUBLIC_API_URL || ''

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText)
    throw new Error(`${res.status}: ${text}`)
  }
  return res.json()
}

export const agentApi = {
  list: () => req<{ agents: import('@/types').Agent[] }>('/api/agents'),

  chat: (name: string, message: string, history?: { role: string; content: string }[]) =>
    req<import('@/types').ChatResponse>(`/api/agents/${name}/chat`, {
      method: 'POST',
      body: JSON.stringify({ message, history }),
    }),
}

export const prospectApi = {
  list: (params?: { source?: string; q?: string; limit?: number; offset?: number }) => {
    const sp = new URLSearchParams()
    if (params?.source) sp.set('source', params.source)
    if (params?.q) sp.set('q', params.q)
    if (params?.limit != null) sp.set('limit', String(params.limit))
    if (params?.offset != null) sp.set('offset', String(params.offset))
    const qs = sp.toString()
    return req<import('@/types').Prospect[]>(`/api/prospects${qs ? `?${qs}` : ''}`)
  },

  get: (externalId: string) =>
    req<import('@/types').Prospect>(`/api/prospects/${externalId}`),

  interactions: (externalId: string, limit = 50) =>
    req<import('@/types').Interaction[]>(
      `/api/prospects/${externalId}/interactions?limit=${limit}`
    ),

  nextAction: (externalId: string) =>
    req<import('@/types').NextAction>(`/api/prospects/${externalId}/next-action`),
}

export const outreachApi = {
  generate: (body: import('@/types').OutreachRequest) =>
    req<import('@/types').OutreachResult>('/api/generate/outreach', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
}

export const analyticsApi = {
  summary: () => req<import('@/types').AnalyticsSummary>('/api/analytics/summary'),
}

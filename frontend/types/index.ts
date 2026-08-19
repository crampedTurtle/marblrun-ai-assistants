export interface Agent {
  name: string
  display_name: string
  description: string
}

export interface Message {
  id: string
  content: string
  sender: 'user' | 'agent'
  timestamp: Date
}

export interface ChatResponse {
  response: string
  agent_name: string
  conversation_id: number
}

export interface Prospect {
  id: number
  external_id: string
  source: string
  name: string
  company: string | null
  title: string | null
  email: string | null
  linkedin_url: string | null
  created_at: string
  score: number
}

export interface NextAction {
  action: string
  message: string
  score: number
  last_intent?: string | null
}

export interface Interaction {
  id: number
  prospect_id: string
  channel: string
  direction: string
  content: string
  source: string
  sequence_name: string | null
  sequence_step: number | null
  reply_intent: string | null
  reply_summary: string | null
  created_at: string
}

export interface OutreachRequest {
  prospect_external_id: string
  channel: 'linkedin' | 'email'
  objective: 'first_touch' | 'follow_up' | 'reply' | 'nurture'
  agent?: string
  max_chars?: number
  tone?: string
  reply_to?: string
  sequence_name?: string
  sequence_step?: number
}

export interface OutreachResult {
  copy: string
  subject: string | null
  agent_used: string
  prospect_external_id: string
  quality_score: number | null
}

export interface AnalyticsSummary {
  prospects: {
    total: number
    by_source: Record<string, number>
    interested: number
  }
  interactions: {
    total: number
    outbound: number
    inbound: number
    by_channel: Record<string, number>
    response_rate: number
  }
  reply_intents: Record<string, number>
  sequences: Record<string, { total_interactions: number; replies: number; reply_rate: number }>
}

export interface SearchResult {
  content: string
  score: number
  source: string
  created_at: string
}

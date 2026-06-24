'use client'

import type { Agent } from '@/types'

interface AgentGridProps {
  agents: Agent[]
  onSelectAgent: (agent: Agent) => void
}

const AGENT_META: Record<string, { icon: string; gradient: string }> = {
  cara:  { icon: '💬', gradient: 'from-pink-500 to-rose-500' },
  penny: { icon: '✍️', gradient: 'from-purple-500 to-indigo-500' },
  eva:   { icon: '📅', gradient: 'from-blue-500 to-cyan-500' },
  stan:  { icon: '🎯', gradient: 'from-amber-500 to-orange-500' },
  sonny: { icon: '⚡', gradient: 'from-emerald-500 to-teal-500' },
}

export default function AgentGrid({ agents, onSelectAgent }: AgentGridProps) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 max-w-5xl mx-auto">
      {agents.map(agent => {
        const meta = AGENT_META[agent.name] ?? { icon: '🤖', gradient: 'from-gray-500 to-gray-600' }
        return (
          <div key={agent.name} onClick={() => onSelectAgent(agent)} className="agent-card group">
            <div className={`w-14 h-14 rounded-full bg-gradient-to-r ${meta.gradient} flex items-center justify-center mb-4 group-hover:scale-110 transition-transform duration-200`}>
              <span className="text-2xl">{meta.icon}</span>
            </div>
            <h3 className="text-lg font-bold text-gray-900 mb-1">{agent.display_name}</h3>
            <p className="text-gray-500 text-sm leading-relaxed">{agent.description}</p>
            <div className="mt-4 flex items-center text-indigo-600 text-sm font-medium">
              <span>Chat</span>
              <svg className="w-4 h-4 ml-1 group-hover:translate-x-1 transition-transform duration-200" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            </div>
          </div>
        )
      })}
    </div>
  )
}

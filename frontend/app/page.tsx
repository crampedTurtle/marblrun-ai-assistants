'use client'

import { useState, useEffect } from 'react'
import AgentGrid from '@/components/AgentGrid'
import ChatInterface from '@/components/ChatInterface'
import { agentApi } from '@/lib/api'
import type { Agent } from '@/types'

export default function Home() {
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)
  const [agents, setAgents] = useState<Agent[]>([])

  useEffect(() => {
    agentApi.list().then(d => setAgents(d.agents)).catch(console.error)
  }, [])

  if (selectedAgent) {
    return <ChatInterface agent={selectedAgent} onBack={() => setSelectedAgent(null)} />
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      <div className="text-center mb-10">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">AI Agents</h1>
        <p className="text-gray-500 max-w-xl mx-auto text-sm">
          Each agent has persistent memory of your prospects and interactions.
        </p>
      </div>
      <AgentGrid agents={agents} onSelectAgent={setSelectedAgent} />
    </div>
  )
}

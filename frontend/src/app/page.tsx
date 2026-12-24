'use client'

import { useEffect, useState } from 'react'
import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export default function Home() {
  const [stats, setStats] = useState<any>(null)
  const [opportunities, setOpportunities] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchData()
    const interval = setInterval(fetchData, 30000) // Refresh every 30s
    return () => clearInterval(interval)
  }, [])

  const fetchData = async () => {
    try {
      const [statsRes, oppsRes] = await Promise.all([
        axios.get(`${API_URL}/api/analytics/overview`),
        axios.get(`${API_URL}/api/opportunities/?min_score=70&limit=10`),
      ])
      setStats(statsRes.data)
      setOpportunities(oppsRes.data)
    } catch (error) {
      console.error('Error fetching data:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-2xl">Cargando...</div>
      </div>
    )
  }

  return (
    <main className="min-h-screen p-8 bg-gray-50">
      <div className="max-w-7xl mx-auto">
        <h1 className="text-4xl font-bold mb-8 text-gray-900">
          🚀 ResellingAgent Dashboard
        </h1>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <StatCard
            title="Productos Escaneados Hoy"
            value={stats?.today_scanned || 0}
            icon="📦"
            color="blue"
          />
          <StatCard
            title="Oportunidades Hoy"
            value={stats?.today_opportunities || 0}
            icon="🎯"
            color="green"
          />
          <StatCard
            title="Oportunidades Activas"
            value={stats?.active_opportunities || 0}
            icon="💰"
            color="yellow"
          />
          <StatCard
            title="Beneficio Total"
            value={`€${stats?.total_profit || 0}`}
            icon="📈"
            color="purple"
          />
        </div>

        {/* Opportunities Table */}
        <div className="bg-white rounded-lg shadow-lg p-6">
          <h2 className="text-2xl font-bold mb-4 text-gray-900">
            🔥 Top Oportunidades
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-100">
                <tr>
                  <th className="px-4 py-3 text-left text-sm font-semibold text-gray-700">
                    Producto
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-semibold text-gray-700">
                    Precio
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-semibold text-gray-700">
                    Margen
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-semibold text-gray-700">
                    Score
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-semibold text-gray-700">
                    Plataforma
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {opportunities.map((opp) => (
                  <tr key={opp.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-sm text-gray-900">
                      {opp.listing?.identified_product || 'N/A'}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-900">
                      €{opp.purchase_price?.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-sm font-semibold text-green-600">
                      €{opp.estimated_margin?.toFixed(2)}
                    </td>
                    <td className="px-4 py-3">
                      <ScoreBadge score={opp.total_score} />
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-900">
                      {opp.listing?.platform || 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </main>
  )
}

function StatCard({ title, value, icon, color }: any) {
  const colorClasses = {
    blue: 'bg-blue-500',
    green: 'bg-green-500',
    yellow: 'bg-yellow-500',
    purple: 'bg-purple-500',
  }

  return (
    <div className="bg-white rounded-lg shadow-lg p-6">
      <div className="flex items-center justify-between mb-2">
        <span className="text-3xl">{icon}</span>
        <div className={`w-2 h-2 rounded-full ${colorClasses[color]}`}></div>
      </div>
      <div className="text-3xl font-bold text-gray-900 mb-1">{value}</div>
      <div className="text-sm text-gray-600">{title}</div>
    </div>
  )
}

function ScoreBadge({ score }: { score: number }) {
  let bgColor = 'bg-gray-500'
  if (score >= 95) bgColor = 'bg-red-500'
  else if (score >= 85) bgColor = 'bg-orange-500'
  else if (score >= 70) bgColor = 'bg-yellow-500'

  return (
    <span className={`px-3 py-1 rounded-full text-white text-sm font-semibold ${bgColor}`}>
      {score.toFixed(0)}
    </span>
  )
}

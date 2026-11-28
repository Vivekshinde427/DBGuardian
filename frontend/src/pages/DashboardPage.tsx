import { useEffect, useState } from 'react'
import { getHealthSummary, type HealthCheckSummary } from '../services/monitoringService'
import { Activity, CheckCircle, XCircle, AlertCircle, RefreshCw } from 'lucide-react'

function StatusBadge({ status }: { status: HealthCheckSummary['latest_status'] }) {
  if (!status) return <span className="text-slate-500 text-xs">No data</span>
  const map = {
    healthy: { color: 'text-green-400', icon: CheckCircle, label: 'Healthy' },
    degraded: { color: 'text-yellow-400', icon: AlertCircle, label: 'Degraded' },
    unavailable: { color: 'text-red-400', icon: XCircle, label: 'Unavailable' },
  }
  const { color, icon: Icon, label } = map[status]
  return (
    <span className={`flex items-center gap-1 text-sm font-medium ${color}`}>
      <Icon className="h-4 w-4" />
      {label}
    </span>
  )
}

export default function DashboardPage() {
  const [summaries, setSummaries] = useState<HealthCheckSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null)

  const fetchData = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await getHealthSummary()
      setSummaries(data)
      setLastRefresh(new Date())
    } catch (err: unknown) {
      setError('Failed to load health data. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
    const interval = setInterval(fetchData, 60_000)
    return () => clearInterval(interval)
  }, [])

  const healthyCount = summaries.filter((s) => s.latest_status === 'healthy').length
  const unavailableCount = summaries.filter((s) => s.latest_status === 'unavailable').length
  const degradedCount = summaries.filter((s) => s.latest_status === 'degraded').length

  return (
    <div className="p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Activity className="h-7 w-7 text-blue-400" />
            Dashboard
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            {lastRefresh
              ? `Last updated: ${lastRefresh.toLocaleTimeString()}`
              : 'Loading...'}
          </p>
        </div>
        <button
          onClick={fetchData}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-lg text-sm transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="bg-slate-800 rounded-xl p-5 border border-slate-700">
          <p className="text-slate-400 text-sm">Healthy</p>
          <p className="text-3xl font-bold text-green-400 mt-1">{healthyCount}</p>
        </div>
        <div className="bg-slate-800 rounded-xl p-5 border border-slate-700">
          <p className="text-slate-400 text-sm">Degraded</p>
          <p className="text-3xl font-bold text-yellow-400 mt-1">{degradedCount}</p>
        </div>
        <div className="bg-slate-800 rounded-xl p-5 border border-slate-700">
          <p className="text-slate-400 text-sm">Unavailable</p>
          <p className="text-3xl font-bold text-red-400 mt-1">{unavailableCount}</p>
        </div>
      </div>

      {/* Error state */}
      {error && (
        <div className="bg-red-900/30 border border-red-700 rounded-xl p-4 mb-6 text-red-300 text-sm">
          {error}
        </div>
      )}

      {/* Instances table */}
      <div className="bg-slate-800 rounded-xl border border-slate-700 overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-700">
          <h2 className="text-lg font-semibold text-white">Monitored Instances</h2>
        </div>

        {loading && summaries.length === 0 ? (
          <div className="p-12 text-center text-slate-500">Loading health data...</div>
        ) : summaries.length === 0 ? (
          <div className="p-12 text-center text-slate-500">
            <p className="text-lg font-medium">No instances configured</p>
            <p className="text-sm mt-1">Add a database instance to start monitoring</p>
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400 text-left">
                <th className="px-6 py-3">Instance</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3">Response Time</th>
                <th className="px-6 py-3">24h Uptime</th>
                <th className="px-6 py-3">Last Check</th>
              </tr>
            </thead>
            <tbody>
              {summaries.map((s) => (
                <tr key={s.instance_id} className="border-t border-slate-700 hover:bg-slate-700/50">
                  <td className="px-6 py-4 font-medium text-white">{s.instance_name}</td>
                  <td className="px-6 py-4">
                    <StatusBadge status={s.latest_status} />
                  </td>
                  <td className="px-6 py-4 text-slate-300">
                    {s.latest_response_time_ms != null
                      ? `${s.latest_response_time_ms.toFixed(1)} ms`
                      : '—'}
                  </td>
                  <td className="px-6 py-4 text-slate-300">
                    {s.uptime_pct_24h != null ? `${s.uptime_pct_24h}%` : 'No data'}
                  </td>
                  <td className="px-6 py-4 text-slate-400">
                    {s.latest_checked_at
                      ? new Date(s.latest_checked_at).toLocaleString()
                      : 'Never'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}


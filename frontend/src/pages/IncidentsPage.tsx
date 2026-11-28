import { useState, useEffect } from 'react'
import {
  listIncidents,
  getIncidentsSummary,
  createIncident,
  updateIncident,
  analyzeLogs,
  type IncidentOut,
  type IncidentSummary,
  type IncidentSeverity,
  type IncidentStatus,
  type LogAnalysisResponse,
} from '../services/incidentService'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ShieldAlert,
  FileText,
  Plus,
  RefreshCw,
  Search,
} from 'lucide-react'

export default function IncidentsPage() {
  const [activeTab, setActiveTab] = useState<'incidents' | 'logs'>('incidents')
  const [incidents, setIncidents] = useState<IncidentOut[]>([])
  const [summary, setSummary] = useState<IncidentSummary | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [statusFilter, setStatusFilter] = useState<IncidentStatus | ''>('')
  const [severityFilter, setSeverityFilter] = useState<IncidentSeverity | ''>('')

  // Modal / Form state
  const [showCreateModal, setShowCreateModal] = useState<boolean>(false)
  const [newTitle, setNewTitle] = useState<string>('')
  const [newDescription, setNewDescription] = useState<string>('')
  const [newSeverity, setNewSeverity] = useState<IncidentSeverity>('high')
  const [newSlaHours, setNewSlaHours] = useState<number>(4)

  // Resolution modal state
  const [resolvingIncident, setResolvingIncident] = useState<IncidentOut | null>(null)
  const [resolutionNotes, setResolutionNotes] = useState<string>('')

  // Logs state
  const [logAnalysis, setLogAnalysis] = useState<LogAnalysisResponse | null>(null)
  const [loadingLogs, setLoadingLogs] = useState<boolean>(false)
  const [logFilter, setLogFilter] = useState<string>('')

  const loadData = async () => {
    setLoading(true)
    try {
      const [list, sum] = await Promise.all([
        listIncidents({
          status_filter: statusFilter || undefined,
          severity_filter: severityFilter || undefined,
        }),
        getIncidentsSummary(),
      ])
      setIncidents(list)
      setSummary(sum)
    } catch {
      // handled via empty state
    } finally {
      setLoading(false)
    }
  }

  const loadLogs = async () => {
    setLoadingLogs(true)
    try {
      const res = await analyzeLogs()
      setLogAnalysis(res)
    } catch {
      // handled gracefully
    } finally {
      setLoadingLogs(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [statusFilter, severityFilter])

  useEffect(() => {
    if (activeTab === 'logs' && !logAnalysis) {
      loadLogs()
    }
  }, [activeTab])

  const handleCreateIncident = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newTitle.trim()) return
    try {
      await createIncident({
        title: newTitle,
        description: newDescription,
        severity: newSeverity,
        sla_hours: newSlaHours,
      })
      setShowCreateModal(false)
      setNewTitle('')
      setNewDescription('')
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to create incident.')
    }
  }

  const handleStatusTransition = async (incident: IncidentOut, newStatus: IncidentStatus) => {
    if (newStatus === 'resolved') {
      setResolvingIncident(incident)
      setResolutionNotes('')
      return
    }

    try {
      await updateIncident(incident.id, { status: newStatus })
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update incident.')
    }
  }

  const handleConfirmResolve = async () => {
    if (!resolvingIncident) return
    try {
      await updateIncident(resolvingIncident.id, {
        status: 'resolved',
        resolution_notes: resolutionNotes || 'Resolved following operational investigation.',
      })
      setResolvingIncident(null)
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to resolve incident.')
    }
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <AlertTriangle className="h-7 w-7 text-rose-400" />
            Incident Management & Logs
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Detect database failures, enforce SLAs, track resolution lifecycles, and inspect sanitized system logs.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowCreateModal(true)}
            className="flex items-center gap-2 px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white rounded-lg text-sm font-medium transition-colors shadow-sm"
          >
            <Plus className="h-4 w-4" />
            Report Incident
          </button>
          <button
            onClick={loadData}
            disabled={loading}
            className="p-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg border border-slate-700"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Metric Cards */}
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <p className="text-xs text-slate-400 uppercase font-semibold">Open Tickets</p>
            <p className="text-2xl font-bold text-rose-400 mt-1">{summary.total_open}</p>
          </div>
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <p className="text-xs text-slate-400 uppercase font-semibold">Investigating</p>
            <p className="text-2xl font-bold text-amber-400 mt-1">{summary.total_investigating}</p>
          </div>
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <p className="text-xs text-slate-400 uppercase font-semibold">Resolved</p>
            <p className="text-2xl font-bold text-emerald-400 mt-1">{summary.total_resolved}</p>
          </div>
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <p className="text-xs text-slate-400 uppercase font-semibold">Critical Open</p>
            <p className="text-2xl font-bold text-red-500 mt-1">{summary.critical_open}</p>
          </div>
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <p className="text-xs text-slate-400 uppercase font-semibold">SLA Breached</p>
            <p className={`text-2xl font-bold mt-1 ${summary.sla_breached_count > 0 ? 'text-rose-500 animate-pulse' : 'text-slate-400'}`}>
              {summary.sla_breached_count}
            </p>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-slate-700 gap-6">
        <button
          onClick={() => setActiveTab('incidents')}
          className={`py-3 text-sm font-semibold border-b-2 flex items-center gap-2 transition-colors ${
            activeTab === 'incidents'
              ? 'border-rose-400 text-rose-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <ShieldAlert className="h-4 w-4" />
          <span>Incident Queue ({incidents.length})</span>
        </button>

        <button
          onClick={() => setActiveTab('logs')}
          className={`py-3 text-sm font-semibold border-b-2 flex items-center gap-2 transition-colors ${
            activeTab === 'logs'
              ? 'border-rose-400 text-rose-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <FileText className="h-4 w-4" />
          <span>Sanitized Log Viewer</span>
        </button>
      </div>

      {/* Tab 1: Incidents List */}
      {activeTab === 'incidents' && (
        <div className="space-y-4">
          {/* Filters */}
          <div className="flex gap-4 items-center">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as any)}
              className="bg-slate-800 border border-slate-700 text-xs text-slate-200 px-3 py-1.5 rounded-lg focus:outline-none"
            >
              <option value="">All Statuses</option>
              <option value="open">Open</option>
              <option value="investigating">Investigating</option>
              <option value="resolved">Resolved</option>
            </select>

            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value as any)}
              className="bg-slate-800 border border-slate-700 text-xs text-slate-200 px-3 py-1.5 rounded-lg focus:outline-none"
            >
              <option value="">All Severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>

          <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden">
            {incidents.length === 0 ? (
              <div className="text-center py-12 text-slate-500 text-sm">
                No incidents match the selected filters.
              </div>
            ) : (
              <table className="w-full text-left text-sm border-collapse">
                <thead>
                  <tr className="bg-slate-900/80 border-b border-slate-700 text-xs text-slate-400 uppercase">
                    <th className="px-4 py-3">Severity</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Incident Title & Details</th>
                    <th className="px-4 py-3">SLA Status</th>
                    <th className="px-4 py-3">Created</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-700/50">
                  {incidents.map((inc) => (
                    <tr key={inc.id} className="hover:bg-slate-700/30">
                      <td className="px-4 py-3">
                        <span
                          className={`text-xs px-2 py-0.5 rounded font-semibold uppercase ${
                            inc.severity === 'critical'
                              ? 'bg-red-500/20 text-red-400 border border-red-500/30'
                              : inc.severity === 'high'
                              ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                              : 'bg-blue-500/20 text-blue-400 border border-blue-500/30'
                          }`}
                        >
                          {inc.severity}
                        </span>
                      </td>

                      <td className="px-4 py-3">
                        <span
                          className={`text-xs font-medium ${
                            inc.status === 'open'
                              ? 'text-rose-400'
                              : inc.status === 'investigating'
                              ? 'text-amber-400'
                              : 'text-emerald-400'
                          }`}
                        >
                          {inc.status.toUpperCase()}
                        </span>
                      </td>

                      <td className="px-4 py-3">
                        <div className="font-semibold text-white text-sm">{inc.title}</div>
                        <div className="text-xs text-slate-400 mt-0.5 whitespace-pre-wrap line-clamp-2">
                          {inc.description}
                        </div>
                        {inc.resolution_notes && (
                          <div className="text-xs text-emerald-300 mt-1 bg-emerald-950/40 p-1.5 rounded border border-emerald-900">
                            <strong>Resolution:</strong> {inc.resolution_notes}
                          </div>
                        )}
                      </td>

                      <td className="px-4 py-3 text-xs">
                        {inc.status === 'resolved' ? (
                          <span className="text-emerald-400 flex items-center gap-1">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Met
                          </span>
                        ) : inc.is_sla_breached ? (
                          <span className="text-red-400 font-bold flex items-center gap-1">
                            <Clock className="h-3.5 w-3.5" /> BREACHED
                          </span>
                        ) : inc.sla_deadline ? (
                          <span className="text-slate-300">
                            Target: {new Date(inc.sla_deadline).toLocaleTimeString()}
                          </span>
                        ) : (
                          <span className="text-slate-500">—</span>
                        )}
                      </td>

                      <td className="px-4 py-3 text-xs text-slate-500">
                        {new Date(inc.created_at).toLocaleString()}
                      </td>

                      <td className="px-4 py-3 text-right">
                        <div className="flex justify-end gap-2">
                          {inc.status === 'open' && (
                            <button
                              onClick={() => handleStatusTransition(inc, 'investigating')}
                              className="px-2.5 py-1 bg-amber-600/30 hover:bg-amber-600/50 text-amber-300 rounded text-xs font-medium border border-amber-500/30 transition-colors"
                            >
                              Investigate
                            </button>
                          )}
                          {inc.status !== 'resolved' && (
                            <button
                              onClick={() => handleStatusTransition(inc, 'resolved')}
                              className="px-2.5 py-1 bg-emerald-600/30 hover:bg-emerald-600/50 text-emerald-300 rounded text-xs font-medium border border-emerald-500/30 transition-colors"
                            >
                              Resolve
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {/* Tab 2: Logs Viewer */}
      {activeTab === 'logs' && (
        <div className="space-y-4">
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
            <div className="flex items-center gap-2 bg-slate-900 border border-slate-700 px-3 py-1.5 rounded-lg w-full md:w-80">
              <Search className="h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Filter logs by message..."
                value={logFilter}
                onChange={(e) => setLogFilter(e.target.value)}
                className="bg-transparent text-xs text-white focus:outline-none w-full"
              />
            </div>

            <div className="text-xs text-slate-400">
              {logAnalysis ? logAnalysis.summary : 'Loading logs...'}
            </div>
          </div>

          <div className="bg-slate-900 border border-slate-700 rounded-xl p-4 font-mono text-xs overflow-x-auto max-h-[500px]">
            {loadingLogs ? (
              <div className="text-center py-12 text-slate-500">Scrubbing and parsing logs...</div>
            ) : !logAnalysis ? (
              <div className="text-center py-12 text-slate-500">No logs ingested.</div>
            ) : (
              <div className="space-y-1.5">
                {logAnalysis.entries
                  .filter((entry) =>
                    logFilter ? entry.message.toLowerCase().includes(logFilter.toLowerCase()) : true
                  )
                  .map((entry, idx) => (
                    <div
                      key={idx}
                      className={`p-2 rounded flex items-start gap-3 ${
                        entry.level === 'ERROR'
                          ? 'bg-rose-950/40 text-rose-200 border-l-2 border-rose-500'
                          : entry.level === 'WARN'
                          ? 'bg-amber-950/30 text-amber-200 border-l-2 border-amber-500'
                          : 'bg-slate-850 text-slate-300'
                      }`}
                    >
                      <span className="text-slate-500 shrink-0 select-none">
                        [{entry.timestamp}]
                      </span>
                      <span
                        className={`font-bold shrink-0 ${
                          entry.level === 'ERROR'
                            ? 'text-red-400'
                            : entry.level === 'WARN'
                            ? 'text-amber-400'
                            : 'text-blue-400'
                        }`}
                      >
                        {entry.level}
                      </span>
                      <span className="flex-1 break-all">{entry.message}</span>
                      {entry.redacted && (
                        <span className="bg-blue-900/60 text-blue-200 text-[10px] px-1.5 py-0.5 rounded shrink-0 border border-blue-700">
                          Redacted
                        </span>
                      )}
                    </div>
                  ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Create Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 w-full max-w-lg space-y-4 shadow-xl">
            <h2 className="text-lg font-bold text-white">Report Operational Incident</h2>
            <form onSubmit={handleCreateIncident} className="space-y-4">
              <div>
                <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                  Incident Title
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g., PostgreSQL primary unresponsive / replica lag"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                  Description & Error Log Excerpt
                </label>
                <textarea
                  required
                  rows={3}
                  placeholder="Details of the failure or symptom..."
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg p-3 text-sm text-white focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                    Severity
                  </label>
                  <select
                    value={newSeverity}
                    onChange={(e) => setNewSeverity(e.target.value as any)}
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none"
                  >
                    <option value="critical">Critical (Outage / Unavailable)</option>
                    <option value="high">High (Degraded / Lag)</option>
                    <option value="medium">Medium (Slow Queries)</option>
                    <option value="low">Low (Maintenance)</option>
                  </select>
                </div>

                <div>
                  <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                    SLA Deadline (Hours)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={72}
                    value={newSlaHours}
                    onChange={(e) => setNewSlaHours(Number(e.target.value))}
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-200 rounded-lg text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white rounded-lg text-sm font-semibold"
                >
                  Create Ticket
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Resolution Modal */}
      {resolvingIncident && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 w-full max-w-lg space-y-4 shadow-xl">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-emerald-400" />
              Resolve Incident #{resolvingIncident.id}
            </h2>
            <p className="text-sm text-slate-300">{resolvingIncident.title}</p>

            <div>
              <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                Resolution Notes (Root Cause & Corrective Action)
              </label>
              <textarea
                rows={4}
                placeholder="Explain the root cause and the fix applied..."
                value={resolutionNotes}
                onChange={(e) => setResolutionNotes(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg p-3 text-sm text-white focus:outline-none"
              />
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setResolvingIncident(null)}
                className="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-200 rounded-lg text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmResolve}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-sm font-semibold"
              >
                Confirm Resolution
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

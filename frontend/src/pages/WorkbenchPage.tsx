import React, { useState, useEffect } from 'react'
import {
  executeWorkbenchQuery,
  getQueryHistory,
  type QueryExecuteResponse,
  type QueryHistoryRecord,
} from '../services/workbenchService'
import { listInstances, type DatabaseInstance } from '../services/monitoringService'
import {
  Play,
  History,
  Terminal,
  ShieldAlert,
  Clock,
  Database,
  CheckCircle2,
  XCircle,
  Sparkles,
} from 'lucide-react'

const QUICK_QUERIES = [
  { label: 'PostgreSQL Version', sql: 'SELECT version();' },
  { label: 'Current Timestamp', sql: 'SELECT NOW() AS server_time;' },
  {
    label: 'Connection Stats',
    sql: 'SELECT datname, count(*) AS connections FROM pg_stat_activity GROUP BY datname;',
  },
]

export default function WorkbenchPage() {
  const [instances, setInstances] = useState<DatabaseInstance[]>([])
  const [selectedInstanceId, setSelectedInstanceId] = useState<number | null>(null)
  const [sql, setSql] = useState<string>('SELECT NOW() AS server_time, version();')
  const [rowLimit, setRowLimit] = useState<number>(100)
  const [executing, setExecuting] = useState<boolean>(false)
  const [result, setResult] = useState<QueryExecuteResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'results' | 'history'>('results')
  const [history, setHistory] = useState<QueryHistoryRecord[]>([])
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false)

  useEffect(() => {
    async function loadInstances() {
      try {
        const data = await listInstances()
        setInstances(data)
        if (data.length > 0) {
          setSelectedInstanceId(data[0].id)
        }
      } catch {
        // Handled via empty state
      }
    }
    loadInstances()
  }, [])

  const handleExecute = async () => {
    if (!selectedInstanceId) {
      setError('Please select a database instance to query.')
      return
    }
    if (!sql.trim()) {
      setError('SQL query cannot be empty.')
      return
    }

    setExecuting(true)
    setError(null)
    setActiveTab('results')

    try {
      const res = await executeWorkbenchQuery({
        instance_id: selectedInstanceId,
        sql,
        row_limit: rowLimit,
      })
      setResult(res)
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Execution error.'
      setError(msg)
      setResult(null)
    } finally {
      setExecuting(false)
    }
  }

  const loadHistory = async () => {
    setLoadingHistory(true)
    try {
      const data = await getQueryHistory(selectedInstanceId || undefined, 50)
      setHistory(data)
    } catch {
      // Ignore or show notification
    } finally {
      setLoadingHistory(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      handleExecute()
    }
  }

  return (
    <div className="p-6 space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Terminal className="h-7 w-7 text-indigo-400" />
            SQL Workbench
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Execute safe, read-only SQL queries against isolated PostgreSQL lab instances.
          </p>
        </div>

        {/* Instance selector & Row limit */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-800 border border-slate-700 px-3 py-1.5 rounded-lg">
            <Database className="h-4 w-4 text-indigo-400" />
            <select
              value={selectedInstanceId || ''}
              onChange={(e) => setSelectedInstanceId(Number(e.target.value))}
              className="bg-transparent text-sm text-white focus:outline-none"
            >
              {instances.length === 0 ? (
                <option value="">No instances available</option>
              ) : (
                instances.map((inst) => (
                  <option key={inst.id} value={inst.id} className="bg-slate-800 text-white">
                    {inst.name} ({inst.host}:{inst.port}/{inst.db_name})
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="flex items-center gap-2 bg-slate-800 border border-slate-700 px-3 py-1.5 rounded-lg text-sm text-slate-300">
            <span>Limit:</span>
            <select
              value={rowLimit}
              onChange={(e) => setRowLimit(Number(e.target.value))}
              className="bg-transparent text-sm text-white focus:outline-none"
            >
              <option value={50} className="bg-slate-800 text-white">50</option>
              <option value={100} className="bg-slate-800 text-white">100</option>
              <option value={250} className="bg-slate-800 text-white">250</option>
              <option value={500} className="bg-slate-800 text-white">500</option>
            </select>
          </div>
        </div>
      </div>

      {/* Safety Notice Banner */}
      <div className="bg-blue-950/40 border border-blue-800/60 rounded-xl p-3.5 flex items-center gap-3 text-xs text-blue-300">
        <ShieldAlert className="h-5 w-5 text-blue-400 shrink-0" />
        <div>
          <span className="font-semibold text-blue-200">Read-Only Safety Boundary Active: </span>
          Only single <code className="bg-blue-900/60 px-1 py-0.5 rounded text-blue-100">SELECT</code> queries are allowed with strict transaction limits and statement timeouts. DDL/DML, multi-statement queries, and destructive commands are rejected.
        </div>
      </div>

      {/* SQL Editor Area */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-sm">
        <div className="flex items-center justify-between px-4 py-2.5 bg-slate-850 border-b border-slate-700">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">SQL Query</span>
            <span className="text-xs text-slate-500">(Ctrl + Enter to run)</span>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400 flex items-center gap-1">
              <Sparkles className="h-3.5 w-3.5 text-yellow-400" />
              Templates:
            </span>
            {QUICK_QUERIES.map((q) => (
              <button
                key={q.label}
                onClick={() => setSql(q.sql)}
                className="text-xs bg-slate-700 hover:bg-slate-600 text-slate-200 px-2 py-1 rounded transition-colors"
              >
                {q.label}
              </button>
            ))}
          </div>
        </div>

        <textarea
          value={sql}
          onChange={(e) => setSql(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={5}
          placeholder="Enter a SELECT statement..."
          className="w-full bg-slate-900/80 p-4 font-mono text-sm text-indigo-100 focus:outline-none resize-y selection:bg-indigo-500 selection:text-white"
        />

        <div className="flex items-center justify-between px-4 py-3 bg-slate-800 border-t border-slate-700">
          <div className="text-xs text-slate-400">
            {executing ? (
              <span className="flex items-center gap-2 text-indigo-400 animate-pulse">
                <Clock className="h-4 w-4 animate-spin" /> Executing query on PostgreSQL...
              </span>
            ) : result ? (
              <span className="text-emerald-400 font-medium">
                {result.message}
              </span>
            ) : (
              <span>Ready</span>
            )}
          </div>

          <button
            onClick={handleExecute}
            disabled={executing || !selectedInstanceId}
            className="flex items-center gap-2 px-5 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-lg font-medium text-sm transition-colors shadow-sm"
          >
            <Play className={`h-4 w-4 fill-current ${executing ? 'animate-spin' : ''}`} />
            Run Query
          </button>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-rose-950/40 border border-rose-800 rounded-xl p-4 flex items-start gap-3 text-rose-200 text-sm">
          <XCircle className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-300">Query Validation or Execution Error</div>
            <div className="mt-1 font-mono text-xs text-rose-200/90 whitespace-pre-wrap">{error}</div>
          </div>
        </div>
      )}

      {/* Results & History Tabs */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-700 px-4 bg-slate-850">
          <div className="flex gap-4">
            <button
              onClick={() => setActiveTab('results')}
              className={`py-3 text-sm font-semibold border-b-2 transition-colors flex items-center gap-2 ${
                activeTab === 'results'
                  ? 'border-indigo-500 text-indigo-400'
                  : 'border-transparent text-slate-400 hover:text-slate-200'
              }`}
            >
              <span>Query Results</span>
              {result && (
                <span className="bg-slate-700 text-xs px-2 py-0.5 rounded-full text-slate-300">
                  {result.row_count}
                </span>
              )}
            </button>

            <button
              onClick={() => {
                setActiveTab('history')
                loadHistory()
              }}
              className={`py-3 text-sm font-semibold border-b-2 transition-colors flex items-center gap-2 ${
                activeTab === 'history'
                  ? 'border-indigo-500 text-indigo-400'
                  : 'border-transparent text-slate-400 hover:text-slate-200'
              }`}
            >
              <History className="h-4 w-4" />
              <span>Query History</span>
            </button>
          </div>
        </div>

        {/* Tab content */}
        <div className="p-4">
          {activeTab === 'results' && (
            <div>
              {!result && !error && (
                <div className="text-center py-12 text-slate-500 text-sm">
                  Run a query to view results in tabular format.
                </div>
              )}

              {result && (
                <div className="overflow-x-auto max-h-96">
                  {result.columns.length === 0 ? (
                    <div className="text-center py-8 text-slate-400 text-sm">Query returned 0 columns.</div>
                  ) : (
                    <table className="w-full text-left text-sm border-collapse">
                      <thead>
                        <tr className="bg-slate-900/80 border-b border-slate-700 text-slate-300 font-semibold sticky top-0">
                          <th className="px-3 py-2 w-12 text-center text-slate-500 text-xs">#</th>
                          {result.columns.map((col, idx) => (
                            <th key={idx} className="px-4 py-2 border-l border-slate-700/60 font-mono text-xs">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-700/50">
                        {result.rows.length === 0 ? (
                          <tr>
                            <td
                              colSpan={result.columns.length + 1}
                              className="px-4 py-8 text-center text-slate-500"
                            >
                              0 rows returned.
                            </td>
                          </tr>
                        ) : (
                          result.rows.map((row, rIdx) => (
                            <tr key={rIdx} className="hover:bg-slate-700/30">
                              <td className="px-3 py-1.5 text-center text-xs text-slate-500 font-mono">
                                {rIdx + 1}
                              </td>
                              {row.map((cell, cIdx) => (
                                <td
                                  key={cIdx}
                                  className="px-4 py-1.5 border-l border-slate-700/40 text-slate-200 font-mono text-xs whitespace-nowrap"
                                >
                                  {cell === null ? (
                                    <span className="text-slate-500 italic">null</span>
                                  ) : (
                                    String(cell)
                                  )}
                                </td>
                              ))}
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  )}
                </div>
              )}
            </div>
          )}

          {activeTab === 'history' && (
            <div>
              {loadingHistory ? (
                <div className="text-center py-8 text-slate-400 text-sm">Loading query history...</div>
              ) : history.length === 0 ? (
                <div className="text-center py-8 text-slate-500 text-sm">No historical queries found.</div>
              ) : (
                <div className="overflow-x-auto max-h-96">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="text-slate-400 border-b border-slate-700 text-xs uppercase">
                        <th className="px-4 py-2">Status</th>
                        <th className="px-4 py-2">Query</th>
                        <th className="px-4 py-2">Rows</th>
                        <th className="px-4 py-2">Duration</th>
                        <th className="px-4 py-2">Executed At</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-700/50">
                      {history.map((h) => (
                        <tr key={h.id} className="hover:bg-slate-700/30 text-xs">
                          <td className="px-4 py-2">
                            {h.status === 'success' ? (
                              <span className="flex items-center gap-1 text-emerald-400 font-medium">
                                <CheckCircle2 className="h-3.5 w-3.5" /> Success
                              </span>
                            ) : (
                              <span className="flex items-center gap-1 text-rose-400 font-medium">
                                <XCircle className="h-3.5 w-3.5" /> Error
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2 font-mono text-slate-300 max-w-md truncate">
                            <button
                              onClick={() => setSql(h.query_text)}
                              title="Click to copy into editor"
                              className="text-left hover:text-indigo-300 truncate w-full"
                            >
                              {h.query_text}
                            </button>
                          </td>
                          <td className="px-4 py-2 text-slate-400">{h.row_count ?? '—'}</td>
                          <td className="px-4 py-2 text-slate-400">{h.duration_ms} ms</td>
                          <td className="px-4 py-2 text-slate-500">
                            {new Date(h.executed_at).toLocaleTimeString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

import { useState, useEffect } from 'react'
import {
  explainQuery,
  runIndexExperiment,
  seedSampleData,
  type ExplainResponse,
  type IndexExperimentResponse,
} from '../services/performanceService'
import { listInstances, type DatabaseInstance } from '../services/monitoringService'
import {
  Gauge,
  Play,
  Zap,
  Clock,
  Sparkles,
  AlertTriangle,
  CheckCircle,
  Database,
  ArrowRight,
  TrendingUp,
} from 'lucide-react'

export default function PerformancePage() {
  const [instances, setInstances] = useState<DatabaseInstance[]>([])
  const [selectedInstanceId, setSelectedInstanceId] = useState<number | null>(null)
  const [activeTab, setActiveTab] = useState<'explain' | 'experiment'>('explain')

  // EXPLAIN State
  const [explainSql, setExplainSql] = useState<string>(
    'SELECT * FROM lab_customers WHERE country_code = \'IND\';'
  )
  const [isAnalyze, setIsAnalyze] = useState<boolean>(true)
  const [explaining, setExplaining] = useState<boolean>(false)
  const [explainResult, setExplainResult] = useState<ExplainResponse | null>(null)
  const [explainError, setExplainError] = useState<string | null>(null)

  // Experiment State
  const [expTable, setExpTable] = useState<string>('lab_customers')
  const [expColumn, setExpColumn] = useState<string>('country_code')
  const [expQuery, setExpQuery] = useState<string>(
    'SELECT * FROM lab_customers WHERE country_code = \'IND\';'
  )
  const [experimenting, setExperimenting] = useState<boolean>(false)
  const [expResult, setExpResult] = useState<IndexExperimentResponse | null>(null)
  const [expError, setExpError] = useState<string | null>(null)
  const [seeding, setSeeding] = useState<boolean>(false)
  const [seedNotice, setSeedNotice] = useState<string | null>(null)

  useEffect(() => {
    async function loadInstances() {
      try {
        const data = await listInstances()
        setInstances(data)
        if (data.length > 0) setSelectedInstanceId(data[0].id)
      } catch {
        // empty state
      }
    }
    loadInstances()
  }, [])

  const handleExplain = async () => {
    if (!selectedInstanceId) return
    setExplaining(true)
    setExplainError(null)
    try {
      const data = await explainQuery({
        instance_id: selectedInstanceId,
        sql: explainSql,
        analyze: isAnalyze,
      })
      setExplainResult(data)
    } catch (err: any) {
      setExplainError(err.response?.data?.detail || err.message || 'EXPLAIN failed.')
      setExplainResult(null)
    } finally {
      setExplaining(false)
    }
  }

  const handleRunExperiment = async () => {
    if (!selectedInstanceId) return
    setExperimenting(true)
    setExpError(null)
    try {
      const data = await runIndexExperiment({
        instance_id: selectedInstanceId,
        table_name: expTable,
        column_name: expColumn,
        query_sql: expQuery,
      })
      setExpResult(data)
    } catch (err: any) {
      setExpError(err.response?.data?.detail || err.message || 'Experiment failed.')
      setExpResult(null)
    } finally {
      setExperimenting(false)
    }
  }

  const handleSeedData = async () => {
    if (!selectedInstanceId) return
    setSeeding(true)
    setSeedNotice(null)
    try {
      const res = await seedSampleData(selectedInstanceId, 10000)
      setSeedNotice(res.message)
    } catch (err: any) {
      setExpError(err.response?.data?.detail || err.message || 'Seeding failed.')
    } finally {
      setSeeding(false)
    }
  }

  return (
    <div className="p-6 space-y-6">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Gauge className="h-7 w-7 text-amber-400" />
            SQL Performance Analyzer
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Investigate real PostgreSQL query execution plans and run before/after index benchmarking.
          </p>
        </div>

        {/* Instance Selector */}
        <div className="flex items-center gap-2 bg-slate-800 border border-slate-700 px-3 py-1.5 rounded-lg">
          <Database className="h-4 w-4 text-amber-400" />
          <select
            value={selectedInstanceId || ''}
            onChange={(e) => setSelectedInstanceId(Number(e.target.value))}
            className="bg-transparent text-sm text-white focus:outline-none"
          >
            {instances.map((inst) => (
              <option key={inst.id} value={inst.id} className="bg-slate-800 text-white">
                {inst.name} ({inst.host}:{inst.port}/{inst.db_name})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-700 gap-6">
        <button
          onClick={() => setActiveTab('explain')}
          className={`py-3 text-sm font-semibold border-b-2 flex items-center gap-2 transition-colors ${
            activeTab === 'explain'
              ? 'border-amber-400 text-amber-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Zap className="h-4 w-4" />
          <span>Execution Plan (EXPLAIN)</span>
        </button>

        <button
          onClick={() => setActiveTab('experiment')}
          className={`py-3 text-sm font-semibold border-b-2 flex items-center gap-2 transition-colors ${
            activeTab === 'experiment'
              ? 'border-amber-400 text-amber-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <TrendingUp className="h-4 w-4" />
          <span>Index Comparison Lab</span>
        </button>
      </div>

      {/* Tab 1: EXPLAIN & EXPLAIN ANALYZE */}
      {activeTab === 'explain' && (
        <div className="space-y-6">
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                Query to Explain
              </span>
              <div className="flex items-center gap-2">
                <label className="text-xs text-slate-300 flex items-center gap-2 cursor-pointer select-none bg-slate-900/60 px-2.5 py-1 rounded border border-slate-700">
                  <input
                    type="checkbox"
                    checked={isAnalyze}
                    onChange={(e) => setIsAnalyze(e.target.checked)}
                    className="rounded text-amber-500 focus:ring-0"
                  />
                  <span>Run EXPLAIN ANALYZE (Measures real runtime)</span>
                </label>
              </div>
            </div>

            <textarea
              value={explainSql}
              onChange={(e) => setExplainSql(e.target.value)}
              rows={3}
              className="w-full bg-slate-900/80 p-3.5 font-mono text-sm text-amber-100 rounded-lg border border-slate-700 focus:outline-none"
            />

            <div className="flex justify-between items-center">
              <div className="text-xs text-slate-400">
                {isAnalyze
                  ? 'Executes query safely inside a read-only transaction to measure actual buffer hits and millisecond timings.'
                  : 'Estimates optimizer costs without executing query.'}
              </div>

              <button
                onClick={handleExplain}
                disabled={explaining || !selectedInstanceId}
                className="flex items-center gap-2 px-5 py-2 bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white rounded-lg font-medium text-sm transition-colors"
              >
                <Play className={`h-4 w-4 fill-current ${explaining ? 'animate-spin' : ''}`} />
                Analyze Plan
              </button>
            </div>
          </div>

          {explainError && (
            <div className="bg-rose-950/40 border border-rose-800 rounded-xl p-4 text-rose-200 text-sm">
              {explainError}
            </div>
          )}

          {explainResult && (
            <div className="space-y-4">
              {/* Metric Cards */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                  <p className="text-xs text-slate-400 uppercase">Execution Time</p>
                  <p className="text-2xl font-bold text-white mt-1">
                    {explainResult.execution_time_ms != null
                      ? `${explainResult.execution_time_ms.toFixed(2)} ms`
                      : 'N/A (EXPLAIN only)'}
                  </p>
                </div>

                <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                  <p className="text-xs text-slate-400 uppercase">Total Optimizer Cost</p>
                  <p className="text-2xl font-bold text-amber-400 mt-1">
                    {explainResult.total_cost != null ? explainResult.total_cost.toFixed(2) : '—'}
                  </p>
                </div>

                <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                  <p className="text-xs text-slate-400 uppercase">Scan Technique</p>
                  <p
                    className={`text-lg font-bold mt-1 ${
                      explainResult.has_seq_scan ? 'text-rose-400' : 'text-emerald-400'
                    }`}
                  >
                    {explainResult.scan_types.join(', ') || 'Unknown'}
                  </p>
                </div>

                <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                  <p className="text-xs text-slate-400 uppercase">Planning Time</p>
                  <p className="text-2xl font-bold text-slate-300 mt-1">
                    {explainResult.planning_time_ms != null
                      ? `${explainResult.planning_time_ms.toFixed(2)} ms`
                      : '—'}
                  </p>
                </div>
              </div>

              {/* Recommendations */}
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-2">
                <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-amber-400" />
                  DB AMS Optimization Insights
                </h3>
                {explainResult.recommendations.map((rec, i) => (
                  <div key={i} className="flex items-start gap-2 text-sm text-slate-300">
                    <span className="text-amber-400 mt-0.5">•</span>
                    <span>{rec}</span>
                  </div>
                ))}
              </div>

              {/* Raw JSON Plan Viewer */}
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-4 overflow-hidden">
                <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block mb-2">
                  Full PostgreSQL Execution Plan (JSON)
                </span>
                <pre className="bg-slate-900 p-4 rounded-lg font-mono text-xs text-emerald-300 overflow-x-auto max-h-64">
                  {JSON.stringify(explainResult.raw_plan, null, 2)}
                </pre>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Index Comparison Experiment */}
      {activeTab === 'experiment' && (
        <div className="space-y-6">
          {/* Seeding & Setup Banner */}
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <Database className="h-5 w-5 text-indigo-400" />
                Benchmark Sample Dataset
              </h2>
              <p className="text-slate-400 text-xs mt-1">
                Populate table <code className="text-indigo-300">lab_customers</code> with 10,000 synthetic rows to demonstrate scan speedup.
              </p>
            </div>

            <button
              onClick={handleSeedData}
              disabled={seeding || !selectedInstanceId}
              className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-lg text-xs font-medium transition-colors"
            >
              <Clock className={`h-4 w-4 ${seeding ? 'animate-spin' : ''}`} />
              {seeding ? 'Populating...' : 'Seed 10,000 Lab Rows'}
            </button>
          </div>

          {seedNotice && (
            <div className="bg-emerald-950/40 border border-emerald-800 rounded-xl p-3 text-emerald-200 text-xs flex items-center gap-2">
              <CheckCircle className="h-4 w-4 text-emerald-400 shrink-0" />
              {seedNotice}
            </div>
          )}

          {/* Experiment Inputs */}
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-semibold text-slate-400 uppercase block mb-1">
                  Target Table
                </label>
                <input
                  type="text"
                  value={expTable}
                  onChange={(e) => setExpTable(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white font-mono focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-400 uppercase block mb-1">
                  Indexed Column
                </label>
                <input
                  type="text"
                  value={expColumn}
                  onChange={(e) => setExpColumn(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white font-mono focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-400 uppercase block mb-1">
                Benchmark Query
              </label>
              <textarea
                value={expQuery}
                onChange={(e) => setExpQuery(e.target.value)}
                rows={2}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg p-3 text-sm text-amber-100 font-mono focus:outline-none"
              />
            </div>

            <div className="flex justify-end">
              <button
                onClick={handleRunExperiment}
                disabled={experimenting || !selectedInstanceId}
                className="flex items-center gap-2 px-5 py-2.5 bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white rounded-lg font-medium text-sm transition-colors shadow-sm"
              >
                <Play className={`h-4 w-4 fill-current ${experimenting ? 'animate-spin' : ''}`} />
                {experimenting ? 'Benchmarking Plans...' : 'Run Index Experiment'}
              </button>
            </div>
          </div>

          {expError && (
            <div className="bg-rose-950/40 border border-rose-800 rounded-xl p-4 text-rose-200 text-sm">
              {expError}
            </div>
          )}

          {/* Comparison Cards */}
          {expResult && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Before Index */}
                <div className="bg-slate-800/90 border border-rose-800/60 rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-rose-400 uppercase tracking-wider">
                      Baseline (Without Index)
                    </span>
                    <span className="bg-rose-950 text-rose-300 text-xs px-2.5 py-0.5 rounded-full border border-rose-700">
                      {expResult.before_index.scan_type}
                    </span>
                  </div>

                  <div className="text-3xl font-extrabold text-white">
                    {expResult.before_index.execution_time_ms.toFixed(2)} ms
                  </div>
                  <p className="text-xs text-slate-400">
                    Optimizer Cost: {expResult.before_index.total_cost}
                  </p>
                  <p className="text-xs text-slate-500 font-mono">
                    {expResult.before_index.plan_summary}
                  </p>
                </div>

                {/* After Index */}
                <div className="bg-slate-800/90 border border-emerald-800/60 rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-emerald-400 uppercase tracking-wider">
                      Optimized (With B-Tree Index)
                    </span>
                    <span className="bg-emerald-950 text-emerald-300 text-xs px-2.5 py-0.5 rounded-full border border-emerald-700">
                      {expResult.after_index.scan_type}
                    </span>
                  </div>

                  <div className="text-3xl font-extrabold text-white flex items-center gap-3">
                    {expResult.after_index.execution_time_ms.toFixed(2)} ms
                    {expResult.speedup_factor && (
                      <span className="text-xs font-bold bg-emerald-500/20 text-emerald-300 px-2 py-1 rounded">
                        {expResult.speedup_factor}x faster
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400">
                    Optimizer Cost: {expResult.after_index.total_cost}
                  </p>
                  <p className="text-xs text-slate-500 font-mono">
                    {expResult.after_index.plan_summary}
                  </p>
                </div>
              </div>

              {/* Summary and Recommendation */}
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-2">
                <h4 className="text-sm font-semibold text-white flex items-center gap-2">
                  <ArrowRight className="h-4 w-4 text-emerald-400" />
                  Measured Finding
                </h4>
                <p className="text-sm text-slate-300">{expResult.recommendation}</p>
              </div>

              {/* Tradeoffs Note */}
              <div className="bg-amber-950/30 border border-amber-800/60 rounded-xl p-4 flex items-start gap-3 text-xs text-amber-200">
                <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold text-amber-300 mb-1">
                    Database Administrator (DB AMS) Engineering Concept:
                  </div>
                  {expResult.tradeoffs_note}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

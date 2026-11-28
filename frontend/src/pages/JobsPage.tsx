import { useState, useEffect } from 'react'
import {
  listJobs,
  listJobRuns,
  triggerJob,
  type JobDefinition,
  type JobRun,
} from '../services/jobService'
import {
  CalendarClock,
  Play,
  CheckCircle2,
  XCircle,
  Clock,
  RefreshCw,
  AlertCircle,
  ShieldCheck,
} from 'lucide-react'

export default function JobsPage() {
  const [jobs, setJobs] = useState<JobDefinition[]>([])
  const [history, setHistory] = useState<JobRun[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [triggeringJob, setTriggeringJob] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const loadData = async () => {
    setLoading(true)
    try {
      const [jobsData, runsData] = await Promise.all([listJobs(), listJobRuns(50)])
      setJobs(jobsData)
      setHistory(runsData)
    } catch {
      // empty state
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    const timer = setInterval(loadData, 30_000)
    return () => clearInterval(timer)
  }, [])

  const handleTrigger = async (jobName: string) => {
    setTriggeringJob(jobName)
    setNotice(null)
    try {
      const res = await triggerJob(jobName)
      setNotice(res.message)
      setTimeout(loadData, 1000)
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to trigger job.')
    } finally {
      setTriggeringJob(null)
    }
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <CalendarClock className="h-7 w-7 text-cyan-400" />
            Scheduled Jobs & Automation
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            APScheduler recurring background tasks, bounded retries, and non-overlapping executions.
          </p>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-lg text-sm"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {notice && (
        <div className="bg-cyan-950/40 border border-cyan-800 rounded-xl p-3 text-cyan-200 text-xs flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-cyan-400 shrink-0" />
          {notice}
        </div>
      )}

      {/* Active Jobs Card */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-slate-700 bg-slate-850 flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-cyan-400" />
            Registered Scheduled Jobs
          </h2>
          <span className="text-xs text-slate-400">APScheduler Daemon Active</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="bg-slate-900/80 border-b border-slate-700 text-xs text-slate-400 uppercase">
                <th className="px-6 py-3">Job Name</th>
                <th className="px-6 py-3">Interval</th>
                <th className="px-6 py-3">Next Execution</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-700/50">
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-slate-700/30">
                  <td className="px-6 py-4">
                    <div className="font-semibold text-white">{job.name}</div>
                    <div className="text-xs text-slate-400 mt-0.5">{job.description}</div>
                  </td>

                  <td className="px-6 py-4 text-xs text-slate-300 font-mono">
                    Every {job.interval_seconds < 60 ? `${job.interval_seconds}s` : `${Math.round(job.interval_seconds / 60)}m`}
                  </td>

                  <td className="px-6 py-4 text-xs text-cyan-300">
                    {job.next_run_time ? (
                      <span className="flex items-center gap-1.5">
                        <Clock className="h-3.5 w-3.5" />
                        {new Date(job.next_run_time).toLocaleTimeString()}
                      </span>
                    ) : (
                      'Interval Trigger'
                    )}
                  </td>

                  <td className="px-6 py-4 text-xs">
                    <span className="bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 px-2.5 py-0.5 rounded font-semibold uppercase">
                      {job.status}
                    </span>
                  </td>

                  <td className="px-6 py-4 text-right">
                    <button
                      onClick={() => handleTrigger(job.id)}
                      disabled={triggeringJob === job.id}
                      className="px-3 py-1.5 bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white rounded text-xs font-semibold inline-flex items-center gap-1.5 transition-colors"
                    >
                      <Play className={`h-3 w-3 fill-current ${triggeringJob === job.id ? 'animate-spin' : ''}`} />
                      Trigger Now
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Execution History */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-slate-700 bg-slate-850">
          <h2 className="text-base font-semibold text-white">Job Execution History</h2>
        </div>

        <div className="overflow-x-auto max-h-[420px]">
          {history.length === 0 ? (
            <div className="text-center py-12 text-slate-500 text-sm">
              No job execution history recorded yet.
            </div>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="bg-slate-900/80 border-b border-slate-700 text-xs text-slate-400 uppercase sticky top-0">
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Job Name</th>
                  <th className="px-6 py-3">Outcome Details</th>
                  <th className="px-6 py-3">Duration</th>
                  <th className="px-6 py-3">Retries</th>
                  <th className="px-6 py-3">Executed At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-700/50">
                {history.map((run) => (
                  <tr key={run.id} className="hover:bg-slate-700/30 text-xs">
                    <td className="px-6 py-3">
                      {run.status === 'succeeded' ? (
                        <span className="flex items-center gap-1 text-emerald-400 font-semibold">
                          <CheckCircle2 className="h-4 w-4" /> Succeeded
                        </span>
                      ) : run.status === 'running' ? (
                        <span className="flex items-center gap-1 text-amber-400 font-semibold">
                          <Clock className="h-4 w-4 animate-spin" /> Running
                        </span>
                      ) : run.status === 'skipped' ? (
                        <span className="flex items-center gap-1 text-slate-400 font-semibold">
                          <AlertCircle className="h-4 w-4" /> Skipped
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-rose-400 font-semibold">
                          <XCircle className="h-4 w-4" /> Failed
                        </span>
                      )}
                    </td>

                    <td className="px-6 py-3 font-mono text-white font-medium">
                      {run.job_name}
                    </td>

                    <td className="px-6 py-3 text-slate-300">
                      {run.error_message ? (
                        <span className="text-rose-300 font-mono">{run.error_message}</span>
                      ) : (
                        <span>{run.details || 'Task completed successfully.'}</span>
                      )}
                    </td>

                    <td className="px-6 py-3 text-slate-400 font-mono">
                      {run.duration_ms != null ? `${run.duration_ms} ms` : '—'}
                    </td>

                    <td className="px-6 py-3 text-slate-400 font-mono">
                      {run.retry_count}
                    </td>

                    <td className="px-6 py-3 text-slate-500">
                      {new Date(run.started_at).toLocaleTimeString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  )
}

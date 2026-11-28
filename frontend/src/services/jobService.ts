import api from './api'

export interface JobDefinition {
  id: string
  name: string
  interval_seconds: number
  next_run_time: string | null
  description: string
  status: string
}

export interface JobRun {
  id: number
  job_name: string
  status: 'running' | 'succeeded' | 'failed' | 'skipped'
  started_at: string
  finished_at: string | null
  duration_ms: number | null
  retry_count: number
  error_message: string | null
  details: string | null
}

export interface JobTriggerResponse {
  job_name: string
  status: string
  message: string
}

export async function listJobs(): Promise<JobDefinition[]> {
  const res = await api.get<JobDefinition[]>('/jobs/')
  return res.data
}

export async function listJobRuns(limit = 50): Promise<JobRun[]> {
  const res = await api.get<JobRun[]>('/jobs/history', { params: { limit } })
  return res.data
}

export async function triggerJob(jobName: string): Promise<JobTriggerResponse> {
  const res = await api.post<JobTriggerResponse>(`/jobs/${jobName}/trigger`)
  return res.data
}

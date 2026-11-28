import api from './api'

export type IncidentSeverity = 'critical' | 'high' | 'medium' | 'low'
export type IncidentStatus = 'open' | 'investigating' | 'resolved'

export interface IncidentOut {
  id: number
  title: string
  description: string
  severity: IncidentSeverity
  status: IncidentStatus
  source: string
  instance_id: number | null
  assigned_to_id: number | null
  dedup_key: string | null
  resolution_notes: string | null
  sla_deadline: string | null
  created_at: string
  resolved_at: string | null
  is_sla_breached: boolean
}

export interface IncidentSummary {
  total_open: number
  total_investigating: number
  total_resolved: number
  critical_open: number
  sla_breached_count: number
}

export interface IncidentCreate {
  title: string
  description: string
  severity?: IncidentSeverity
  source?: string
  instance_id?: number | null
  sla_hours?: number
}

export interface IncidentUpdate {
  status?: IncidentStatus
  assigned_to_id?: number | null
  resolution_notes?: string
}

export interface LogEntry {
  timestamp: string
  level: 'ERROR' | 'WARN' | 'INFO' | 'DEBUG'
  source: string
  message: string
  redacted: boolean
}

export interface LogAnalysisResponse {
  source: string
  total_lines: number
  error_count: number
  warn_count: number
  entries: LogEntry[]
  summary: string
}

export async function listIncidents(params?: {
  status_filter?: IncidentStatus
  severity_filter?: IncidentSeverity
  instance_id?: number
}): Promise<IncidentOut[]> {
  const res = await api.get<IncidentOut[]>('/incidents/', { params })
  return res.data
}

export async function getIncidentsSummary(): Promise<IncidentSummary> {
  const res = await api.get<IncidentSummary>('/incidents/summary')
  return res.data
}

export async function createIncident(data: IncidentCreate): Promise<IncidentOut> {
  const res = await api.post<IncidentOut>('/incidents/', data)
  return res.data
}

export async function updateIncident(id: number, data: IncidentUpdate): Promise<IncidentOut> {
  const res = await api.patch<IncidentOut>(`/incidents/${id}`, data)
  return res.data
}

export async function analyzeLogs(source = 'postgresql-main.log'): Promise<LogAnalysisResponse> {
  const res = await api.get<LogAnalysisResponse>('/logs/analyze', { params: { source } })
  return res.data
}

import api from '../services/api'

export interface DatabaseInstance {
  id: number
  name: string
  host: string
  port: number
  db_name: string
  db_user: string
  description: string | null
  is_active: boolean
  created_at: string
}

export interface HealthCheckSummary {
  instance_id: number
  instance_name: string
  latest_status: 'healthy' | 'degraded' | 'unavailable' | null
  latest_checked_at: string | null
  latest_response_time_ms: number | null
  uptime_pct_24h: number | null
}

export interface HealthCheckRecord {
  id: number
  instance_id: number
  checked_at: string
  status: 'healthy' | 'degraded' | 'unavailable'
  response_time_ms: number | null
  error_message: string | null
  db_version: string | null
  active_connections: number | null
  max_connections: number | null
}

export async function listInstances(): Promise<DatabaseInstance[]> {
  const r = await api.get<DatabaseInstance[]>('/instances/')
  return r.data
}

export async function getHealthSummary(): Promise<HealthCheckSummary[]> {
  const r = await api.get<HealthCheckSummary[]>('/health-checks/summary')
  return r.data
}

export async function triggerHealthCheck(instanceId: number): Promise<HealthCheckRecord> {
  const r = await api.post<HealthCheckRecord>(`/health-checks/${instanceId}/check`)
  return r.data
}

export async function getHealthHistory(instanceId: number, limit = 50): Promise<HealthCheckRecord[]> {
  const r = await api.get<HealthCheckRecord[]>(`/health-checks/${instanceId}/history`, {
    params: { limit },
  })
  return r.data
}


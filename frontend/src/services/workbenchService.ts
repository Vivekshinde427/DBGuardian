import api from './api'

export interface QueryExecuteRequest {
  instance_id: number
  sql: string
  row_limit?: number
}

export interface QueryExecuteResponse {
  columns: string[]
  rows: (string | number | boolean | null)[][]
  row_count: number
  duration_ms: number
  truncated: boolean
  message?: string
}

export interface QueryHistoryRecord {
  id: number
  instance_id: number
  query_text: string
  status: 'success' | 'error'
  duration_ms: number
  row_count: number | null
  error_message: string | null
  executed_at: string
}

export interface TableColumnInfo {
  column_name: string
  data_type: string
  is_nullable: boolean
}

export interface TableInfo {
  table_name: string
  columns: TableColumnInfo[]
}

export async function executeWorkbenchQuery(payload: QueryExecuteRequest): Promise<QueryExecuteResponse> {
  const response = await api.post<QueryExecuteResponse>('/workbench/execute', payload)
  return response.data
}

export async function getQueryHistory(instanceId?: number, limit = 50): Promise<QueryHistoryRecord[]> {
  const response = await api.get<QueryHistoryRecord[]>('/workbench/history', {
    params: { instance_id: instanceId, limit },
  })
  return response.data
}

export async function getInstanceSchema(instanceId: number): Promise<TableInfo[]> {
  const response = await api.get<TableInfo[]>(`/workbench/schema/${instanceId}`)
  return response.data
}

import api from './api'

export interface ExplainRequest {
  instance_id: number
  sql: string
  analyze?: boolean
}

export interface ExplainResponse {
  plan_format: string
  raw_plan: Record<string, any>[]
  summary: string
  total_cost?: number
  execution_time_ms?: number
  planning_time_ms?: number
  scan_types: string[]
  has_seq_scan: boolean
  recommendations: string[]
}

export interface IndexExperimentRequest {
  instance_id: number
  table_name: string
  column_name: string
  query_sql: string
}

export interface IndexExperimentResult {
  scan_type: string
  execution_time_ms: number
  total_cost: number
  plan_summary: string
}

export interface IndexExperimentResponse {
  table_name: string
  column_name: string
  before_index: IndexExperimentResult
  after_index: IndexExperimentResult
  speedup_factor?: number
  recommendation: string
  tradeoffs_note: string
}

export interface SeedDataResponse {
  table_name: string
  rows_inserted: number
  status: string
  message: string
}

export async function explainQuery(payload: ExplainRequest): Promise<ExplainResponse> {
  const response = await api.post<ExplainResponse>('/performance/explain', payload)
  return response.data
}

export async function runIndexExperiment(payload: IndexExperimentRequest): Promise<IndexExperimentResponse> {
  const response = await api.post<IndexExperimentResponse>('/performance/index-experiment', payload)
  return response.data
}

export async function seedSampleData(instanceId: number, rowCount = 10000): Promise<SeedDataResponse> {
  const response = await api.post<SeedDataResponse>('/performance/seed-sample-data', {
    instance_id: instanceId,
    row_count: rowCount,
  })
  return response.data
}

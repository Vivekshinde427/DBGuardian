import api from './api'

export interface BackupRecord {
  id: number
  instance_id: number
  backup_name: string
  file_path: string
  file_size_bytes: number | null
  status: 'in_progress' | 'completed' | 'failed'
  verification_status: 'unverified' | 'verified' | 'failed'
  started_at: string
  completed_at: string | null
  error_message: string | null
  verification_details: string | null
}

export interface RestoreVerifyResponse {
  backup_id: number
  verification_status: string
  verified_at: string
  artifact_size_bytes: number
  disposable_target_db: string
  message: string
  details?: string
}

export async function listBackups(instanceId?: number): Promise<BackupRecord[]> {
  const res = await api.get<BackupRecord[]>('/backups/', { params: { instance_id: instanceId } })
  return res.data
}

export async function createBackup(instanceId: number, backupName?: string): Promise<BackupRecord> {
  const res = await api.post<BackupRecord>('/backups/create', {
    instance_id: instanceId,
    backup_name: backupName,
  })
  return res.data
}

export async function verifyRestore(backupId: number): Promise<RestoreVerifyResponse> {
  const res = await api.post<RestoreVerifyResponse>(`/backups/${backupId}/verify-restore`)
  return res.data
}

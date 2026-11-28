import { useState, useEffect } from 'react'
import {
  listBackups,
  createBackup,
  verifyRestore,
  type BackupRecord,
} from '../services/backupService'
import { listInstances, type DatabaseInstance } from '../services/monitoringService'
import {
  HardDrive,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Clock,
  Plus,
  RefreshCw,
  FileArchive,
} from 'lucide-react'

export default function BackupsPage() {
  const [backups, setBackups] = useState<BackupRecord[]>([])
  const [instances, setInstances] = useState<DatabaseInstance[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [creating, setCreating] = useState<boolean>(false)
  const [verifyingId, setVerifyingId] = useState<number | null>(null)
  const [showModal, setShowModal] = useState<boolean>(false)
  const [selectedInstanceId, setSelectedInstanceId] = useState<number | null>(null)
  const [customName, setCustomName] = useState<string>('')
  const [notice, setNotice] = useState<string | null>(null)

  const loadData = async () => {
    setLoading(true)
    try {
      const [backupsData, instData] = await Promise.all([listBackups(), listInstances()])
      setBackups(backupsData)
      // Filter instances to lab instances (for safety)
      const labInsts = instData.filter((i) => !i.db_name.toLowerCase().includes('app'))
      setInstances(labInsts)
      if (labInsts.length > 0 && !selectedInstanceId) {
        setSelectedInstanceId(labInsts[0].id)
      }
    } catch {
      // empty state
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedInstanceId) return
    setCreating(true)
    setNotice(null)
    try {
      const res = await createBackup(selectedInstanceId, customName || undefined)
      setNotice(`Backup '${res.backup_name}' created successfully.`)
      setShowModal(false)
      setCustomName('')
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to trigger backup.')
    } finally {
      setCreating(false)
    }
  }

  const handleVerify = async (backupId: number) => {
    setVerifyingId(backupId)
    setNotice(null)
    try {
      const res = await verifyRestore(backupId)
      setNotice(res.message)
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Verification failed.')
    } finally {
      setVerifyingId(null)
    }
  }

  const formatBytes = (bytes: number | null) => {
    if (!bytes) return '—'
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <HardDrive className="h-7 w-7 text-emerald-400" />
            Backup & Recovery Verification
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Safe PostgreSQL pg_dump orchestration, artifact validation, and isolated restore testing.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowModal(true)}
            disabled={instances.length === 0}
            className="flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm"
          >
            <Plus className="h-4 w-4" />
            Create Lab Backup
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

      {notice && (
        <div className="bg-emerald-950/40 border border-emerald-800 rounded-xl p-3 text-emerald-200 text-xs flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
          {notice}
        </div>
      )}

      {/* Safety & Educational Card */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-2 text-emerald-400 font-semibold text-sm">
          <ShieldCheck className="h-5 w-5" />
          DB AMS Recovery Principle: "A backup does not exist until a restore is proven"
        </div>
        <p className="text-xs text-slate-300 leading-relaxed">
          In production database application maintenance, backups are never marked valid simply because a file is saved on disk.
          DBGuardian invokes <code className="text-emerald-300 font-mono">pg_dump</code> with safe argument arrays, validates the custom format magic bytes (<code className="text-emerald-300 font-mono">PGDMP</code>), and tests restore into a separate, disposable sandbox database (<code className="text-emerald-300 font-mono">dbguardian_restore_test</code>) without overwriting application or production databases.
        </p>
      </div>

      {/* Backups Table */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-slate-700 bg-slate-850 flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <FileArchive className="h-5 w-5 text-emerald-400" />
            Backup Inventory & Recovery Tests
          </h2>
          <span className="text-xs text-slate-400">Total Backups: {backups.length}</span>
        </div>

        <div className="overflow-x-auto">
          {backups.length === 0 ? (
            <div className="text-center py-12 text-slate-500 text-sm">
              No backups recorded yet. Click "Create Lab Backup" to generate your first snapshot.
            </div>
          ) : (
            <table className="w-full text-left text-sm border-collapse">
              <thead>
                <tr className="bg-slate-900/80 border-b border-slate-700 text-xs text-slate-400 uppercase">
                  <th className="px-6 py-3">Backup Archive</th>
                  <th className="px-6 py-3">Size</th>
                  <th className="px-6 py-3">Dump Status</th>
                  <th className="px-6 py-3">Restore Verification</th>
                  <th className="px-6 py-3">Created At</th>
                  <th className="px-6 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-700/50">
                {backups.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-700/30">
                    <td className="px-6 py-4">
                      <div className="font-semibold text-white font-mono text-xs">{b.backup_name}</div>
                      <div className="text-[11px] text-slate-500 font-mono mt-0.5 truncate max-w-sm">
                        {b.file_path}
                      </div>
                    </td>

                    <td className="px-6 py-4 text-xs font-mono text-slate-300">
                      {formatBytes(b.file_size_bytes)}
                    </td>

                    <td className="px-6 py-4 text-xs">
                      {b.status === 'completed' ? (
                        <span className="bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 px-2.5 py-0.5 rounded font-semibold uppercase">
                          Completed
                        </span>
                      ) : b.status === 'in_progress' ? (
                        <span className="bg-amber-500/20 text-amber-400 border border-amber-500/30 px-2.5 py-0.5 rounded font-semibold uppercase flex items-center gap-1 w-max">
                          <Clock className="h-3.5 w-3.5 animate-spin" /> In Progress
                        </span>
                      ) : (
                        <span className="bg-rose-500/20 text-rose-400 border border-rose-500/30 px-2.5 py-0.5 rounded font-semibold uppercase">
                          Failed
                        </span>
                      )}
                    </td>

                    <td className="px-6 py-4 text-xs">
                      {b.verification_status === 'verified' ? (
                        <div>
                          <span className="bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2.5 py-0.5 rounded font-semibold inline-flex items-center gap-1">
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                            Verified Restorable
                          </span>
                          {b.verification_details && (
                            <p className="text-[11px] text-slate-400 mt-1 line-clamp-1">
                              {b.verification_details}
                            </p>
                          )}
                        </div>
                      ) : b.verification_status === 'failed' ? (
                        <div>
                          <span className="bg-rose-500/20 text-rose-300 border border-rose-500/30 px-2.5 py-0.5 rounded font-semibold inline-flex items-center gap-1">
                            <XCircle className="h-3.5 w-3.5 text-rose-400" />
                            Verification Failed
                          </span>
                          {b.verification_details && (
                            <p className="text-[11px] text-rose-300 mt-1">
                              {b.verification_details}
                            </p>
                          )}
                        </div>
                      ) : (
                        <span className="text-amber-400 text-xs flex items-center gap-1">
                          <AlertTriangle className="h-3.5 w-3.5" />
                          Pending Verification
                        </span>
                      )}
                    </td>

                    <td className="px-6 py-4 text-xs text-slate-500">
                      {new Date(b.started_at).toLocaleString()}
                    </td>

                    <td className="px-6 py-4 text-right">
                      {b.status === 'completed' && (
                        <button
                          onClick={() => handleVerify(b.id)}
                          disabled={verifyingId === b.id}
                          className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-emerald-300 border border-slate-600 rounded text-xs font-semibold inline-flex items-center gap-1.5 transition-colors"
                        >
                          <ShieldCheck className={`h-3.5 w-3.5 ${verifyingId === b.id ? 'animate-spin' : ''}`} />
                          {verifyingId === b.id ? 'Testing...' : 'Verify Restore'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 w-full max-w-lg space-y-4 shadow-xl">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <HardDrive className="h-5 w-5 text-emerald-400" />
              Trigger Disposable Lab Database Backup
            </h2>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                  Target Lab Instance
                </label>
                <select
                  value={selectedInstanceId || ''}
                  onChange={(e) => setSelectedInstanceId(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none"
                >
                  {instances.map((i) => (
                    <option key={i.id} value={i.id}>
                      {i.name} ({i.host}:{i.port}/{i.db_name})
                    </option>
                  ))}
                </select>
                <p className="text-[11px] text-slate-500 mt-1">
                  Application databases are excluded for safety.
                </p>
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-300 uppercase block mb-1">
                  Backup Label (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. pre_migration_lab_snapshot"
                  value={customName}
                  onChange={(e) => setCustomName(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white font-mono focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-200 rounded-lg text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !selectedInstanceId}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-sm font-semibold flex items-center gap-2"
                >
                  {creating && <Clock className="h-4 w-4 animate-spin" />}
                  Execute pg_dump
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

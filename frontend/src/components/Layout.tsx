import { Outlet, NavLink } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import {
  LayoutDashboard,
  Terminal,
  Gauge,
  AlertTriangle,
  CalendarClock,
  HardDrive,
  LogOut,
  Shield,
} from 'lucide-react'

const navItems = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/workbench', icon: Terminal, label: 'SQL Workbench' },
  { to: '/performance', icon: Gauge, label: 'Performance Analyzer' },
  { to: '/incidents', icon: AlertTriangle, label: 'Incidents & Logs' },
  { to: '/jobs', icon: CalendarClock, label: 'Scheduled Jobs' },
  { to: '/backups', icon: HardDrive, label: 'Backup & Recovery' },
]

export default function Layout() {
  const { username, logout } = useAuth()

  return (
    <div className="flex h-screen bg-slate-900 text-slate-100">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-800 border-r border-slate-700 flex flex-col">
        <div className="p-6 border-b border-slate-700">
          <div className="flex items-center gap-3">
            <Shield className="h-8 w-8 text-blue-400" />
            <div>
              <h1 className="text-lg font-bold text-white">DBGuardian</h1>
              <p className="text-xs text-slate-400">DB Monitoring System</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-4 space-y-1">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:bg-slate-700 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-700">
          <div className="flex items-center justify-between">
            <span className="text-sm text-slate-400">{username}</span>
            <button
              onClick={logout}
              className="p-2 rounded hover:bg-slate-700 text-slate-400 hover:text-red-400 transition-colors"
              title="Logout"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto">
        <Outlet />
      </main>
    </div>
  )
}

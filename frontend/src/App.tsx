import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './features/auth/AuthContext'
import ProtectedRoute from './features/auth/ProtectedRoute'
import Layout from './components/Layout'
import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import WorkbenchPage from './pages/WorkbenchPage'
import PerformancePage from './pages/PerformancePage'
import IncidentsPage from './pages/IncidentsPage'
import JobsPage from './pages/JobsPage'
import BackupsPage from './pages/BackupsPage'

function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="workbench" element={<WorkbenchPage />} />
          <Route path="performance" element={<PerformancePage />} />
          <Route path="incidents" element={<IncidentsPage />} />
          <Route path="jobs" element={<JobsPage />} />
          <Route path="backups" element={<BackupsPage />} />
        </Route>
      </Routes>
    </AuthProvider>
  )
}

export default App


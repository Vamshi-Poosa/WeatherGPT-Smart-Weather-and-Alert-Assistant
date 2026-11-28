import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { LoaderCircle } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import AppLayout from '../layout/AppLayout'
import HomePage from '../../pages/HomePage'
import LoginPage from '../../pages/LoginPage'
import RegisterPage from '../../pages/RegisterPage'
import ForgotPasswordPage from '../../pages/ForgotPasswordPage'
import Dashboard from '../../pages/Dashboard'
import NavigationPage from '../../pages/NavigationPage'
import WeatherPage from '../../pages/WeatherPage'
import AlertsPage from '../../pages/AlertsPage'
import SavedLocationsPage from '../../pages/SavedLocationsPage'
import SettingsPage from '../../pages/SettingsPage'

function AuthLoadingScreen() {
  return (
    <div className="auth-loading-screen" role="status" aria-live="polite">
      <LoaderCircle className="spin" size={24} />
      <span>Verifying your WeatherGPT session...</span>
    </div>
  )
}

function ProtectedServices() {
  const { isAuthenticated, isAuthLoading } = useAuth()
  const location = useLocation()

  if (isAuthLoading) return <AuthLoadingScreen />
  return isAuthenticated ? (
    <AppLayout />
  ) : (
    <Navigate to="/login" replace state={{ from: location.pathname }} />
  )
}

function PublicOnly({ children }) {
  const { isAuthenticated, isAuthLoading } = useAuth()
  if (isAuthLoading) return <AuthLoadingScreen />
  return isAuthenticated ? <Navigate to="/app" replace /> : children
}

export default function AppRouter() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/login" element={<PublicOnly><LoginPage /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><RegisterPage /></PublicOnly>} />
      <Route path="/forgot-password" element={<PublicOnly><ForgotPasswordPage /></PublicOnly>} />
      <Route path="/app" element={<ProtectedServices />}>
        <Route index element={<Dashboard />} />
        <Route path="navigation" element={<NavigationPage />} />
        <Route path="weather" element={<WeatherPage />} />
        <Route path="alerts" element={<AlertsPage />} />
        <Route path="saved" element={<SavedLocationsPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

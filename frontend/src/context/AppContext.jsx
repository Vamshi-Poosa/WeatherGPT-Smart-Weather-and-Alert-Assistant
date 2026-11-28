import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { checkBackendHealth } from '../services/healthService'

const AppContext = createContext(null)
const THEME_KEY = 'weathergpt_theme'

export function AppProvider({ children }) {
  const [sidebarExpanded, setSidebarExpanded] = useState(true)
  const [theme, setThemeState] = useState(() => {
    try {
      return localStorage.getItem(THEME_KEY) === 'light' ? 'light' : 'dark'
    } catch {
      return 'dark'
    }
  })
  const [backendStatus, setBackendStatus] = useState({
    state: 'checking',
    data: null,
    error: null,
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    try {
      localStorage.setItem(THEME_KEY, theme)
    } catch {
      // ignore storage quota errors
    }
  }, [theme])

  function setTheme(nextTheme) {
    setThemeState(nextTheme === 'light' ? 'light' : 'dark')
  }

  useEffect(() => {
    let active = true

    async function checkHealth() {
      try {
        const result = await checkBackendHealth()
        if (active) {
          setBackendStatus({ state: 'connected', data: result.data, error: null })
        }
      } catch (error) {
        if (active) {
          setBackendStatus({ state: 'offline', data: null, error })
        }
      }
    }

    checkHealth()
    return () => {
      active = false
    }
  }, [])

  const value = useMemo(() => ({
    sidebarExpanded,
    setSidebarExpanded,
    theme,
    setTheme,
    backendStatus,
  }), [sidebarExpanded, theme, backendStatus])

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useApp() {
  const context = useContext(AppContext)
  if (!context) {
    throw new Error('useApp must be used within AppProvider')
  }
  return context
}

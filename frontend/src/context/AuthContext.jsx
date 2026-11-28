import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useApp } from './AppContext'
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
  resendRegistrationOtp,
  verifyRegistrationOtp,
} from '../services/authService'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const { setTheme } = useApp()
  const [user, setUser] = useState(null)
  const [isAuthLoading, setIsAuthLoading] = useState(true)

  const syncUserState = useCallback(
    (nextUser) => {
      setUser(nextUser)
      if (nextUser?.theme) {
        setTheme(nextUser.theme)
      }
    },
    [setTheme],
  )

  const refreshUser = useCallback(async () => {
    setIsAuthLoading(true)
    try {
      const result = await fetchCurrentUser()
      syncUserState(result.data?.user || null)
    } catch {
      setUser(null)
    } finally {
      setIsAuthLoading(false)
    }
  }, [syncUserState])

  useEffect(() => {
    refreshUser()
  }, [refreshUser])

  useEffect(() => {
    function handleUnauthorized() {
      setUser(null)
      setIsAuthLoading(false)
    }
    window.addEventListener('weathergpt:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('weathergpt:unauthorized', handleUnauthorized)
  }, [])

  const login = useCallback(
    async ({ email, password }) => {
      const result = await loginUser({ email, password })
      syncUserState(result.data?.user || null)
      return result.data
    },
    [syncUserState],
  )

  const register = useCallback(async ({ name, email, password }) => {
    const result = await registerUser({ name, email, password })
    return result.data
  }, [])

  const verifyOtp = useCallback(
    async ({ email, code }) => {
      const result = await verifyRegistrationOtp({ email, code })
      syncUserState(result.data?.user || null)
      return result.data
    },
    [syncUserState],
  )

  const resendOtp = useCallback(async ({ email }) => {
    const result = await resendRegistrationOtp({ email })
    return result.data
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutUser()
    } catch {
      // Clear local auth state even if session already expired
    } finally {
      setUser(null)
    }
  }, [])

  const value = useMemo(
    () => ({
      user,
      setUser: syncUserState,
      isAuthenticated: Boolean(user),
      isAuthLoading,
      isAuthConfigured: true,
      login,
      register,
      verifyOtp,
      resendOtp,
      logout,
      refreshUser,
    }),
    [user, syncUserState, isAuthLoading, login, register, verifyOtp, resendOtp, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return context
}

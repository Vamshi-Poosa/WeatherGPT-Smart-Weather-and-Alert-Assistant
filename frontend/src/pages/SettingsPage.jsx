import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Brain,
  KeyRound,
  LoaderCircle,
  Moon,
  RotateCcw,
  Save,
  Shield,
  Sun,
  Trash2,
  UserCog,
  UserX,
} from 'lucide-react'
import { useApp } from '../context/AppContext'
import { useAuth } from '../context/AuthContext'
import { useChat } from '../context/ChatContext'
import {
  changePasswordSettings,
  deleteAccountSettings,
  deleteAllChatsSettings,
  fetchSettings,
  resetPermissionsSettings,
  updateAppearanceSettings,
  updateMemorySettings,
  updateProfileSettings,
} from '../services/settingsService'

const defaultPermissions = {
  allow_geolocation: false,
  allow_email_alerts: true,
  allow_chat_memory: true,
  allow_traffic_layer: true,
}

export default function SettingsPage() {
  const { theme, setTheme } = useApp()
  const { setUser, logout } = useAuth()
  const { clearMessages } = useChat()
  const navigate = useNavigate()

  const [isLoading, setIsLoading] = useState(true)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmNewPassword, setConfirmNewPassword] = useState('')
  const [customMemory, setCustomMemory] = useState('')
  const [permissions, setPermissions] = useState(defaultPermissions)
  const [memoryMeta, setMemoryMeta] = useState(null)

  const [deletePassword, setDeletePassword] = useState('')
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false)
  const [busySection, setBusySection] = useState('')
  const [feedback, setFeedback] = useState({ type: '', message: '' })

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const result = await fetchSettings()
        if (!active) return
        const data = result.data || {}
        setName(data.profile?.name || '')
        setEmail(data.profile?.email || '')
        setCustomMemory(data.custom_memory || '')
        setPermissions({ ...defaultPermissions, ...(data.permissions || {}) })
        setMemoryMeta(data.memory_file_metadata || null)
        if (data.theme) setTheme(data.theme)
      } catch (err) {
        if (active) {
          setFeedback({ type: 'error', message: err?.message || 'Unable to load settings.' })
        }
      } finally {
        if (active) setIsLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [setTheme])

  async function handleProfileSave(event) {
    event.preventDefault()
    setBusySection('profile')
    setFeedback({ type: '', message: '' })
    try {
      const result = await updateProfileSettings({ name: name.trim(), email: email.trim() })
      setUser(result.data?.profile || null)
      setFeedback({ type: 'success', message: 'Profile updated successfully.' })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to update profile.' })
    } finally {
      setBusySection('')
    }
  }

  async function handlePasswordSave(event) {
    event.preventDefault()
    if (newPassword !== confirmNewPassword) {
      setFeedback({ type: 'error', message: 'New passwords do not match.' })
      return
    }
    setBusySection('password')
    setFeedback({ type: '', message: '' })
    try {
      await changePasswordSettings({ currentPassword, newPassword })
      setCurrentPassword('')
      setNewPassword('')
      setConfirmNewPassword('')
      setFeedback({ type: 'success', message: 'Password changed successfully.' })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to change password.' })
    } finally {
      setBusySection('')
    }
  }

  async function handleThemeChange(nextTheme) {
    setTheme(nextTheme)
    setBusySection('appearance')
    setFeedback({ type: '', message: '' })
    try {
      const result = await updateAppearanceSettings(nextTheme)
      if (result.data?.profile) setUser(result.data.profile)
      setFeedback({ type: 'success', message: `Appearance switched to ${nextTheme} mode.` })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to save theme.' })
    } finally {
      setBusySection('')
    }
  }

  async function handleMemorySave(event) {
    event.preventDefault()
    setBusySection('memory')
    setFeedback({ type: '', message: '' })
    try {
      const result = await updateMemorySettings({ customMemory, permissions })
      setMemoryMeta(result.data?.memory_file_metadata || null)
      setFeedback({
        type: 'success',
        message: 'AI memory & preferences saved to database and secure local file.',
      })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to save memory.' })
    } finally {
      setBusySection('')
    }
  }

  async function handleResetPermissions() {
    setBusySection('permissions')
    setFeedback({ type: '', message: '' })
    try {
      const result = await resetPermissionsSettings()
      setPermissions({ ...defaultPermissions, ...(result.data?.permissions || {}) })
      setMemoryMeta(result.data?.memory_file_metadata || null)
      setFeedback({ type: 'success', message: 'Permissions reset to safe defaults.' })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to reset permissions.' })
    } finally {
      setBusySection('')
    }
  }

  async function handleDeleteAllChats() {
    setBusySection('chats')
    setFeedback({ type: '', message: '' })
    try {
      const result = await deleteAllChatsSettings()
      clearMessages()
      setFeedback({
        type: 'success',
        message: `Deleted ${result.data?.deleted_sessions ?? 0} chat session(s) and transcripts.`,
      })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to delete chat history.' })
    } finally {
      setBusySection('')
    }
  }

  async function handleDeleteAccount(event) {
    event.preventDefault()
    setBusySection('deleteAccount')
    setFeedback({ type: '', message: '' })
    try {
      await deleteAccountSettings({ password: deletePassword })
      clearMessages()
      await logout()
      navigate('/', { replace: true })
    } catch (err) {
      setFeedback({ type: 'error', message: err?.message || 'Unable to delete account.' })
      setBusySection('')
    }
  }

  if (isLoading) {
    return (
      <div className="settings-loading" role="status">
        <LoaderCircle className="spin" size={18} />
        <span>Loading settings...</span>
      </div>
    )
  }

  return (
    <div className="settings-page">
      {feedback.message && (
        <p className={feedback.type === 'error' ? 'auth-error' : 'auth-success'} role="status">
          {feedback.message}
        </p>
      )}

      <div className="settings-grid">
        <section className="settings-card">
          <div className="section-heading">
            <UserCog size={18} />
            <div><span>Account</span><strong>Profile details</strong></div>
          </div>
          <form className="settings-form" onSubmit={handleProfileSave}>
            <label>
              Display name
              <input value={name} onChange={(e) => setName(e.target.value)} minLength={2} required />
            </label>
            <label>
              Email address
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </label>
            <button type="submit" className="settings-primary-btn" disabled={busySection === 'profile'}>
              <Save size={14} />
              {busySection === 'profile' ? 'Saving...' : 'Save profile'}
            </button>
          </form>
        </section>

        <section className="settings-card">
          <div className="section-heading">
            <KeyRound size={18} />
            <div><span>Security</span><strong>Change password</strong></div>
          </div>
          <form className="settings-form" onSubmit={handlePasswordSave}>
            <label>
              Current password
              <input
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
              />
            </label>
            <label>
              New password
              <input
                type="password"
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
              />
            </label>
            <label>
              Confirm new password
              <input
                type="password"
                minLength={8}
                value={confirmNewPassword}
                onChange={(e) => setConfirmNewPassword(e.target.value)}
                required
              />
            </label>
            <button type="submit" className="settings-primary-btn" disabled={busySection === 'password'}>
              <KeyRound size={14} />
              {busySection === 'password' ? 'Updating...' : 'Update password'}
            </button>
          </form>
        </section>

        <section className="settings-card">
          <div className="section-heading">
            {theme === 'light' ? <Sun size={18} /> : <Moon size={18} />}
            <div><span>Appearance</span><strong>Theme preference</strong></div>
          </div>
          <p className="settings-help">Choose how WeatherGPT looks across workspace panels and cards.</p>
          <div className="theme-toggle-row">
            <button
              type="button"
              className={`theme-choice ${theme === 'dark' ? 'active' : ''}`}
              onClick={() => handleThemeChange('dark')}
              disabled={busySection === 'appearance'}
            >
              <Moon size={15} />
              Dark mode
            </button>
            <button
              type="button"
              className={`theme-choice ${theme === 'light' ? 'active' : ''}`}
              onClick={() => handleThemeChange('light')}
              disabled={busySection === 'appearance'}
            >
              <Sun size={15} />
              Light mode
            </button>
          </div>

          <div className="section-heading settings-subheading">
            <Shield size={18} />
            <div><span>Permissions</span><strong>Feature access</strong></div>
          </div>
          <div className="permission-list">
            {[
              ['allow_chat_memory', 'Recall custom AI memory in chat'],
              ['allow_traffic_layer', 'Enable live traffic map layer'],
              ['allow_email_alerts', 'Send alert & account emails'],
              ['allow_geolocation', 'Use browser GPS center'],
            ].map(([key, label]) => (
              <label key={key} className="permission-toggle">
                <input
                  type="checkbox"
                  checked={Boolean(permissions[key])}
                  onChange={(e) =>
                    setPermissions((prev) => ({ ...prev, [key]: e.target.checked }))
                  }
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
          <button
            type="button"
            className="settings-secondary-btn"
            onClick={handleResetPermissions}
            disabled={busySection === 'permissions'}
          >
            <RotateCcw size={14} />
            Reset permissions
          </button>
        </section>

        <section className="settings-card settings-memory-card">
          <div className="section-heading">
            <Brain size={18} />
            <div><span>AI Memory</span><strong>Customize assistant recall</strong></div>
          </div>
          <p className="settings-help">
            Save facts once (home city, usual departure time, vehicle/route preferences) so WeatherGPT
            recalls them from your secure file &amp; database without asking every time.
          </p>
          <form className="settings-form" onSubmit={handleMemorySave}>
            <textarea
              rows={4}
              maxLength={2000}
              value={customMemory}
              onChange={(e) => setCustomMemory(e.target.value)}
              placeholder="Example: Home city is Hyderabad. I usually leave at 8:00 AM and prefer highway routes with low rain risk."
            />
            {memoryMeta && (
              <span className="memory-meta">
                Synced file: {memoryMeta.secure_filename} ({memoryMeta.mime_type}, {memoryMeta.file_size_bytes} B)
              </span>
            )}
            <button type="submit" className="settings-primary-btn" disabled={busySection === 'memory'}>
              <Save size={14} />
              {busySection === 'memory' ? 'Saving memory...' : 'Save AI memory & permissions'}
            </button>
          </form>
        </section>

        <section className="settings-card settings-danger-card">
          <div className="section-heading">
            <Trash2 size={18} />
            <div><span>Data &amp; Privacy</span><strong>Danger zone</strong></div>
          </div>
          <p className="settings-help">
            Clear all saved conversation logs from MySQL &amp; disk, or permanently delete your account.
          </p>
          <div className="danger-actions">
            <button
              type="button"
              className="settings-danger-btn"
              onClick={handleDeleteAllChats}
              disabled={busySection === 'chats'}
            >
              <Trash2 size={14} />
              {busySection === 'chats' ? 'Deleting chats...' : 'Delete all chats'}
            </button>

            {!confirmDeleteOpen ? (
              <button
                type="button"
                className="settings-danger-outline-btn"
                onClick={() => setConfirmDeleteOpen(true)}
              >
                <UserX size={14} />
                Delete account
              </button>
            ) : (
              <form className="settings-form" onSubmit={handleDeleteAccount}>
                <label>
                  Confirm password to delete account
                  <input
                    type="password"
                    value={deletePassword}
                    onChange={(e) => setDeletePassword(e.target.value)}
                    required
                    placeholder="Enter your password"
                  />
                </label>
                <div className="danger-confirm-row">
                  <button
                    type="submit"
                    className="settings-danger-btn"
                    disabled={busySection === 'deleteAccount'}
                  >
                    <UserX size={14} />
                    {busySection === 'deleteAccount' ? 'Deleting...' : 'Confirm delete'}
                  </button>
                  <button
                    type="button"
                    className="settings-secondary-btn"
                    onClick={() => {
                      setConfirmDeleteOpen(false)
                      setDeletePassword('')
                    }}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { Bell, LoaderCircle, Trash2 } from 'lucide-react'
import {
  createAlert,
  deleteAlert,
  getAlertHistory,
  getAlerts,
  updateAlert,
} from '../services/alertService'
import { useMap } from '../context/MapContext'
import { geocodeCity } from '../services/geocodingService'
import LocationAutocomplete from '../components/common/LocationAutocomplete'

const initialForm = {
  name: '',
  city: '',
  alert_type: 'RAIN',
  threshold: '60',
  enabled: true,
}

function thresholdValid(type, threshold) {
  if (type === 'RAIN' || type === 'WEATHER_RISK') return threshold >= 0 && threshold <= 100
  if (type === 'WIND') return threshold >= 0
  if (type === 'TEMPERATURE') return threshold >= -100 && threshold <= 100
  return false
}

export default function AlertsPage() {
  const { mapState } = useMap()
  const [alerts, setAlerts] = useState([])
  const [history, setHistory] = useState([])
  const [form, setForm] = useState(initialForm)
  const [selectedPlace, setSelectedPlace] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')

  async function loadAlerts() {
    setIsLoading(true)
    setError('')
    try {
      const [alertsResult, historyResult] = await Promise.allSettled([
        getAlerts(),
        getAlertHistory(),
      ])
      if (alertsResult.status === 'fulfilled') setAlerts(alertsResult.value.data?.alerts || [])
      if (historyResult.status === 'fulfilled') setHistory(historyResult.value.data?.history || [])
      if (alertsResult.status === 'rejected') {
        setError(alertsResult.reason?.message || 'Unable to load alerts.')
      }
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    loadAlerts()
  }, [])

  function updateField(event) {
    const { name, value, type, checked } = event.target
    setForm((current) => ({
      ...current,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  async function addAlert(event) {
    event.preventDefault()
    const threshold = Number(form.threshold)

    if (!form.name.trim() || !form.city.trim() || !thresholdValid(form.alert_type, threshold)) {
      setError('Enter an alert name, city, and a threshold appropriate for the alert type.')
      return
    }

    setIsLoading(true)
    setError('')
    try {
      const [biasLat, biasLon] = mapState.mapCenter || []
      const target =
        selectedPlace && (selectedPlace.label === form.city || selectedPlace.name === form.city)
          ? selectedPlace
          : form.city
      const location = await geocodeCity(target, { lat: biasLat, lon: biasLon })
      await createAlert({
        name: form.name.trim(),
        latitude: location.latitude,
        longitude: location.longitude,
        alert_type: form.alert_type,
        threshold,
        enabled: form.enabled,
      })
      setForm(initialForm)
      setSelectedPlace(null)
      await loadAlerts()
    } catch (requestError) {
      setError(requestError.message || 'Unable to create alert.')
      setIsLoading(false)
    }
  }

  async function toggleAlert(alert) {
    setIsLoading(true)
    setError('')
    try {
      await updateAlert(alert.alert_id, { enabled: !alert.enabled })
      setAlerts((current) => current.map((item) => (
        item.alert_id === alert.alert_id ? { ...item, enabled: !item.enabled } : item
      )))
    } catch (requestError) {
      setError(requestError.message || 'Unable to update alert.')
    } finally {
      setIsLoading(false)
    }
  }

  async function removeAlert(alertId) {
    setIsLoading(true)
    setError('')
    try {
      await deleteAlert(alertId)
      setAlerts((current) => current.filter((alert) => alert.alert_id !== alertId))
    } catch (requestError) {
      setError(requestError.message || 'Unable to delete alert.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="alerts-layout">
      <section className="alert-form-section">
        <div className="section-heading">
          <Bell size={18} />
          <div><span>Monitoring</span><strong>Create weather alert</strong></div>
        </div>
        <form className="alert-form" onSubmit={addAlert}>
          <input name="name" value={form.name} onChange={updateField} placeholder="Alert name" aria-label="Alert name" />
          <LocationAutocomplete
            name="city"
            value={form.city}
            onChange={(value) => {
              setForm((current) => ({ ...current, city: value }))
              if (!value) setSelectedPlace(null)
            }}
            onSelect={setSelectedPlace}
            placeholder="Location, landmark, or city"
            ariaLabel="Alert location"
            biasLat={mapState.mapCenter?.[0]}
            biasLon={mapState.mapCenter?.[1]}
            allowCurrentLocation
            disabled={isLoading}
          />
          <select name="alert_type" value={form.alert_type} onChange={updateField} aria-label="Alert type">
            <option value="RAIN">Heavy rainfall</option>
            <option value="TEMPERATURE">High temperature</option>
            <option value="WIND">Strong winds</option>
            <option value="WEATHER_RISK">Weather risk</option>
          </select>
          <input name="threshold" value={form.threshold} onChange={updateField} type="number" step="any" placeholder="Threshold" aria-label="Threshold" />
          <label className="alert-enabled">
            <input name="enabled" type="checkbox" checked={form.enabled} onChange={updateField} />
            Enable alert
          </label>
          <button type="submit" disabled={isLoading}>
            {isLoading ? <LoaderCircle className="spin" size={16} /> : <Bell size={16} />}
            Create alert
          </button>
        </form>
        <p className="geocoding-note">City names are resolved automatically before saving the alert.</p>
      </section>

      <section className="alert-list-section">
        {error && <p className="route-error" role="alert">{error}</p>}
        <h3>Configured alerts</h3>
        {alerts.length === 0 && !isLoading && !error && <p className="simple-empty">No alerts configured.</p>}
        {alerts.map((alert) => (
          <article className="alert-card" key={alert.alert_id}>
            <div>
              <strong>{alert.name}</strong>
              <span>{alert.alert_type} / Threshold {alert.threshold}</span>
            </div>
            <span className={`alert-status ${alert.enabled ? 'enabled' : 'disabled'}`}>
              {alert.enabled ? 'Enabled' : 'Disabled'}
            </span>
            <button type="button" onClick={() => toggleAlert(alert)} disabled={isLoading}>
              {alert.enabled ? 'Disable' : 'Enable'}
            </button>
            <button type="button" className="alert-delete" onClick={() => removeAlert(alert.alert_id)} aria-label={`Delete ${alert.name}`}>
              <Trash2 size={15} />
            </button>
          </article>
        ))}
      </section>

      <section className="alert-history-section">
        <h3>Alert history</h3>
        {history.length === 0 && <p className="simple-empty">No alert history.</p>}
        {history.map((item) => (
          <article key={item.history_id}>
            <strong>{item.message}</strong>
            <span>{item.severity}</span>
            <time>{item.triggered_at ? new Date(item.triggered_at).toLocaleString() : 'Timestamp unavailable'}</time>
          </article>
        ))}
      </section>
    </div>
  )
}

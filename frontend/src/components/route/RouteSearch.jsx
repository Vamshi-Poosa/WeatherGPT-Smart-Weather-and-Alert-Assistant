import { useState } from 'react'
import { Navigation, LoaderCircle } from 'lucide-react'
import { useMap } from '../../context/MapContext'
import { geocodeCity } from '../../services/geocodingService'
import LocationAutocomplete from '../common/LocationAutocomplete'
import {
  DatePickerDropdown,
  TimePickerDropdown,
  formatLocalDateKey,
} from '../common/DateTimePickers'

const initialForm = {
  sourceName: '',
  destinationName: '',
  departureDate: '',
  departureTime: '',
  alternatives: true,
}

function pad2(num) {
  return String(num).padStart(2, '0')
}

function buildOptionalTimestamp(dateStr, timeStr) {
  const hasDate = Boolean(dateStr && dateStr.trim())
  const hasTime = Boolean(timeStr && timeStr.trim())
  if (!hasDate && !hasTime) {
    return { departureTime: null, usingCurrentTime: true }
  }

  const now = new Date()
  const resolvedDate = hasDate ? dateStr.trim() : formatLocalDateKey(now)
  const resolvedTime = hasTime
    ? timeStr.trim()
    : `${pad2(now.getHours())}:${pad2(now.getMinutes())}`

  const departure = new Date(`${resolvedDate}T${resolvedTime}:00`)
  if (Number.isNaN(departure.getTime())) {
    return { departureTime: null, invalid: true }
  }
  return {
    departureTime: departure.toISOString(),
    usingCurrentTime: false,
  }
}

export default function RouteSearch({ onSearch, isLoading }) {
  const { mapState } = useMap()
  const [form, setForm] = useState(initialForm)
  const [selectedSource, setSelectedSource] = useState(null)
  const [selectedDestination, setSelectedDestination] = useState(null)
  const [error, setError] = useState('')
  const [isResolving, setIsResolving] = useState(false)

  function updateField(event) {
    const { name, value, type, checked } = event.target
    setForm((current) => ({
      ...current,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  async function submit(event) {
    event.preventDefault()
    setError('')

    if (!form.sourceName.trim() || !form.destinationName.trim()) {
      setError('Enter a source and destination location.')
      return
    }

    const { departureTime, usingCurrentTime, invalid } = buildOptionalTimestamp(
      form.departureDate,
      form.departureTime,
    )
    if (invalid) {
      setError('Choose a valid departure date and time.')
      return
    }

    setIsResolving(true)
    try {
      const [biasLat, biasLon] = mapState.mapCenter || []
      const srcInput =
        selectedSource && (selectedSource.label === form.sourceName || selectedSource.name === form.sourceName)
          ? selectedSource
          : form.sourceName
      const dstInput =
        selectedDestination && (selectedDestination.label === form.destinationName || selectedDestination.name === form.destinationName)
          ? selectedDestination
          : form.destinationName

      const [source, destination] = await Promise.all([
        geocodeCity(srcInput, { lat: biasLat, lon: biasLon }),
        geocodeCity(dstInput, { lat: biasLat, lon: biasLon }),
      ])
      onSearch({
        source,
        destination,
        ...(departureTime ? { departure_time: departureTime } : {}),
        usingCurrentTime,
        alternatives: form.alternatives,
      })
    } catch (geocodingError) {
      setError(geocodingError.message || 'Unable to find one of those locations.')
    } finally {
      setIsResolving(false)
    }
  }

  const busy = isLoading || isResolving

  return (
    <form className="route-search" onSubmit={submit}>
      <div className="route-search-heading">
        <Navigation size={18} />
        <div>
          <span>Route planner</span>
          <strong>Plan a journey</strong>
        </div>
      </div>

      <div className="route-fields">
        <fieldset>
          <legend>Source</legend>
          <LocationAutocomplete
            name="sourceName"
            value={form.sourceName}
            onChange={(value) => {
              setForm((current) => ({ ...current, sourceName: value }))
              if (!value) setSelectedSource(null)
            }}
            onSelect={setSelectedSource}
            placeholder="Start address, landmark, or city"
            ariaLabel="Source location"
            biasLat={mapState.mapCenter?.[0]}
            biasLon={mapState.mapCenter?.[1]}
            allowCurrentLocation
            disabled={busy}
          />
        </fieldset>
        <fieldset>
          <legend>Destination</legend>
          <LocationAutocomplete
            name="destinationName"
            value={form.destinationName}
            onChange={(value) => {
              setForm((current) => ({ ...current, destinationName: value }))
              if (!value) setSelectedDestination(null)
            }}
            onSelect={setSelectedDestination}
            placeholder="Destination address, landmark, or city"
            ariaLabel="Destination location"
            biasLat={mapState.mapCenter?.[0]}
            biasLon={mapState.mapCenter?.[1]}
            disabled={busy}
          />
        </fieldset>
        <fieldset className="departure-fields">
          <legend>Departure (optional)</legend>
          <DatePickerDropdown
            value={form.departureDate}
            onChange={(nextDate) => setForm((current) => ({ ...current, departureDate: nextDate }))}
            disabled={busy}
          />
          <TimePickerDropdown
            value={form.departureTime}
            onChange={(nextTime) => setForm((current) => ({ ...current, departureTime: nextTime }))}
            disabled={busy}
          />
        </fieldset>
      </div>

      <p className="geocoding-note">Date and time are optional — leave blank to use current live data, or pick from the calendar and clock.</p>
      <label className="route-alternatives">
        <input name="alternatives" type="checkbox" checked={form.alternatives} onChange={updateField} />
        Include alternative routes
      </label>

      {error && <p className="route-error" role="alert">{error}</p>}
      <button className="route-submit" type="submit" disabled={busy}>
        {busy ? <LoaderCircle className="spin" size={16} /> : <Navigation size={16} />}
        {isResolving ? 'Finding locations...' : isLoading ? 'Generating route...' : 'Generate route'}
      </button>
    </form>
  )
}

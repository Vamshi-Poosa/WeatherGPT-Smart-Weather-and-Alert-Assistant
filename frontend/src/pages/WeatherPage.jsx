import { useState } from 'react'
import { Search, LoaderCircle } from 'lucide-react'
import CurrentWeather from '../components/weather/CurrentWeather'
import WeatherForecast from '../components/weather/WeatherForecast'
import WeatherCharts from '../components/weather/WeatherCharts'
import LocationAutocomplete from '../components/common/LocationAutocomplete'
import {
  DatePickerDropdown,
  TimePickerDropdown,
  formatLocalDateKey,
} from '../components/common/DateTimePickers'
import {
  getCurrentWeather,
  getWeatherForecast,
  getHourlyWeather,
} from '../services/weatherService'
import { useMap } from '../context/MapContext'
import { geocodeCity } from '../services/geocodingService'

function pad2(num) {
  return String(num).padStart(2, '0')
}

function buildTargetDateTime(dateStr, timeStr) {
  const hasDate = Boolean(dateStr && dateStr.trim())
  const hasTime = Boolean(timeStr && timeStr.trim())
  if (!hasDate && !hasTime) return null
  const now = new Date()
  const resolvedDate = hasDate ? dateStr.trim() : formatLocalDateKey(now)
  const resolvedTime = hasTime
    ? timeStr.trim()
    : `${pad2(now.getHours())}:${pad2(now.getMinutes())}`
  const dt = new Date(`${resolvedDate}T${resolvedTime}:00`)
  return Number.isNaN(dt.getTime()) ? null : dt
}

function pickNearestHourlyRow(rows, targetDt) {
  if (!Array.isArray(rows) || !rows.length || !targetDt) return null
  const targetMs = targetDt.getTime()
  let best = null
  let bestDiff = Infinity
  for (const row of rows) {
    const ms = row?.time ? Date.parse(row.time) : NaN
    if (!Number.isFinite(ms)) continue
    const diff = Math.abs(ms - targetMs)
    if (diff < bestDiff) {
      bestDiff = diff
      best = row
    }
  }
  return best
}

export default function WeatherPage() {
  const { mapState, setMapState } = useMap()
  const [city, setCity] = useState(mapState.selectedLocation?.label || '')
  const [selectedPlace, setSelectedPlace] = useState(null)
  const [targetDate, setTargetDate] = useState('')
  const [targetTime, setTargetTime] = useState('')
  const [current, setCurrent] = useState(null)
  const [forecast, setForecast] = useState([])
  const [hourly, setHourly] = useState([])
  const [timeNotice, setTimeNotice] = useState('')
  const [targetMatchLabel, setTargetMatchLabel] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')

  async function fetchWeatherForLocation(location, nextDate = targetDate, nextTime = targetTime) {
    const { latitude: lat, longitude: lon } = location
    setIsLoading(true)
    setError('')
    setCurrent(null)
    setForecast([])
    setHourly([])
    setTimeNotice('')
    setTargetMatchLabel('')

    const targetDt = buildTargetDateTime(nextDate, nextTime)
    let hoursToFetch = 24
    if (targetDt) {
      const diffHours = Math.ceil((targetDt.getTime() - Date.now()) / 3600000)
      hoursToFetch = Math.max(24, Math.min(384, diffHours + 6))
    }

    const results = await Promise.allSettled([
      getCurrentWeather(lat, lon),
      getWeatherForecast(lat, lon, 7),
      getHourlyWeather(lat, lon, hoursToFetch),
    ])

    const [currentResult, forecastResult, hourlyResult] = results
    const currentData = currentResult.status === 'fulfilled' ? currentResult.value.data : null
    const hourlyRows = hourlyResult.status === 'fulfilled' ? hourlyResult.value.data?.hourly || [] : []

    if (forecastResult.status === 'fulfilled') {
      setForecast(forecastResult.value.data?.forecast || [])
    }
    setHourly(hourlyRows.slice(0, 24))

    if (targetDt) {
      const matched = pickNearestHourlyRow(hourlyRows, targetDt)
      if (matched) {
        const matchedDate = matched.time ? new Date(matched.time).toLocaleString() : targetDt.toLocaleString()
        setTargetMatchLabel(`Showing forecast for ${matchedDate}`)
        setCurrent({
          ...(currentData || {}),
          location: currentData?.location || {
            name: location.label || location.name || `${lat.toFixed(4)}, ${lon.toFixed(4)}`,
            latitude: lat,
            longitude: lon,
          },
          temperature_c: matched.temperature_c ?? currentData?.temperature_c,
          wind_speed_kmh: matched.wind_speed_kmh ?? currentData?.wind_speed_kmh,
          condition: matched.condition ?? currentData?.condition,
          precipitation_probability: matched.precipitation_probability,
        })
      } else {
        setCurrent(currentData)
        setTimeNotice('Showing current data, enter date and time for exact details')
      }
    } else {
      setCurrent(currentData)
      setTimeNotice('Showing current data, enter date and time for exact details')
    }

    const failures = results.filter((result) => result.status === 'rejected')
    if (failures.length === results.length) {
      setError(failures[0].reason?.message || 'Weather information is unavailable.')
      setTimeNotice('')
    } else if (failures.length) {
      setError('Some weather data is unavailable; showing only successful responses.')
    }

    setMapState((state) => ({
      ...state,
      selectedLocation: {
        latitude: lat,
        longitude: lon,
        label:
          location.label ||
          location.name ||
          currentData?.location?.name ||
          'Selected location',
      },
      mapCenter: [lat, lon],
      zoom: 14,
    }))
    setIsLoading(false)
  }

  async function loadWeather(event) {
    event?.preventDefault()
    if (!city.trim()) {
      setError('Enter a location, address, landmark, or city.')
      return
    }

    setIsLoading(true)
    setError('')

    let location
    try {
      const target =
        selectedPlace && (selectedPlace.label === city || selectedPlace.name === city)
          ? selectedPlace
          : city
      const [biasLat, biasLon] = mapState.mapCenter || []
      location = await geocodeCity(target, { lat: biasLat, lon: biasLon })
    } catch (geocodingError) {
      setError(geocodingError.message || 'Unable to find that location.')
      setIsLoading(false)
      return
    }

    await fetchWeatherForLocation(location)
  }

  return (
    <div className="weather-dashboard">
      <form className="weather-search" onSubmit={loadWeather}>
        <LocationAutocomplete
          value={city}
          onChange={(nextValue) => {
            setCity(nextValue)
            if (!nextValue) setSelectedPlace(null)
          }}
          onSelect={(place) => {
            setSelectedPlace(place)
            if (place) {
              fetchWeatherForLocation(place)
            }
          }}
          placeholder="Search exact place, address, or city"
          ariaLabel="Location"
          biasLat={mapState.mapCenter?.[0]}
          biasLon={mapState.mapCenter?.[1]}
          allowCurrentLocation
          disabled={isLoading}
        />
        <button type="submit" disabled={isLoading}>
          {isLoading ? <LoaderCircle className="spin" size={16} /> : <Search size={16} />}
          {isLoading ? 'Loading' : 'Load weather'}
        </button>
        <div className="weather-datetime-row">
          <DatePickerDropdown
            value={targetDate}
            onChange={(nextDate) => {
              setTargetDate(nextDate)
              if (selectedPlace) fetchWeatherForLocation(selectedPlace, nextDate, targetTime)
            }}
            disabled={isLoading}
          />
          <TimePickerDropdown
            value={targetTime}
            onChange={(nextTime) => {
              setTargetTime(nextTime)
              if (selectedPlace) fetchWeatherForLocation(selectedPlace, targetDate, nextTime)
            }}
            disabled={isLoading}
          />
        </div>
      </form>
      <p className="geocoding-note">Date &amp; time are optional — pick from the calendar and clock for a specific forecast hour, or leave blank for live conditions.</p>
      {timeNotice && <p className="current-data-notice" role="status">{timeNotice}</p>}
      {targetMatchLabel && <p className="exact-time-badge" role="status">{targetMatchLabel}</p>}
      {error && <p className="route-error" role="alert">{error}</p>}
      <CurrentWeather weather={current} />
      <WeatherForecast forecast={forecast} />
      <WeatherCharts hourly={hourly} />
      {!current && !forecast.length && !hourly.length && !isLoading && !error && (
        <div className="simple-page-state">
          <h2>Weather</h2>
          <p>Enter any place, address, landmark, or city to load current weather or a date/time forecast.</p>
        </div>
      )}
    </div>
  )
}

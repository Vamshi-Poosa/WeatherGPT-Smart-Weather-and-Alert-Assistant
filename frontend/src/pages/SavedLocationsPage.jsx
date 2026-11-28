import { useEffect, useState } from 'react'
import { Bookmark, MapPin, Plus, Trash2, LoaderCircle } from 'lucide-react'
import { deleteLocation, getLocations, saveLocation } from '../services/locationService'
import { useMap } from '../context/MapContext'
import { geocodeCity } from '../services/geocodingService'
import LocationAutocomplete from '../components/common/LocationAutocomplete'

export default function SavedLocationsPage() {
  const { mapState, setMapState } = useMap()
  const [locations, setLocations] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({ name: '', city: '' })
  const [selectedPlace, setSelectedPlace] = useState(null)

  async function loadLocations() {
    setIsLoading(true)
    setError('')
    try {
      const result = await getLocations()
      setLocations(result.data?.locations || [])
    } catch (requestError) {
      setError(requestError.message || 'Unable to load saved locations.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    loadLocations()
  }, [])

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function addLocation(event) {
    event.preventDefault()
    if (!form.name.trim() || !form.city.trim()) {
      setError('Enter a saved location name and city.')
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
      await saveLocation({
        name: form.name.trim(),
        latitude: location.latitude,
        longitude: location.longitude,
      })
      setForm({ name: '', city: '' })
      setSelectedPlace(null)
      await loadLocations()
    } catch (requestError) {
      setError(requestError.message || 'Unable to save location.')
      setIsLoading(false)
    }
  }

  async function removeLocation(locationId) {
    setIsLoading(true)
    setError('')
    try {
      await deleteLocation(locationId)
      setLocations((current) => current.filter((location) => location.location_id !== locationId))
    } catch (requestError) {
      setError(requestError.message || 'Unable to delete location.')
    } finally {
      setIsLoading(false)
    }
  }

  function selectLocation(location) {
    setMapState((state) => ({
      ...state,
      selectedLocation: {
        latitude: location.latitude,
        longitude: location.longitude,
        label: location.name,
      },
      mapCenter: [location.latitude, location.longitude],
      zoom: 12,
    }))
  }

  return (
    <div className="saved-locations-layout">
      <section className="saved-location-form">
        <div className="section-heading">
          <Bookmark size={18} />
          <div><span>Persistence</span><strong>Saved locations</strong></div>
        </div>
        <form onSubmit={addLocation}>
          <input name="name" value={form.name} onChange={updateField} placeholder="Saved location name (e.g. Office)" aria-label="Saved location name" />
          <LocationAutocomplete
            name="city"
            value={form.city}
            onChange={(value) => {
              setForm((current) => ({ ...current, city: value }))
              if (!value) setSelectedPlace(null)
            }}
            onSelect={(place) => {
              setSelectedPlace(place)
              if (place) {
                setForm((current) => ({
                  ...current,
                  name: current.name.trim() ? current.name : place.name,
                }))
              }
            }}
            placeholder="Search address, landmark, or city"
            ariaLabel="Location"
            biasLat={mapState.mapCenter?.[0]}
            biasLon={mapState.mapCenter?.[1]}
            allowCurrentLocation
            disabled={isLoading}
          />
          <button type="submit" disabled={isLoading}>
            {isLoading ? <LoaderCircle className="spin" size={16} /> : <Plus size={16} />}
            Save location
          </button>
        </form>
        <p className="geocoding-note">Pick an exact place, landmark, or address; coordinates are resolved automatically.</p>
      </section>

      <section className="saved-location-list">
        {error && <p className="route-error" role="alert">{error}</p>}
        {locations.length === 0 && !isLoading && !error && (
          <p className="simple-empty">No saved locations.</p>
        )}
        {locations.map((location) => (
          <article key={location.location_id}>
            <button type="button" className="location-select" onClick={() => selectLocation(location)}>
              <MapPin size={16} />
              <div>
                <strong>{location.name}</strong>
                <span>Select to view on map</span>
              </div>
            </button>
            <button
              type="button"
              className="location-delete"
              onClick={() => removeLocation(location.location_id)}
              aria-label={`Delete ${location.name}`}
            >
              <Trash2 size={15} />
            </button>
          </article>
        ))}
      </section>
    </div>
  )
}

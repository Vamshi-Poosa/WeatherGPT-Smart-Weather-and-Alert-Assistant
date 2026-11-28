import { useState } from 'react'
import { Search } from 'lucide-react'
import { useMap } from '../../context/MapContext'
import { geocodeCity } from '../../services/geocodingService'
import LocationAutocomplete from '../common/LocationAutocomplete'

export default function MapSearchBar({ onSelectLocation, onError }) {
  const { mapState, setMapState } = useMap()
  const [query, setQuery] = useState('')
  const [selectedPlace, setSelectedPlace] = useState(null)
  const [isResolving, setIsResolving] = useState(false)

  function applyPlace(place) {
    if (!place || !Number.isFinite(place.latitude) || !Number.isFinite(place.longitude)) return
    const zoomLevel = place.category === 'City' || place.category === 'Municipality' ? 12 : 15
    const label = place.label || place.name

    setMapState((state) => ({
      ...state,
      selectedLocation: {
        latitude: place.latitude,
        longitude: place.longitude,
        label,
      },
      mapCenter: [place.latitude, place.longitude],
      zoom: zoomLevel,
    }))
    onSelectLocation?.(place.latitude, place.longitude)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (!query.trim()) return

    if (selectedPlace && (selectedPlace.label === query || selectedPlace.name === query)) {
      applyPlace(selectedPlace)
      return
    }

    setIsResolving(true)
    onError?.(null)
    try {
      const [biasLat, biasLon] = mapState.mapCenter || []
      const resolved = await geocodeCity(query, { lat: biasLat, lon: biasLon })
      setSelectedPlace(resolved)
      setQuery(resolved.name)
      applyPlace(resolved)
    } catch (err) {
      onError?.(err?.message || `No location found for "${query}".`)
    } finally {
      setIsResolving(false)
    }
  }

  return (
    <form className="map-search-control" onSubmit={handleSubmit} role="search" aria-label="Search exact map location">
      <LocationAutocomplete
        value={query}
        onChange={(nextValue) => {
          setQuery(nextValue)
          if (!nextValue) setSelectedPlace(null)
        }}
        onSelect={(place) => {
          setSelectedPlace(place)
          if (place) {
            onError?.(null)
            applyPlace(place)
          }
        }}
        placeholder="Search place, address, landmark..."
        ariaLabel="Search map location"
        biasLat={mapState.mapCenter?.[0]}
        biasLon={mapState.mapCenter?.[1]}
        allowCurrentLocation
        disabled={isResolving}
      />
      <button type="submit" className="map-search-submit" aria-label="Search location" disabled={isResolving}>
        <Search size={15} />
      </button>
    </form>
  )
}

import { useEffect, useId, useRef, useState } from 'react'
import { LocateFixed, LoaderCircle, MapPin, X } from 'lucide-react'
import { searchLocations } from '../../services/geocodingService'

export default function LocationAutocomplete({
  value,
  onChange,
  onSelect,
  placeholder = 'Search address, landmark, or city',
  ariaLabel = 'Location',
  name,
  className = '',
  biasLat,
  biasLon,
  allowCurrentLocation = false,
  disabled = false,
}) {
  const [suggestions, setSuggestions] = useState([])
  const [isOpen, setIsOpen] = useState(false)
  const [isSearching, setIsSearching] = useState(false)
  const [isLocating, setIsLocating] = useState(false)
  const [activeIndex, setActiveIndex] = useState(-1)

  const containerRef = useRef(null)
  const suppressSearchRef = useRef(false)
  const listboxId = useId()

  useEffect(() => {
    function handleOutsideClick(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false)
        setActiveIndex(-1)
      }
    }
    document.addEventListener('mousedown', handleOutsideClick)
    return () => document.removeEventListener('mousedown', handleOutsideClick)
  }, [])

  useEffect(() => {
    const query = String(value || '').trim()
    if (suppressSearchRef.current) {
      suppressSearchRef.current = false
      return undefined
    }
    if (query.length < 2) {
      setSuggestions([])
      setIsSearching(false)
      return undefined
    }

    const controller = new AbortController()
    const timer = setTimeout(async () => {
      setIsSearching(true)
      try {
        const items = await searchLocations(query, {
          limit: 6,
          lat: biasLat,
          lon: biasLon,
          signal: controller.signal,
        })
        if (!controller.signal.aborted) {
          setSuggestions(items)
          setActiveIndex(items.length > 0 ? 0 : -1)
          setIsOpen(true)
        }
      } catch (err) {
        if (err?.name !== 'CanceledError' && err?.code !== 'ERR_CANCELED') {
          setSuggestions([])
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsSearching(false)
        }
      }
    }, 220)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [value, biasLat, biasLon])

  function choosePlace(place) {
    suppressSearchRef.current = true
    const displayText = place.label || place.name
    onChange(displayText)
    setSuggestions([])
    setIsOpen(false)
    setActiveIndex(-1)
    onSelect?.(place)
  }

  function handleCurrentLocation() {
    if (!navigator.geolocation || isLocating) return
    setIsLocating(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setIsLocating(false)
        const lat = Number(position.coords.latitude.toFixed(6))
        const lon = Number(position.coords.longitude.toFixed(6))
        choosePlace({
          name: 'Current location',
          label: `Current location (${lat.toFixed(4)}, ${lon.toFixed(4)})`,
          subtitle: 'Browser GPS coordinates',
          category: 'GPS',
          latitude: lat,
          longitude: lon,
        })
      },
      () => {
        setIsLocating(false)
      },
      { enableHighAccuracy: true, timeout: 6000 },
    )
  }

  function handleKeyDown(event) {
    if (!isOpen || suggestions.length === 0) {
      if (event.key === 'Escape') {
        setIsOpen(false)
      }
      return
    }

    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActiveIndex((prev) => (prev + 1) % suggestions.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActiveIndex((prev) => (prev <= 0 ? suggestions.length - 1 : prev - 1))
    } else if (event.key === 'Enter' && activeIndex >= 0 && suggestions[activeIndex]) {
      event.preventDefault()
      choosePlace(suggestions[activeIndex])
    } else if (event.key === 'Escape') {
      setIsOpen(false)
      setActiveIndex(-1)
    }
  }

  const showMenu = isOpen && (suggestions.length > 0 || (allowCurrentLocation && String(value || '').trim().length < 2))

  return (
    <div className={`location-autocomplete ${className}`.trim()} ref={containerRef}>
      <div className="location-autocomplete-input-wrap">
        <input
          type="text"
          name={name}
          value={value}
          disabled={disabled}
          aria-label={ariaLabel}
          aria-autocomplete="list"
          aria-expanded={showMenu}
          aria-controls={showMenu ? listboxId : undefined}
          placeholder={placeholder}
          autoComplete="off"
          onFocus={() => {
            if (suggestions.length > 0 || (allowCurrentLocation && String(value || '').trim().length < 2)) {
              setIsOpen(true)
            }
          }}
          onChange={(event) => {
            onChange(event.target.value)
            setIsOpen(true)
          }}
          onKeyDown={handleKeyDown}
        />
        {(isSearching || isLocating) && (
          <span className="location-autocomplete-status" aria-hidden="true">
            <LoaderCircle className="spin" size={14} />
          </span>
        )}
        {!isSearching && !isLocating && value && (
          <button
            type="button"
            className="location-autocomplete-clear"
            aria-label="Clear location"
            onClick={() => {
              onChange('')
              setSuggestions([])
              setIsOpen(allowCurrentLocation)
              onSelect?.(null)
            }}
          >
            <X size={13} />
          </button>
        )}
      </div>

      {showMenu && (
        <ul id={listboxId} role="listbox" className="location-autocomplete-menu">
          {allowCurrentLocation && String(value || '').trim().length < 2 && (
            <li role="option" aria-selected={false}>
              <button
                type="button"
                className="location-suggestion-item current-loc"
                onMouseDown={(event) => event.preventDefault()}
                onClick={handleCurrentLocation}
              >
                <LocateFixed size={14} />
                <div className="location-suggestion-text">
                  <strong>Use my current location</strong>
                  <span>Exact browser coordinates</span>
                </div>
              </button>
            </li>
          )}
          {suggestions.map((place, index) => (
            <li
              key={`${place.latitude}-${place.longitude}-${place.label}-${index}`}
              role="option"
              aria-selected={index === activeIndex}
            >
              <button
                type="button"
                className={`location-suggestion-item${index === activeIndex ? ' active' : ''}`}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => choosePlace(place)}
              >
                <MapPin size={14} />
                <div className="location-suggestion-text">
                  <strong>{place.name}</strong>
                  {place.subtitle && <span>{place.subtitle}</span>}
                </div>
                {place.category && (
                  <em className="location-suggestion-tag">{place.category}</em>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

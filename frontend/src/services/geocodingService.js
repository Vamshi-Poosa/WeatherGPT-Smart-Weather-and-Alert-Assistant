import axios from 'axios'
import api from './api'
import { environment } from '../config/environment'

function cleanBiasParams(lat, lon) {
  if (Number.isFinite(lat) && Number.isFinite(lon)) {
    return { lat, lon }
  }
  return {}
}

export async function searchLocations(query, { limit = 6, lat, lon, signal } = {}) {
  const cleaned = String(query || '').trim()
  if (cleaned.length < 2) {
    return []
  }

  const response = await api.get('/geocode/search', {
    params: {
      q: cleaned,
      limit,
      ...cleanBiasParams(lat, lon),
    },
    signal,
  })
  return response.data?.data?.results || []
}

export async function geocodeCity(cityOrPlace, options = {}) {
  if (
    cityOrPlace &&
    typeof cityOrPlace === 'object' &&
    Number.isFinite(cityOrPlace.latitude) &&
    Number.isFinite(cityOrPlace.longitude)
  ) {
    return {
      name: cityOrPlace.label || cityOrPlace.name || `${cityOrPlace.latitude.toFixed(4)}, ${cityOrPlace.longitude.toFixed(4)}`,
      latitude: cityOrPlace.latitude,
      longitude: cityOrPlace.longitude,
      category: cityOrPlace.category,
    }
  }

  const query = String(cityOrPlace || '').trim()
  if (!query) {
    throw new Error('Enter a location, address, landmark, or city.')
  }

  try {
    const response = await api.get('/geocode/resolve', {
      params: {
        q: query,
        ...cleanBiasParams(options.lat, options.lon),
      },
    })
    const resolved = response.data?.data
    if (resolved && Number.isFinite(resolved.latitude) && Number.isFinite(resolved.longitude)) {
      return {
        name: resolved.label || resolved.name || query,
        latitude: resolved.latitude,
        longitude: resolved.longitude,
        category: resolved.category,
      }
    }
  } catch (error) {
    if (error?.status === 404 || error?.code === 'LOCATION_NOT_FOUND') {
      throw new Error(`No location found for "${query}".`)
    }
    if (error?.status && error.status < 500) {
      throw new Error(error.message || `No location found for "${query}".`)
    }
  }

  // Fallback directly to Open-Meteo geocoding if backend resolver is unavailable
  const fallbackResponse = await axios.get(environment.geocodingApiUrl, {
    params: {
      name: query,
      count: 5,
      language: 'en',
      format: 'json',
    },
    timeout: 10000,
  })

  const match = fallbackResponse.data?.results?.[0]
  if (!match || !Number.isFinite(match.latitude) || !Number.isFinite(match.longitude)) {
    throw new Error(`No location found for "${query}".`)
  }

  return {
    name: [match.name, match.admin1, match.country].filter(Boolean).join(', '),
    latitude: match.latitude,
    longitude: match.longitude,
  }
}

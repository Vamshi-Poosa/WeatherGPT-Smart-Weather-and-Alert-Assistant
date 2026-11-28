import axios from 'axios'
import { environment } from '../config/environment'

export async function geocodeCity(city) {
  const query = city.trim()
  if (!query) {
    throw new Error('Enter a city name.')
  }

  const response = await axios.get(environment.geocodingApiUrl, {
    params: {
      name: query,
      count: 5,
      language: 'en',
      format: 'json',
    },
    timeout: 10000,
  })

  const match = response.data?.results?.[0]
  if (!match || !Number.isFinite(match.latitude) || !Number.isFinite(match.longitude)) {
    throw new Error(`No location found for "${query}".`)
  }

  return {
    name: [match.name, match.admin1, match.country].filter(Boolean).join(', '),
    latitude: match.latitude,
    longitude: match.longitude,
  }
}

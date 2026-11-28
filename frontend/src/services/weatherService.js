import api from './api'

export async function getPointWeather(latitude, longitude) {
  const response = await api.get('/weather/point', {
    params: { lat: latitude, lon: longitude },
  })
  return response.data
}

export async function getCurrentWeather(latitude, longitude) {
  const response = await api.get('/weather/current', {
    params: { lat: latitude, lon: longitude },
  })
  return response.data
}

export async function getWeatherForecast(latitude, longitude, days = 7) {
  const response = await api.get('/weather/forecast', {
    params: { lat: latitude, lon: longitude, days },
  })
  return response.data
}

export async function getHourlyWeather(latitude, longitude, hours = 24) {
  const response = await api.get('/weather/hourly', {
    params: { lat: latitude, lon: longitude, hours },
  })
  return response.data
}

export async function getWeatherLayer(latitude, longitude, spanDeg = 1.2) {
  const response = await api.get('/weather/layer', {
    params: { lat: latitude, lon: longitude, span_deg: spanDeg },
  })
  return response.data
}

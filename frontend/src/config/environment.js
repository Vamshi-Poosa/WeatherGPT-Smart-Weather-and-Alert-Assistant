const defaultApiBaseUrl = 'http://localhost:5000/api'

function asPositiveInteger(value, fallback) {
  const number = Number(value)
  return Number.isInteger(number) && number > 0 ? number : fallback
}

export const environment = Object.freeze({
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || defaultApiBaseUrl,
  apiTimeoutMs: asPositiveInteger(import.meta.env.VITE_API_TIMEOUT_MS, 30000),
  geocodingApiUrl:
    import.meta.env.VITE_GEOCODING_API_URL ||
    'https://geocoding-api.open-meteo.com/v1/search',
  osmTileUrl:
    import.meta.env.VITE_OSM_TILE_URL ||
    'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
  terrainTileUrl:
    import.meta.env.VITE_OPENTOPOMAP_TILE_URL ||
    'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
  satelliteTileUrl:
    import.meta.env.VITE_SATELLITE_TILE_URL ||
    'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
  leafletIconUrl:
    import.meta.env.VITE_LEAFLET_ICON_URL ||
    'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  leafletIconRetinaUrl:
    import.meta.env.VITE_LEAFLET_ICON_RETINA_URL ||
    'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  leafletShadowUrl:
    import.meta.env.VITE_LEAFLET_SHADOW_URL ||
    'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

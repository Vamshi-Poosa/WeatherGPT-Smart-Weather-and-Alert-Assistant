import { useEffect, useMemo, useRef, useState } from 'react'
import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  CircleMarker,
  Tooltip,
  useMap,
} from 'react-leaflet'
import L from 'leaflet'
import { useMap as useMapContext } from '../../context/MapContext'
import { getPointWeather, getWeatherLayer } from '../../services/weatherService'
import { getTrafficFlow, getTrafficIncidents } from '../../services/trafficService'
import { isValidCoordinate, leafletFromGeoJsonCoordinate } from '../../utils/coordinates'
import MapStyleSelector from './MapStyleSelector'
import WeatherLayers from './WeatherLayers'
import MapControls from './MapControls'
import RouteLayer from './RouteLayer'
import { environment } from '../../config/environment'

delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: environment.leafletIconRetinaUrl,
  iconUrl: environment.leafletIconUrl,
  shadowUrl: environment.leafletShadowUrl,
})

const tileProviders = {
  standard: {
    url: environment.osmTileUrl,
    attribution: '&copy; OpenStreetMap contributors',
  },
  terrain: {
    url: environment.terrainTileUrl,
    attribution: '&copy; OpenStreetMap contributors &copy; OpenTopoMap',
  },
  dark: {
    url: environment.darkTileUrl,
    attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
  },
}

const WEATHER_LAYER_KEYS = ['rainfall', 'temperature', 'wind', 'risk']

function spanForZoom(zoom) {
  if (zoom >= 12) return 0.25
  if (zoom >= 10) return 0.6
  if (zoom >= 8) return 1.5
  return 3.0
}

function colorForWeatherPoint(layer, point) {
  if (layer === 'rainfall') {
    const prob = point.precipitation_probability ?? 0
    if (prob >= 60) return '#2563eb'
    if (prob >= 25) return '#0ea5e9'
    return '#38bdf8'
  }
  if (layer === 'temperature') {
    const t = point.temperature_c ?? 25
    if (t >= 35) return '#ef6a70'
    if (t >= 28) return '#f0bd62'
    if (t >= 16) return '#48c78e'
    return '#60a5fa'
  }
  if (layer === 'wind') {
    const w = point.wind_speed_kmh ?? 0
    if (w >= 40) return '#ef6a70'
    if (w >= 20) return '#f0bd62'
    return '#48c78e'
  }
  const level = point.risk_level || 'LOW'
  if (level === 'SEVERE') return '#ef6a70'
  if (level === 'HIGH') return '#ef8c67'
  if (level === 'MODERATE') return '#f0bd62'
  return '#48c78e'
}

function labelForWeatherPoint(layer, point) {
  if (layer === 'rainfall') {
    return `${point.precipitation_probability ?? 0}% rain`
  }
  if (layer === 'temperature') {
    return point.temperature_c != null ? `${point.temperature_c}°C` : 'N/A'
  }
  if (layer === 'wind') {
    return point.wind_speed_kmh != null ? `${point.wind_speed_kmh} km/h` : 'N/A'
  }
  return point.risk_score != null ? `${point.risk_level} (${point.risk_score})` : point.risk_level || 'LOW'
}

function MapStateController({ mapState, onViewportChange }) {
  const leafletMap = useMap()
  const previousFitRequest = useRef(null)

  useEffect(() => {
    function emitViewport() {
      const center = leafletMap.getCenter()
      onViewportChange({
        center: [Number(center.lat.toFixed(4)), Number(center.lng.toFixed(4))],
        zoom: leafletMap.getZoom(),
      })
    }
    emitViewport()
    leafletMap.on('moveend', emitViewport)
    leafletMap.on('zoomend', emitViewport)
    return () => {
      leafletMap.off('moveend', emitViewport)
      leafletMap.off('zoomend', emitViewport)
    }
  }, [leafletMap, onViewportChange])

  useEffect(() => {
    if (mapState.mapCenter && isValidCoordinate(...mapState.mapCenter)) {
      leafletMap.setView(mapState.mapCenter, mapState.zoom, { animate: true })
    }
  }, [leafletMap, mapState.mapCenter, mapState.zoom])

  useEffect(() => {
    if (!mapState.fitBoundsRequest || mapState.fitBoundsRequest === previousFitRequest.current) return
    previousFitRequest.current = mapState.fitBoundsRequest

    const route = mapState.fitBoundsRequest.route
    const coordinates = route?.geometry?.coordinates
      ?.map(leafletFromGeoJsonCoordinate)
      .filter(Boolean)

    if (coordinates?.length >= 2) {
      leafletMap.fitBounds(coordinates, { padding: [32, 32], maxZoom: 13 })
    }
  }, [leafletMap, mapState.fitBoundsRequest])

  return null
}

export default function MapView() {
  const { mapState } = useMapContext()
  const [pointWeather, setPointWeather] = useState(null)
  const [mapError, setMapError] = useState(null)
  const [viewport, setViewport] = useState({
    center: mapState.mapCenter || [17.385, 78.4867],
    zoom: mapState.zoom || 6,
  })
  const [trafficData, setTrafficData] = useState({
    flow: [],
    incidents: [],
    unavailable: false,
    loaded: false,
  })
  const [weatherPoints, setWeatherPoints] = useState([])
  const [weatherLayerLoaded, setWeatherLayerLoaded] = useState(false)
  const [darkTilesUnavailable, setDarkTilesUnavailable] = useState(false)

  useEffect(() => {
    setDarkTilesUnavailable(false)
  }, [mapState.mapStyle])

  const trafficEnabled = mapState.activeLayers.includes('traffic')
  const activeWeatherLayers = useMemo(
    () => mapState.activeLayers.filter((layer) => WEATHER_LAYER_KEYS.includes(layer)),
    [mapState.activeLayers],
  )
  const activeRoute = mapState.selectedRoute || mapState.activeRoute

  useEffect(() => {
    if (!trafficEnabled) return

    let active = true
    const [latitude, longitude] = viewport.center
    if (!isValidCoordinate(latitude, longitude)) return

    async function loadTraffic() {
      const samplePoints = [[latitude, longitude]]
      const routeCoords = activeRoute?.geometry?.coordinates
      if (Array.isArray(routeCoords) && routeCoords.length >= 2) {
        const midCoord = routeCoords[Math.floor(routeCoords.length / 2)]
        const dstCoord = routeCoords[routeCoords.length - 1]
        if (midCoord?.length >= 2) samplePoints.push([midCoord[1], midCoord[0]])
        if (dstCoord?.length >= 2) samplePoints.push([dstCoord[1], dstCoord[0]])
      }

      const flowCalls = samplePoints.map(([lat, lon]) => getTrafficFlow(lat, lon))
      const radiusKm = viewport.zoom <= 8 ? 25 : 12
      const incidentCall = getTrafficIncidents(latitude, longitude, radiusKm)

      const results = await Promise.allSettled([...flowCalls, incidentCall])
      if (!active) return

      const flowResults = results.slice(0, flowCalls.length)
      const incidentResult = results[flowCalls.length]

      const flows = []
      let anyAvailable = false
      flowResults.forEach((res) => {
        if (res.status === 'fulfilled' && res.value.data?.available) {
          anyAvailable = true
          flows.push(...(res.value.data.traffic || []))
        }
      })

      const incData = incidentResult.status === 'fulfilled' ? incidentResult.value.data : null
      if (incData?.available) anyAvailable = true

      setTrafficData({
        flow: flows,
        incidents: incData?.available ? incData.incidents || [] : [],
        unavailable: !anyAvailable,
        loaded: true,
      })
    }

    loadTraffic()
    return () => {
      active = false
    }
  }, [trafficEnabled, viewport.center, viewport.zoom, activeRoute])

  useEffect(() => {
    if (activeWeatherLayers.length === 0) return

    let active = true
    const [latitude, longitude] = viewport.center
    if (!isValidCoordinate(latitude, longitude)) return

    async function loadSpatialWeather() {
      try {
        const result = await getWeatherLayer(latitude, longitude, spanForZoom(viewport.zoom))
        if (!active) return
        setWeatherPoints(result.data?.points || [])
        setWeatherLayerLoaded(true)
      } catch (err) {
        if (!active) return
        setWeatherLayerLoaded(true)
        setMapError(err?.message || 'Weather layer data is temporarily unavailable.')
      }
    }

    loadSpatialWeather()
    return () => {
      active = false
    }
  }, [activeWeatherLayers, viewport.center, viewport.zoom])

  if (!mapState.isMapVisible) {
    return (
      <div className="leaflet-map-shell map-hidden-state" role="status">
        <strong>Map hidden</strong>
        <span>Ask the assistant to open the map.</span>
      </div>
    )
  }

  async function queryPointWeather(latitude, longitude) {
    setMapError(null)
    setPointWeather({ latitude, longitude, loading: true })
    try {
      const response = await getPointWeather(latitude, longitude)
      setPointWeather({
        ...response.data,
        latitude,
        longitude,
        loading: false,
      })
    } catch (error) {
      setPointWeather({
        latitude,
        longitude,
        loading: false,
        unavailable: true,
      })
      setMapError(error.message || 'Weather information is unavailable.')
    }
  }

  const usingDarkFallback = mapState.mapStyle === 'dark' && darkTilesUnavailable
  const provider = mapState.mapStyle === 'satellite' || usingDarkFallback
    ? tileProviders.standard
    : tileProviders[mapState.mapStyle] || tileProviders.standard

  const primaryWeatherLayer = activeWeatherLayers[activeWeatherLayers.length - 1]
  const displayWeatherPoints =
    primaryWeatherLayer && mapState.routeWeatherSegments?.length > 0
      ? [...mapState.routeWeatherSegments.filter((s) => s.data_available !== false), ...weatherPoints]
      : weatherPoints

  return (
    <div className="leaflet-map-shell">
      <MapContainer
        center={mapState.mapCenter || [17.385, 78.4867]}
        zoom={mapState.zoom || 6}
        scrollWheelZoom
        className="leaflet-map"
      >
        <TileLayer
          key={`${mapState.mapStyle}-${usingDarkFallback}`}
          url={provider.url}
          attribution={provider.attribution}
          className={usingDarkFallback ? 'leaflet-dark-fallback-tiles' : undefined}
          eventHandlers={{
            tileerror: () => {
              if (mapState.mapStyle === 'dark' && !usingDarkFallback) {
                setDarkTilesUnavailable(true)
              }
            },
          }}
        />
        <MapStateController mapState={mapState} onViewportChange={setViewport} />
        <MapControls
          onWeatherQuery={queryPointWeather}
          onLocationError={(message) => setMapError(message)}
        />
        {mapState.selectedLocation && (
          <Marker position={[mapState.selectedLocation.latitude, mapState.selectedLocation.longitude]}>
            <Popup>
              {pointWeather?.loading
                ? 'Loading weather...'
                : pointWeather?.unavailable
                  ? 'Weather unavailable'
                  : (
                    <div className="weather-popup">
                      <strong>{pointWeather?.location?.name || mapState.selectedLocation.label}</strong>
                      {pointWeather?.temperature_c != null && (
                        <span>{pointWeather.temperature_c}&deg;C</span>
                      )}
                      {pointWeather?.condition && <span>{pointWeather.condition}</span>}
                    </div>
                  )}
            </Popup>
          </Marker>
        )}
        <RouteLayer route={mapState.activeRoute} selectedRoute={mapState.selectedRoute} />

        {primaryWeatherLayer &&
          displayWeatherPoints.map((pt, index) => (
            isValidCoordinate(pt.latitude, pt.longitude) && (
              <CircleMarker
                key={`wlayer-${primaryWeatherLayer}-${pt.latitude}-${pt.longitude}-${index}`}
                center={[pt.latitude, pt.longitude]}
                radius={18}
                pathOptions={{
                  color: colorForWeatherPoint(primaryWeatherLayer, pt),
                  fillColor: colorForWeatherPoint(primaryWeatherLayer, pt),
                  weight: 1.5,
                  opacity: 0.85,
                  fillOpacity: 0.35,
                }}
              >
                <Tooltip direction="top" offset={[0, -6]} opacity={0.95}>
                  {labelForWeatherPoint(primaryWeatherLayer, pt)}
                </Tooltip>
                <Popup>
                  <div className="weather-popup">
                    <strong>{pt.condition || 'Forecast checkpoint'}</strong>
                    {pt.temperature_c != null && <span>Temp: {pt.temperature_c}&deg;C</span>}
                    {pt.precipitation_probability != null && (
                      <span>Rain prob: {pt.precipitation_probability}%</span>
                    )}
                    {pt.wind_speed_kmh != null && <span>Wind: {pt.wind_speed_kmh} km/h</span>}
                    {pt.risk_level && (
                      <span>Risk: {pt.risk_level}{pt.risk_score != null ? ` (${pt.risk_score}/100)` : ''}</span>
                    )}
                  </div>
                </Popup>
              </CircleMarker>
            )
          ))}

        {trafficEnabled && trafficData.loaded && (
          <>
            {trafficData.flow.map((item, index) => (
              isValidCoordinate(item.latitude, item.longitude) && (
                <CircleMarker
                  key={`flow-${item.latitude}-${item.longitude}-${index}`}
                  center={[item.latitude, item.longitude]}
                  radius={12}
                  pathOptions={{
                    color:
                      item.congestion_level === 'HIGH' || item.congestion_level === 'SEVERE'
                        ? '#ef6a70'
                        : item.congestion_level === 'MODERATE'
                          ? '#f0bd62'
                          : '#48c78e',
                    fillColor:
                      item.congestion_level === 'HIGH' || item.congestion_level === 'SEVERE'
                        ? '#ef6a70'
                        : item.congestion_level === 'MODERATE'
                          ? '#f0bd62'
                          : '#48c78e',
                    weight: 2.5,
                    fillOpacity: 0.78,
                  }}
                >
                  <Tooltip direction="top" offset={[0, -6]}>
                    {item.congestion_level} ({item.current_speed_kmh ?? '?'} km/h)
                  </Tooltip>
                  <Popup>
                    <div className="weather-popup">
                      <strong>Traffic flow</strong>
                      <span>Congestion: {item.congestion_level || 'Unknown'}</span>
                      {item.current_speed_kmh != null && <span>Speed: {item.current_speed_kmh} km/h</span>}
                      {item.free_flow_speed_kmh != null && (
                        <span>Free flow: {item.free_flow_speed_kmh} km/h</span>
                      )}
                    </div>
                  </Popup>
                </CircleMarker>
              )
            ))}
            {trafficData.incidents.map((incident, index) => (
              isValidCoordinate(incident.latitude, incident.longitude) && (
                <CircleMarker
                  key={`incident-${incident.incident_id || index}`}
                  center={[incident.latitude, incident.longitude]}
                  radius={8}
                  pathOptions={{
                    color: '#fff1e6',
                    fillColor: '#ef8c67',
                    weight: 1.5,
                    fillOpacity: 0.92,
                  }}
                >
                  <Tooltip direction="top" offset={[0, -4]}>
                    {incident.description || incident.type || 'Traffic incident'}
                  </Tooltip>
                  <Popup>
                    <div className="weather-popup">
                      <strong>{incident.type || 'Traffic incident'}</strong>
                      <span>{incident.description || 'Description unavailable'}</span>
                      {incident.severity && <span>Severity: {incident.severity}</span>}
                    </div>
                  </Popup>
                </CircleMarker>
              )
            ))}
          </>
        )}
      </MapContainer>
      {mapState.mapStyle === 'satellite' && (
        <div className="satellite-unavailable">Satellite tiles unavailable: no public provider configured</div>
      )}
      {usingDarkFallback && (
        <div className="map-style-fallback" role="status">
          Dark tile provider unavailable; using darkened OpenStreetMap tiles.
        </div>
      )}
      {mapState.actionErrors?.length > 0 && (
        <div className="map-action-errors" role="alert">
          {mapState.actionErrors.map((error, index) => (
            <span key={`${error}-${index}`}>{error}</span>
          ))}
        </div>
      )}
      {trafficEnabled && trafficData.loaded && (
        <div className="traffic-map-legend">
          <strong>
            Traffic ({trafficData.flow.length} flow, {trafficData.incidents.length} incidents)
          </strong>
          {trafficData.unavailable ? (
            <span>Unavailable</span>
          ) : (
            <>
              <span><i className="traffic-low" /> Low / free flow</span>
              <span><i className="traffic-moderate" /> Moderate</span>
              <span><i className="traffic-high" /> High / severe</span>
              <span><i className="traffic-incident" /> Incident</span>
            </>
          )}
        </div>
      )}
      {primaryWeatherLayer && (
        <div className="weather-layer-legend" role="status">
          <strong>
            Layer: {primaryWeatherLayer.toUpperCase()} ({weatherLayerLoaded ? `${displayWeatherPoints.length} pts` : 'Loading...'})
          </strong>
          <span>Click or hover circles for live values</span>
        </div>
      )}
      <MapStyleSelector />
      <WeatherLayers />
      {mapError && <div className="map-error" role="alert">{mapError}</div>}
    </div>
  )
}

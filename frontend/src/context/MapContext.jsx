import { createContext, useContext, useMemo, useState } from 'react'

const MapContext = createContext(null)

const initialMapState = {
  isMapVisible: true,
  mapStyle: 'standard',
  activeLayers: [],
  selectedLocation: null,
  activeRoute: null,
  alternativeRoutes: [],
  selectedRoute: null,
  routeWeatherSegments: [],
  mapCenter: [17.385, 78.4867],
  zoom: 6,
  fitBoundsRequest: null,
  actionErrors: [],
}

export function MapProvider({ children }) {
  const [mapState, setMapState] = useState(initialMapState)

  const value = useMemo(() => ({
    mapState,
    setMapState,
  }), [mapState])

  return <MapContext.Provider value={value}>{children}</MapContext.Provider>
}

export function useMap() {
  const context = useContext(MapContext)
  if (!context) {
    throw new Error('useMap must be used within MapProvider')
  }
  return context
}

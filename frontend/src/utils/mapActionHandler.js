import { isValidCoordinate } from './coordinates'

export const supportedMapActionTypes = [
  'OPEN_MAP',
  'CLOSE_MAP',
  'SET_MAP_STYLE',
  'ACTIVATE_LAYER',
  'DEACTIVATE_LAYER',
  'SHOW_ROUTE',
  'SHOW_ALTERNATIVE_ROUTE',
  'ZOOM_TO_LOCATION',
  'SHOW_LOCATION_MARKER',
  'FIT_ROUTE_BOUNDS',
]

export function validateMapAction(action) {
  if (!action || typeof action !== 'object') return 'Map action must be an object.'
  if (!supportedMapActionTypes.includes(action.type)) return `Unsupported map action: ${action.type || 'unknown'}`
  if (!action.payload || typeof action.payload !== 'object') return 'Map action payload must be an object.'

  switch (action.type) {
    case 'SET_MAP_STYLE':
      if (!['standard', 'satellite', 'terrain'].includes(action.payload.style)) {
        return 'Map style must be standard, satellite, or terrain.'
      }
      break
    case 'ACTIVATE_LAYER':
    case 'DEACTIVATE_LAYER':
      if (!['rainfall', 'temperature', 'wind', 'traffic', 'risk'].includes(action.payload.layer)) {
        return 'Map layer is not supported.'
      }
      break
    case 'ZOOM_TO_LOCATION':
    case 'SHOW_LOCATION_MARKER':
      if (!isValidCoordinate(action.payload.latitude, action.payload.longitude)) {
        return 'Map action contains invalid coordinates.'
      }
      break
    default:
      break
  }

  return null
}

export function executeMapActions(actions, currentState, routeContext = {}) {
  if (!Array.isArray(actions)) return { state: currentState, errors: ['Map actions must be an array.'] }

  let nextState = { ...currentState }
  const errors = []
  const routes = [
    ...(routeContext.alternativeRoutes || nextState.alternativeRoutes || []),
    ...(routeContext.activeRoute ? [routeContext.activeRoute] : []),
    ...(nextState.activeRoute ? [nextState.activeRoute] : []),
  ].filter(Boolean)

  actions.forEach((action) => {
    const validationError = validateMapAction(action)
    if (validationError) {
      errors.push(validationError)
      return
    }

    const payload = action.payload || {}

    switch (action.type) {
      case 'OPEN_MAP':
        nextState = { ...nextState, isMapVisible: true }
        break
      case 'CLOSE_MAP':
        nextState = { ...nextState, isMapVisible: false }
        break
      case 'SET_MAP_STYLE':
        nextState = { ...nextState, mapStyle: payload.style }
        break
      case 'ACTIVATE_LAYER': {
        const activeLayers = nextState.activeLayers || []
        nextState = {
          ...nextState,
          activeLayers: activeLayers.includes(payload.layer)
            ? activeLayers
            : [...activeLayers, payload.layer],
        }
        break
      }
      case 'DEACTIVATE_LAYER':
        nextState = {
          ...nextState,
          activeLayers: (nextState.activeLayers || []).filter((layer) => layer !== payload.layer),
        }
        break
      case 'SHOW_ROUTE':
      case 'SHOW_ALTERNATIVE_ROUTE': {
        const matchingRoute = routes.find((route) => route.route_id === payload.route_id)
        if (!matchingRoute) {
          errors.push(`Route ${payload.route_id || 'unknown'} is not available in the current map state.`)
          break
        }
        nextState = {
          ...nextState,
          activeRoute: action.type === 'SHOW_ROUTE' ? matchingRoute : nextState.activeRoute,
          selectedRoute: matchingRoute,
        }
        break
      }
      case 'ZOOM_TO_LOCATION':
        nextState = {
          ...nextState,
          mapCenter: [Number(payload.latitude), Number(payload.longitude)],
          zoom: Number.isInteger(payload.zoom) ? payload.zoom : nextState.zoom,
        }
        break
      case 'SHOW_LOCATION_MARKER':
        nextState = {
          ...nextState,
          selectedLocation: {
            latitude: Number(payload.latitude),
            longitude: Number(payload.longitude),
            label: payload.label || 'Selected location',
          },
          mapCenter: [Number(payload.latitude), Number(payload.longitude)],
        }
        break
      case 'FIT_ROUTE_BOUNDS': {
        const matchingRoute = routes.find((route) => route.route_id === payload.route_id)
        if (!matchingRoute) {
          errors.push(`Cannot fit bounds: route ${payload.route_id || 'unknown'} is unavailable.`)
          break
        }
        nextState = {
          ...nextState,
          fitBoundsRequest: { route: matchingRoute, requestId: Date.now() },
        }
        break
      }
      default:
        break
    }
  })

  nextState.actionErrors = errors
  return { state: nextState, errors }
}

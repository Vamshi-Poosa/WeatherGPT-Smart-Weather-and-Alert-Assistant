import { useState } from 'react'
import { Navigation, CloudSun, TriangleAlert } from 'lucide-react'
import RouteSearch from '../components/route/RouteSearch'
import RouteSummary from '../components/route/RouteSummary'
import AlternativeRoutes from '../components/route/AlternativeRoutes'
import RouteWeatherAnalysis from '../components/route/RouteWeatherAnalysis'
import { generateRoute, analyzeRouteWeather } from '../services/routeService'
import { useMap } from '../context/MapContext'

export default function Dashboard() {
  const { mapState, setMapState } = useMap()
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [analysisLoading, setAnalysisLoading] = useState(false)
  const [analysisError, setAnalysisError] = useState('')
  const [timeNotice, setTimeNotice] = useState('')

  async function searchRoute(payload) {
    setIsLoading(true)
    setError('')
    setAnalysis(null)
    setAnalysisError('')
    setTimeNotice('')

    try {
      const apiPayload = {
        source: payload.source,
        destination: payload.destination,
        alternatives: payload.alternatives,
        ...(payload.departure_time ? { departure_time: payload.departure_time } : {}),
      }
      const result = await generateRoute(apiPayload)
      const routes = result.data?.routes || []
      if (!routes.length) {
        setError('The routing provider did not return any route.')
        return
      }

      const effectiveDepartureTime = result.data?.departure_time || payload.departure_time
      if (payload.usingCurrentTime || result.data?.using_current_time) {
        setTimeNotice(result.data?.notice || 'Showing current data, enter date and time for exact details')
      }

      const primaryRoute = routes.find((route) => route.is_primary) || routes[0]
      const alternatives = routes.filter((route) => route.route_id !== primaryRoute.route_id)

      setMapState((state) => ({
        ...state,
        activeRoute: primaryRoute,
        alternativeRoutes: alternatives,
        selectedRoute: primaryRoute,
        fitBoundsRequest: { route: primaryRoute, requestId: Date.now() },
        actionErrors: [],
      }))

      const coordinates = primaryRoute.geometry?.coordinates
      if (coordinates?.length) {
        setAnalysisLoading(true)
        try {
          const analysisResult = await analyzeRouteWeather({
            route_id: primaryRoute.route_id,
            ...(effectiveDepartureTime ? { departure_time: effectiveDepartureTime } : {}),
            duration_minutes: primaryRoute.duration_minutes,
            coordinates,
          })
          setAnalysis(analysisResult.data || null)
          setMapState((state) => ({
            ...state,
            routeWeatherSegments: analysisResult.data?.segments || [],
          }))
        } catch (analysisRequestError) {
          setAnalysisError(analysisRequestError.message || 'Route weather analysis is unavailable.')
        } finally {
          setAnalysisLoading(false)
        }
      }
    } catch (requestError) {
      setError(requestError.message || 'Unable to generate a route.')
    } finally {
      setIsLoading(false)
    }
  }

  function selectAlternative(route) {
    setMapState((state) => ({
      ...state,
      selectedRoute: route,
      fitBoundsRequest: { route, requestId: Date.now() },
      actionErrors: [],
    }))
  }

  return (
    <div className="dashboard-route-layout">
      <RouteSearch onSearch={searchRoute} isLoading={isLoading} />
      <div className="dashboard-route-results">
        {timeNotice && <p className="current-data-notice" role="status">{timeNotice}</p>}
        {error && <p className="route-error" role="alert">{error}</p>}
        {mapState.selectedRoute ? (
          <>
            <RouteSummary route={mapState.selectedRoute} risk={analysis?.overall_risk} />
            <AlternativeRoutes
              routes={mapState.alternativeRoutes}
              selectedRoute={mapState.selectedRoute}
              onSelect={selectAlternative}
            />
            <RouteWeatherAnalysis
              analysis={analysis}
              isLoading={analysisLoading}
              error={analysisError}
            />
          </>
        ) : (
          <div className="dashboard-cards">
            <article>
              <div className="card-icon blue"><Navigation size={18} /></div>
              <div><span>Route status</span><strong>No route selected</strong></div>
            </article>
            <article>
              <div className="card-icon cyan"><CloudSun size={18} /></div>
              <div><span>Weather</span><strong>Awaiting location</strong></div>
            </article>
            <article>
              <div className="card-icon amber"><TriangleAlert size={18} /></div>
              <div><span>Travel risks</span><strong>Not analyzed</strong></div>
            </article>
          </div>
        )}
      </div>
    </div>
  )
}

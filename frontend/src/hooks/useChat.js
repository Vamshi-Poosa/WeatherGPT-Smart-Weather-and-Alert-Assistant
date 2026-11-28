import { useEffect, useRef } from 'react'
import { useChat as useChatContext } from '../context/ChatContext'
import { useMap } from '../context/MapContext'
import {
  sendChatMessage,
  getChatHistory,
  clearChatHistory,
} from '../services/chatService'
import { executeMapActions } from '../utils/mapActionHandler'
import { isValidCoordinate } from '../utils/coordinates'

function resolveBrowserLocation(timeoutMs = 4000) {
  return new Promise((resolve) => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      resolve(null)
      return
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const latitude = position.coords.latitude
        const longitude = position.coords.longitude
        if (!isValidCoordinate(latitude, longitude)) {
          resolve(null)
          return
        }
        resolve({ latitude, longitude, label: 'Current location' })
      },
      () => resolve(null),
      { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 60000 },
    )
  })
}

export function useChat() {
  const {
    sessionId,
    messages,
    setMessages,
    isLoading,
    setIsLoading,
    error,
    setError,
    lastFailedMessage,
    setLastFailedMessage,
    addMessage,
    clearMessages,
  } = useChatContext()
  const { mapState, setMapState } = useMap()
  const requestId = useRef(0)

  useEffect(() => {
    let active = true

    async function loadHistory() {
      try {
        const result = await getChatHistory(sessionId)
        if (!active) return
        setMessages(
          (result.data?.messages || []).map((message) => ({
            message_id: message.message_id,
            role: message.role,
            content: message.content,
            created_at: message.created_at,
          })),
        )
      } catch {
        if (active) setMessages([])
      }
    }

    loadHistory()
    return () => {
      active = false
      requestId.current += 1
    }
  }, [sessionId, setMessages])

  async function sendMessage(text, options = {}) {
    const content = text.trim()
    if (!content || isLoading) return

    setMapState((state) => ({ ...state, isMapVisible: true }))
    setError(null)
    setLastFailedMessage(null)
    addMessage({ role: 'user', content })
    setIsLoading(true)
    const currentRequest = ++requestId.current

    try {
      let selectedLocation = mapState.selectedLocation
      if (
        !selectedLocation &&
        /\b(my location|current location|my area|where i am|here)\b/i.test(content)
      ) {
        const browserLoc = await resolveBrowserLocation()
        if (browserLoc) {
          selectedLocation = browserLoc
          setMapState((state) => ({
            ...state,
            selectedLocation: browserLoc,
            mapCenter: [browserLoc.latitude, browserLoc.longitude],
            zoom: Math.max(state.zoom || 6, 11),
          }))
        }
      }

      const result = await sendChatMessage({
        sessionId,
        message: content,
        context: {
          active_route_id: mapState.activeRoute?.route_id || mapState.selectedRoute?.route_id || null,
          selected_map_style: mapState.mapStyle,
          active_layers: mapState.activeLayers,
          selected_location: selectedLocation,
          ...(options.targetDatetime ? { target_datetime: options.targetDatetime } : {}),
        },
      })

      if (currentRequest !== requestId.current) return
      const data = result.data || {}
      addMessage({
        message_id: data.message_id,
        role: 'assistant',
        content: data.reply || 'The backend returned no assistant message.',
      })

      if (data.route) {
        setMapState((currentState) => {
          const alternativeRoutes = data.alternative_routes || currentState.alternativeRoutes
          return {
            ...currentState,
            activeRoute: data.route,
            selectedRoute: data.route,
            alternativeRoutes,
            routeWeatherSegments: data.route_analysis?.segments || [],
            fitBoundsRequest: { route: data.route, requestId: Date.now() },
          }
        })
      }

      if (Array.isArray(data.map_actions) && data.map_actions.length > 0) {
        setMapState((currentState) => {
          const routeContext = {
            activeRoute: data.route || currentState.activeRoute,
            alternativeRoutes: data.alternative_routes || currentState.alternativeRoutes,
          }
          return {
            ...executeMapActions(data.map_actions, currentState, routeContext).state,
            isMapVisible: true,
          }
        })
      }

      setMapState((state) => ({ ...state, isMapVisible: true }))
      return null
    } catch (requestError) {
      if (currentRequest !== requestId.current) return null
      setLastFailedMessage(content)
      setError(requestError)
      return null
    } finally {
      if (currentRequest === requestId.current) setIsLoading(false)
    }
  }

  async function retryLastMessage() {
    if (lastFailedMessage) {
      await sendMessage(lastFailedMessage)
    }
  }

  async function clearConversation() {
    setIsLoading(true)
    setError(null)
    try {
      await clearChatHistory(sessionId)
      clearMessages()
    } catch (requestError) {
      setError(requestError)
    } finally {
      setIsLoading(false)
    }
  }

  return {
    sessionId,
    messages,
    isLoading,
    error,
    sendMessage,
    retryLastMessage,
    clearConversation,
  }
}

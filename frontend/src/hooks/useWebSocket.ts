import { useEffect, useRef, useCallback } from 'react'
import { useAppStore } from '../store'
import type { Observation, WhereisObject } from '../types'

const WS_URL = `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/ws`
const RECONNECT_DELAY_MS = 3000
const MAX_RECONNECT_ATTEMPTS = 10

interface WsMessage {
  type: string
  payload: unknown
}

interface ObservationEvent {
  observation: Observation
  object: WhereisObject
}

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectAttempts = useRef(0)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const unmounted = useRef(false)

  const setWsConnected = useAppStore((s) => s.setWsConnected)
  const addObservation = useAppStore((s) => s.addObservation)
  const upsertObject = useAppStore((s) => s.upsertObject)
  const updateObjectVisibility = useAppStore((s) => s.updateObjectVisibility)

  const connect = useCallback(() => {
    if (unmounted.current) return
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) return

    try {
      const ws = new WebSocket(WS_URL)
      wsRef.current = ws

      ws.onopen = () => {
        reconnectAttempts.current = 0
        setWsConnected(true)
        console.log('[WS] Connected')
      }

      ws.onmessage = (event) => {
        try {
          const msg: WsMessage = JSON.parse(event.data as string)
          handleMessage(msg)
        } catch {
          // ignore malformed messages
        }
      }

      ws.onclose = () => {
        setWsConnected(false)
        console.log('[WS] Disconnected')
        scheduleReconnect()
      }

      ws.onerror = (err) => {
        console.warn('[WS] Error', err)
        ws.close()
      }
    } catch (err) {
      console.warn('[WS] Could not create WebSocket', err)
      scheduleReconnect()
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const scheduleReconnect = useCallback(() => {
    if (unmounted.current) return
    if (reconnectAttempts.current >= MAX_RECONNECT_ATTEMPTS) {
      console.warn('[WS] Max reconnect attempts reached')
      return
    }
    reconnectAttempts.current += 1
    const delay = RECONNECT_DELAY_MS * Math.min(reconnectAttempts.current, 5)
    console.log(`[WS] Reconnecting in ${delay}ms (attempt ${reconnectAttempts.current})`)
    reconnectTimer.current = setTimeout(connect, delay)
  }, [connect])

  const handleMessage = useCallback(
    (msg: WsMessage) => {
      switch (msg.type) {
        case 'observation': {
          const payload = msg.payload as ObservationEvent
          if (payload.observation) addObservation(payload.observation)
          if (payload.object) upsertObject(payload.object)
          break
        }
        case 'object_update': {
          const obj = msg.payload as WhereisObject
          upsertObject(obj)
          break
        }
        case 'visibility_change': {
          const { object_id, visible } = msg.payload as { object_id: string; visible: boolean }
          updateObjectVisibility(object_id, visible)
          break
        }
        default:
          break
      }
    },
    [addObservation, upsertObject, updateObjectVisibility],
  )

  const sendMessage = useCallback((data: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data))
    }
  }, [])

  useEffect(() => {
    unmounted.current = false
    connect()
    return () => {
      unmounted.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
      setWsConnected(false)
    }
  }, [connect, setWsConnected])

  return { sendMessage }
}

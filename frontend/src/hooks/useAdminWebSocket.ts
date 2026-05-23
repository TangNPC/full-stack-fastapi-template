import { useCallback, useEffect, useRef } from "react"

type MessageHandler = (data: any) => void

/**
 * Admin WebSocket hook — connects to the server, registers as admin,
 * and provides send/listen capabilities for real-time communication.
 */
export function useAdminWebSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const handlersRef = useRef<Map<string, Set<MessageHandler>>>(new Map())
  const clientListRef = useRef<any[]>([])

  const connect = useCallback(() => {
    const apiBase = import.meta.env.VITE_API_URL || ""
    let wsUrl: string
    if (apiBase) {
      // Derive WS URL from VITE_API_URL (e.g. http://localhost:8000 → ws://localhost:8000/api/v1/ws)
      const url = new URL(apiBase)
      url.protocol = url.protocol === "https:" ? "wss:" : "ws:"
      url.pathname = "/api/v1/ws"
      wsUrl = url.toString()
    } else {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:"
      const host = window.location.host
      wsUrl = `${protocol}//${host}/api/v1/ws`
    }

    const prev = wsRef.current
    if (prev) {
      prev.onclose = null
      prev.close()
    }

    const token = localStorage.getItem("access_token")
    const ws = new WebSocket(wsUrl)
    wsRef.current = ws

    ws.onopen = () => {
      ws.send(
        JSON.stringify({
          type: "ADMIN_REGISTER",
          clientId: `admin-${Date.now()}`,
          payload: token ? { token } : {},
        }),
      )
    }

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        const handlers = handlersRef.current.get(data.type)
        if (handlers) {
          handlers.forEach((fn) => fn(data))
        }
        // Also dispatch to wildcard "*" handlers
        const allHandlers = handlersRef.current.get("*")
        if (allHandlers) {
          allHandlers.forEach((fn) => fn(data))
        }
        if (data.type === "CLIENT_LIST") {
          clientListRef.current = data.data || []
        }
      } catch {
        // ignore parse errors
      }
    }

    ws.onclose = () => {
      setTimeout(connect, 3000)
    }
  }, [])

  useEffect(() => {
    connect()
    return () => {
      const ws = wsRef.current
      if (ws) {
        ws.onclose = null
        if (ws.readyState === WebSocket.OPEN) {
          ws.close()
        }
      }
    }
  }, [connect])

  const send = useCallback((data: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data))
      return true
    }
    return false
  }, [])

  const onMessage = useCallback((type: string, handler: MessageHandler) => {
    const handlers = handlersRef.current
    if (!handlers.has(type)) {
      handlers.set(type, new Set())
    }
    handlers.get(type)!.add(handler)
    return () => {
      handlers.get(type)?.delete(handler)
    }
  }, [])

  return { send, onMessage, wsRef }
}

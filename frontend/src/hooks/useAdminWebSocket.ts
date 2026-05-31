import { useCallback, useEffect, useRef } from "react"

type MessageHandler = (data: any) => void
type RemoteConfig = {
  serverUrl: string
  reconnectDelay: number
  maxReconnectAttempts: number
  heartbeatInterval: number
  useWss: boolean
  enabled: boolean
}

const LEGACY_DEFAULT_WS_URL = "ws://localhost:18081/api/v1/ws"

function getDefaultWebSocketUrl() {
  const apiBase = import.meta.env.VITE_API_URL || ""
  if (apiBase) {
    const url = new URL(apiBase)
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:"
    url.pathname = "/api/v1/ws"
    url.search = ""
    url.hash = ""
    return url.toString()
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:"
  return `${protocol}//${window.location.host}/api/v1/ws`
}

function normalizeWebSocketUrl(rawValue: string, useWss: boolean) {
  const trimmed = rawValue.trim()
  if (!trimmed) {
    return getDefaultWebSocketUrl()
  }

  try {
    if (/^https?:\/\//i.test(trimmed)) {
      const url = new URL(trimmed)
      url.protocol = useWss ? "wss:" : "ws:"
      url.pathname = "/api/v1/ws"
      url.search = ""
      url.hash = ""
      return url.toString()
    }

    if (/^wss?:\/\//i.test(trimmed)) {
      const url = new URL(trimmed)
      url.protocol = useWss ? "wss:" : "ws:"
      if (!url.pathname || url.pathname === "/") {
        url.pathname = "/api/v1/ws"
      }
      return url.toString()
    }
  } catch {
    return `${useWss ? "wss" : "ws"}://${trimmed.replace(/^\/+/, "")}/api/v1/ws`
  }

  return `${useWss ? "wss" : "ws"}://${trimmed.replace(/^\/+/, "")}/api/v1/ws`
}

function normalizePositiveInt(
  value: number,
  fallback: number,
  minimum = 1,
  maximum = Number.POSITIVE_INFINITY,
) {
  if (!Number.isFinite(value)) {
    return fallback
  }
  return Math.min(maximum, Math.max(minimum, Math.trunc(value)))
}

function getRemoteConfig(): RemoteConfig {
  const defaults = {
    serverUrl: getDefaultWebSocketUrl(),
    reconnectDelay: 5,
    maxReconnectAttempts: 10,
    heartbeatInterval: 30,
    useWss: getDefaultWebSocketUrl().startsWith("wss://"),
    enabled: true,
  }

  const saved = localStorage.getItem("xbot_remote_config")
  if (!saved) {
    return defaults
  }

  try {
    const parsed = JSON.parse(saved) as Partial<RemoteConfig>
    const savedServerUrl = parsed.serverUrl || ""
    const shouldReplaceServerUrl =
      !savedServerUrl || savedServerUrl === LEGACY_DEFAULT_WS_URL
    return {
      ...defaults,
      ...parsed,
      reconnectDelay: normalizePositiveInt(parsed.reconnectDelay ?? 5, 5),
      maxReconnectAttempts: normalizePositiveInt(
        parsed.maxReconnectAttempts ?? 10,
        10,
      ),
      heartbeatInterval: normalizePositiveInt(
        parsed.heartbeatInterval ?? 30,
        30,
        5,
      ),
      serverUrl: normalizeWebSocketUrl(
        shouldReplaceServerUrl ? defaults.serverUrl : savedServerUrl,
        parsed.useWss ?? defaults.useWss,
      ),
    }
  } catch {
    return defaults
  }
}

/**
 * Admin WebSocket hook — connects to the server, registers as admin,
 * and provides send/listen capabilities for real-time communication.
 */
export function useAdminWebSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const handlersRef = useRef<Map<string, Set<MessageHandler>>>(new Map())
  const clientListRef = useRef<any[]>([])
  const reconnectAttemptsRef = useRef(0)
  const reconnectTimerRef = useRef<number | null>(null)
  const heartbeatTimerRef = useRef<number | null>(null)

  const connect = useCallback(() => {
    const remoteConfig = getRemoteConfig()
    if (!remoteConfig.enabled) {
      const prev = wsRef.current
      if (prev) {
        prev.onclose = null
        prev.close()
        wsRef.current = null
      }
      if (heartbeatTimerRef.current) {
        window.clearInterval(heartbeatTimerRef.current)
        heartbeatTimerRef.current = null
      }
      return
    }

    const wsUrl = normalizeWebSocketUrl(
      remoteConfig.serverUrl || getDefaultWebSocketUrl(),
      remoteConfig.useWss,
    )

    const prev = wsRef.current
    if (prev) {
      prev.onclose = null
      prev.close()
    }
    if (heartbeatTimerRef.current) {
      window.clearInterval(heartbeatTimerRef.current)
      heartbeatTimerRef.current = null
    }

    const token = localStorage.getItem("access_token")
    const ws = new WebSocket(wsUrl)
    wsRef.current = ws

    ws.onopen = () => {
      reconnectAttemptsRef.current = 0
      ws.send(
        JSON.stringify({
          type: "ADMIN_REGISTER",
          clientId: `admin-${Date.now()}`,
          payload: token ? { token } : {},
        }),
      )
      heartbeatTimerRef.current = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "HEARTBEAT" }))
        }
      }, Math.max(5, remoteConfig.heartbeatInterval) * 1000)
    }

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        const handlers = handlersRef.current.get(data.type)
        if (handlers) {
          handlers.forEach((fn) => {
            fn(data)
          })
        }
        // Also dispatch to wildcard "*" handlers
        const allHandlers = handlersRef.current.get("*")
        if (allHandlers) {
          allHandlers.forEach((fn) => {
            fn(data)
          })
        }
        if (data.type === "CLIENT_LIST") {
          clientListRef.current = data.data || []
        }
      } catch {
        // ignore parse errors
      }
    }

    ws.onclose = () => {
      if (heartbeatTimerRef.current) {
        window.clearInterval(heartbeatTimerRef.current)
        heartbeatTimerRef.current = null
      }
      if (!getRemoteConfig().enabled) {
        return
      }
      reconnectAttemptsRef.current += 1
      if (reconnectAttemptsRef.current > remoteConfig.maxReconnectAttempts) {
        return
      }
      reconnectTimerRef.current = window.setTimeout(
        connect,
        Math.max(1, remoteConfig.reconnectDelay) * 1000,
      )
    }
  }, [])

  useEffect(() => {
    connect()
    const handleStorage = (event: StorageEvent) => {
      if (event.key === "xbot_remote_config") {
        reconnectAttemptsRef.current = 0
        connect()
      }
    }
    window.addEventListener("storage", handleStorage)
    return () => {
      window.removeEventListener("storage", handleStorage)
      if (reconnectTimerRef.current) {
        window.clearTimeout(reconnectTimerRef.current)
        reconnectTimerRef.current = null
      }
      if (heartbeatTimerRef.current) {
        window.clearInterval(heartbeatTimerRef.current)
        heartbeatTimerRef.current = null
      }
      const ws = wsRef.current
      if (ws) {
        ws.onclose = null
        if (
          ws.readyState === WebSocket.OPEN ||
          ws.readyState === WebSocket.CONNECTING
        ) {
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

import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"

const LEGACY_DEFAULT_WS_URL = "ws://localhost:18081/api/v1/ws"

type RemoteConfig = {
  serverUrl: string
  reconnectDelay: number
  maxReconnectAttempts: number
  heartbeatInterval: number
  useWss: boolean
  enabled: boolean
}

export const Route = createFileRoute("/_layout/system-settings")({
  component: SystemSettings,
  beforeLoad: async () => {
    await requirePermission("settings")
  },
  head: () => ({ meta: [{ title: "系统设置 - XbotProject" }] }),
})

function getDefaultWebSocketUrl() {
  const apiBase = import.meta.env.VITE_API_URL || ""

  if (apiBase) {
    try {
      const url = new URL(apiBase)
      url.protocol = url.protocol === "https:" ? "wss:" : "ws:"
      url.pathname = "/api/v1/ws"
      url.search = ""
      url.hash = ""
      return url.toString()
    } catch {
      /* fall through to current host */
    }
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:"
  return `${protocol}//${window.location.host}/api/v1/ws`
}

function getDefaultConfig(): RemoteConfig {
  const serverUrl = getDefaultWebSocketUrl()
  return {
    serverUrl,
    reconnectDelay: 5,
    maxReconnectAttempts: 10,
    heartbeatInterval: 30,
    useWss: serverUrl.startsWith("wss://"),
    enabled: true,
  }
}

function SystemSettings() {
  const toast = useCustomToast()
  const [config, setConfig] = useState(() => {
    const defaults = getDefaultConfig()
    const saved = localStorage.getItem("xbot_remote_config")
    if (saved) {
      try {
        const parsed = JSON.parse(saved) as Partial<RemoteConfig>
        const savedServerUrl = parsed.serverUrl || ""
        const shouldReplaceServerUrl =
          !savedServerUrl || savedServerUrl === LEGACY_DEFAULT_WS_URL
        return {
          ...defaults,
          ...parsed,
          serverUrl: shouldReplaceServerUrl
            ? defaults.serverUrl
            : savedServerUrl,
        }
      } catch {
        /* ignore */
      }
    }
    return defaults
  })
  const defaultServerUrl = getDefaultWebSocketUrl()

  const handleSave = () => {
    localStorage.setItem("xbot_remote_config", JSON.stringify(config))
    toast.showSuccessToast?.("配置已保存")
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">系统设置</h1>
        <p className="text-muted-foreground">系统配置与全局参数管理</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>远程连接配置</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="serverUrl">WebSocket 服务器地址</Label>
            <Input
              id="serverUrl"
              value={config.serverUrl}
              onChange={(e) =>
                setConfig({ ...config, serverUrl: e.target.value })
              }
              placeholder={defaultServerUrl}
            />
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div className="grid gap-2">
              <Label htmlFor="reconnectDelay">重连延迟 (秒)</Label>
              <Input
                id="reconnectDelay"
                type="number"
                value={config.reconnectDelay}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    reconnectDelay: Number(e.target.value),
                  })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="maxReconnect">最大重连次数</Label>
              <Input
                id="maxReconnect"
                type="number"
                value={config.maxReconnectAttempts}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    maxReconnectAttempts: Number(e.target.value),
                  })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="heartbeat">心跳间隔 (秒)</Label>
              <Input
                id="heartbeat"
                type="number"
                value={config.heartbeatInterval}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    heartbeatInterval: Number(e.target.value),
                  })
                }
              />
            </div>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <Switch
                id="useWss"
                checked={config.useWss}
                onCheckedChange={(v) => setConfig({ ...config, useWss: v })}
              />
              <Label htmlFor="useWss">使用 WSS 加密连接</Label>
            </div>
            <div className="flex items-center gap-2">
              <Switch
                id="enabled"
                checked={config.enabled}
                onCheckedChange={(v) => setConfig({ ...config, enabled: v })}
              />
              <Label htmlFor="enabled">启用远程连接</Label>
            </div>
          </div>
          <Button onClick={handleSave} className="w-fit">
            保存配置
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>系统信息</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <span className="text-muted-foreground">版本</span>
              <p className="font-medium">1.0.0</p>
            </div>
            <div>
              <span className="text-muted-foreground">前端端口</span>
              <p className="font-medium">5174</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

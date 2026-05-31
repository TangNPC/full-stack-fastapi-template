import { useMutation, useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"
import {
  getScreenshotSettings,
  updateScreenshotSettings,
} from "@/lib/system-settings"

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

function getDefaultRemoteConfig(): RemoteConfig {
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

function SystemSettings() {
  const toast = useCustomToast()
  const [jpegQuality, setJpegQuality] = useState("96")
  const [remoteConfig, setRemoteConfig] = useState(() => {
    const defaults = getDefaultRemoteConfig()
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
        /* ignore invalid local config */
      }
    }
    return defaults
  })

  const {
    data: screenshotSettings,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["system-settings", "screenshot"],
    queryFn: getScreenshotSettings,
  })

  useEffect(() => {
    if (screenshotSettings) {
      setJpegQuality(String(screenshotSettings.jpeg_quality))
    }
  }, [screenshotSettings])

  const saveMutation = useMutation({
    mutationFn: (quality: number) => updateScreenshotSettings(quality),
    onSuccess: async (data) => {
      setJpegQuality(String(data.jpeg_quality))
      toast.showSuccessToast?.("截图质量已保存")
      await refetch()
    },
    onError: (error) => {
      toast.showErrorToast(String(error))
    },
  })

  const handleSaveRemoteConfig = () => {
    const normalizedConfig = {
      ...remoteConfig,
      reconnectDelay: normalizePositiveInt(remoteConfig.reconnectDelay, 5),
      maxReconnectAttempts: normalizePositiveInt(
        remoteConfig.maxReconnectAttempts,
        10,
      ),
      heartbeatInterval: normalizePositiveInt(
        remoteConfig.heartbeatInterval,
        30,
        5,
      ),
      serverUrl: normalizeWebSocketUrl(
        remoteConfig.serverUrl,
        remoteConfig.useWss,
      ),
    }
    setRemoteConfig(normalizedConfig)
    localStorage.setItem("xbot_remote_config", JSON.stringify(normalizedConfig))
    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "xbot_remote_config",
        newValue: JSON.stringify(normalizedConfig),
      }),
    )
    toast.showSuccessToast?.("远程连接配置已保存")
  }

  const handleSave = () => {
    const quality = Number(jpegQuality)
    if (!Number.isInteger(quality) || quality < 1 || quality > 100) {
      toast.showErrorToast("JPEG 质量必须是 1 到 100 的整数")
      return
    }
    saveMutation.mutate(quality)
  }

  return (
    <div className="xbot-page">
      <div className="xbot-page-header">
        <h1 className="xbot-page-title">系统设置</h1>
        <p className="xbot-page-description">系统配置与全局参数管理</p>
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
              value={remoteConfig.serverUrl}
              onChange={(e) =>
                setRemoteConfig({
                  ...remoteConfig,
                  serverUrl: e.target.value,
                })
              }
              placeholder={getDefaultWebSocketUrl()}
            />
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="grid gap-2">
              <Label htmlFor="reconnectDelay">重连延迟 (秒)</Label>
              <Input
                id="reconnectDelay"
                type="number"
                value={remoteConfig.reconnectDelay}
                onChange={(e) =>
                  setRemoteConfig({
                    ...remoteConfig,
                    reconnectDelay: normalizePositiveInt(
                      Number(e.target.value),
                      remoteConfig.reconnectDelay,
                    ),
                  })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="maxReconnect">最大重连次数</Label>
              <Input
                id="maxReconnect"
                type="number"
                value={remoteConfig.maxReconnectAttempts}
                onChange={(e) =>
                  setRemoteConfig({
                    ...remoteConfig,
                    maxReconnectAttempts: normalizePositiveInt(
                      Number(e.target.value),
                      remoteConfig.maxReconnectAttempts,
                    ),
                  })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="heartbeat">心跳间隔 (秒)</Label>
              <Input
                id="heartbeat"
                type="number"
                value={remoteConfig.heartbeatInterval}
                onChange={(e) =>
                  setRemoteConfig({
                    ...remoteConfig,
                    heartbeatInterval: normalizePositiveInt(
                      Number(e.target.value),
                      remoteConfig.heartbeatInterval,
                      5,
                    ),
                  })
                }
              />
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2">
              <Switch
                id="useWss"
                checked={remoteConfig.useWss}
                onCheckedChange={(checked) =>
                  setRemoteConfig({
                    ...remoteConfig,
                    useWss: checked,
                    serverUrl: normalizeWebSocketUrl(
                      remoteConfig.serverUrl,
                      checked,
                    ),
                  })
                }
              />
              <Label htmlFor="useWss">使用 WSS 加密连接</Label>
            </div>
            <div className="flex items-center gap-2">
              <Switch
                id="enabled"
                checked={remoteConfig.enabled}
                onCheckedChange={(checked) =>
                  setRemoteConfig({ ...remoteConfig, enabled: checked })
                }
              />
              <Label htmlFor="enabled">启用远程连接</Label>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Button onClick={handleSaveRemoteConfig} className="w-fit">
              保存远程配置
            </Button>
            <p className="text-sm text-muted-foreground">
              这部分仍然是当前浏览器本地配置，不是服务器全局配置。
            </p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>终端截图</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:max-w-md">
          <div className="grid gap-2">
            <Label htmlFor="jpegQuality">JPEG 质量</Label>
            <Input
              id="jpegQuality"
              type="number"
              min={1}
              max={100}
              step={1}
              value={jpegQuality}
              onChange={(e) => setJpegQuality(e.target.value)}
              disabled={isLoading || saveMutation.isPending}
            />
            <p className="text-sm text-muted-foreground">
              服务器会把这个值下发给终端客户端，用于截图 JPG 编码质量。
              数值越高越清晰，也越占带宽。
            </p>
            {screenshotSettings?.updated_at ? (
              <p className="text-xs text-muted-foreground">
                最近更新：
                {new Date(screenshotSettings.updated_at).toLocaleString(
                  "zh-CN",
                  { hour12: false },
                )}
              </p>
            ) : null}
          </div>
          <div className="flex items-center gap-3">
            <Button
              onClick={handleSave}
              disabled={isLoading || saveMutation.isPending}
            >
              {saveMutation.isPending ? "保存中..." : "保存设置"}
            </Button>
            <Button
              variant="outline"
              onClick={() => void refetch()}
              disabled={isLoading || saveMutation.isPending}
            >
              刷新
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>系统信息</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 text-sm md:grid-cols-2">
            <div>
              <span className="text-muted-foreground">版本</span>
              <p className="font-medium">1.0.0</p>
            </div>
            <div>
              <span className="text-muted-foreground">前端端口</span>
              <p className="font-medium">5173</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

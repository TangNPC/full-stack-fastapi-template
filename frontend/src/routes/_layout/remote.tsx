import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import {
  Check,
  ChevronsUpDown,
  Copy,
  Delete,
  FileText,
  Expand,
  Image,
  Eraser,
  Key,
  LayoutGrid,
  LayoutList,
  Loader2,
  MessageSquare,
  Minimize,
  Monitor,
  MousePointerClick,
  Plus,
  RefreshCw,
  Search,
  Send,
  Square,
  ToggleLeft,
  ToggleRight,
  Trash2,
  Unlink,
  X,
} from "lucide-react"
import {
  startTransition,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react"

import {
  type ClientExecutionLogPublic,
  type ClientExecutionPublic,
  DefaultService,
  type DispatchCommandIn,
  type TerminalClientInfo,
  type TerminalTokenPublic,
  TerminalTokensService,
  UtilsService,
  type WinrobotApp,
  WinrobotService,
} from "@/client"
import {
  ExecutionLogDialog,
  getLogLevel,
} from "@/components/execution-log-dialog"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { useAdminWebSocket } from "@/hooks/useAdminWebSocket"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"
import { cn } from "@/lib/utils"
import { extractErrorMessage } from "@/utils"

const POLL_INTERVAL = 5000
const HISTORY_LOG_PAGE_SIZE = 500
const HISTORY_LOG_REFRESH_INTERVAL = 3000
const DETAIL_SCREENSHOT_REFRESH_INTERVAL = 200
const PREVIEW_SCREENSHOT_REFRESH_INTERVAL = 2000
const PREVIEW_SCREENSHOT_TIMEOUT = 3000
const DETAIL_SCREENSHOT_TIMEOUT = 15000
const PREVIEW_SCREENSHOT_JPEG_QUALITY = 25
const PREVIEW_SCREENSHOT_MAX_WIDTH = 480
const DISPATCH_APP_HISTORY_KEY = "xbot_dispatch_app_history"
const DISPATCH_APP_HISTORY_LIMIT = 5

type DispatchAppHistoryItem = {
  value: string
  label: string
}

function formatDateTime(
  value: string | null | undefined,
  timeZone: string | undefined,
) {
  if (!value) return "-"
  return new Date(value).toLocaleString("zh-CN", {
    hour12: false,
    timeZone,
  })
}

function formatDuration(seconds: number | null | undefined) {
  if (seconds == null) return "-"
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  const remainSeconds = seconds % 60
  if (minutes < 60) return `${minutes}m ${remainSeconds}s`
  const hours = Math.floor(minutes / 60)
  const remainMinutes = minutes % 60
  return `${hours}h ${remainMinutes}m`
}

function formatParams(params: Record<string, unknown> | undefined) {
  if (!params || Object.keys(params).length === 0) return "-"
  try {
    return JSON.stringify(params)
  } catch {
    return "-"
  }
}

function normalizeDispatchAppHistoryItem(
  item: unknown,
): DispatchAppHistoryItem | null {
  if (!item || typeof item !== "object") return null
  const record = item as Record<string, unknown>
  const value = String(record.value ?? record.appId ?? "").trim()
  const label = String(record.label ?? record.appName ?? value).trim()
  if (!value) return null
  return { value, label: label || value }
}

function getDispatchAppHistory(clientId: string) {
  try {
    const raw = localStorage.getItem(DISPATCH_APP_HISTORY_KEY)
    const parsed = raw ? JSON.parse(raw) : {}
    const history = parsed?.[clientId]
    if (!Array.isArray(history)) return []
    return history
      .map(normalizeDispatchAppHistoryItem)
      .filter((item): item is DispatchAppHistoryItem => item !== null)
      .slice(0, DISPATCH_APP_HISTORY_LIMIT)
  } catch {
    return []
  }
}

function saveDispatchAppHistoryItem(
  clientId: string,
  item: DispatchAppHistoryItem,
) {
  const normalizedItem = normalizeDispatchAppHistoryItem(item)
  if (!normalizedItem) return getDispatchAppHistory(clientId)

  try {
    const raw = localStorage.getItem(DISPATCH_APP_HISTORY_KEY)
    const parsed = raw ? JSON.parse(raw) : {}
    const current = getDispatchAppHistory(clientId)
    const next = [
      normalizedItem,
      ...current.filter((historyItem) => historyItem.value !== normalizedItem.value),
    ].slice(0, DISPATCH_APP_HISTORY_LIMIT)

    localStorage.setItem(
      DISPATCH_APP_HISTORY_KEY,
      JSON.stringify({ ...parsed, [clientId]: next }),
    )
    return next
  } catch {
    return [normalizedItem]
  }
}

function deleteDispatchAppHistoryItem(clientId: string, value: string) {
  const normalizedValue = value.trim()
  try {
    const raw = localStorage.getItem(DISPATCH_APP_HISTORY_KEY)
    const parsed = raw ? JSON.parse(raw) : {}
    const current = getDispatchAppHistory(clientId)
    const next = current.filter((item) => item.value !== normalizedValue)

    localStorage.setItem(
      DISPATCH_APP_HISTORY_KEY,
      JSON.stringify({ ...parsed, [clientId]: next }),
    )
    return next.slice(0, DISPATCH_APP_HISTORY_LIMIT)
  } catch {
    return []
  }
}

type ClientExecution = ClientExecutionPublic
type ClientExecutionLog = ClientExecutionLogPublic
type ClientExecutionLogWindow = {
  logs: ClientExecutionLog[]
  total: number
  window_start: number
  window_end: number
  has_more_before: boolean
  has_more_after: boolean
}
type ClientExecutionLogSearchMatch = {
  id: number
  execution_id: number
  position: number
  created_at?: string | null
}
type ClientExecutionLogSearchResponse = {
  query: string
  total_logs: number
  total_matches: number
  matches: ClientExecutionLogSearchMatch[]
}

type ScreenshotResponsePayload = {
  success?: boolean
  imageBase64?: string
  mimeType?: string
  error?: string
  capturedAt?: number
  profile?: string
  width?: number
  height?: number
}

type RemotePointerPayload = {
  success?: boolean
  error?: string
  action?: string
  button?: string
  x?: number
  y?: number
}

type RemoteTextPayload = {
  success?: boolean
  error?: string
  textLength?: number
}

type RemoteKeyPayload = {
  success?: boolean
  error?: string
  action?: string
  count?: number
}

type TerminalScreenshotPreview = {
  imageSrc: string | null
  capturedAt: number | null
  width: number | null
  height: number | null
  loading: boolean
  error: string | null
}

type ShadowBotResult = {
  success?: boolean
  message?: string
  robotName?: string
  logSize?: string
  lastLog?: string
  exitCode?: number
  taskLog?: string
  error?: string
}

type LogLevelFilter = "all" | "debug" | "info" | "warn" | "error"

function getExecutionStatusVariant(status: string) {
  switch (status) {
    case "success":
      return "secondary" as const
    case "failed":
      return "destructive" as const
    default:
      return "default" as const
  }
}

function getTerminalDisplayName(terminal: any) {
  return (
    terminal.clientName ||
    terminal.tokenName ||
    terminal.hostname ||
    terminal.clientId ||
    terminal.id
  )
}

function isTerminalRunning(terminal: any) {
  if (terminal.status === "offline") return false
  return (
    terminal.engineStatus?.status === "running" ||
    (terminal.lastLogTime && Date.now() / 1000 - terminal.lastLogTime < 10)
  )
}

function getTerminalStatusText(terminal: any) {
  if (terminal.status === "offline") return "离线"
  return isTerminalRunning(terminal) ? "运行中" : "空闲"
}

function mergeTerminalList(
  terminals: TerminalClientInfo[],
  tokens: TerminalTokenPublic[],
): TerminalClientInfo[] {
  const merged = new Map<string, TerminalClientInfo>()

  terminals.forEach((terminal) => {
    const clientId = terminal.clientId || (terminal as any).id
    if (!clientId) return
    merged.set(clientId, terminal)
  })

  tokens.forEach((token) => {
    if (!token.bind_machine) return

    const existing = merged.get(token.bind_machine)
    if (existing) {
      merged.set(token.bind_machine, {
        ...existing,
        tokenName: (existing as any).tokenName || token.name,
        tokenValue: (existing as any).tokenValue || token.token,
      } as TerminalClientInfo)
      return
    }

    merged.set(token.bind_machine, {
      clientId: token.bind_machine,
      clientName: "",
      hostname: token.bind_machine,
      os: "",
      version: "",
      ip: "",
      tokenName: token.name,
      tokenValue: token.token,
      status: "offline",
      lastHeartbeat: token.last_used_at
        ? new Date(token.last_used_at).getTime() / 1000
        : null,
      lastLogTime: null,
      engineStatus: null,
    } as TerminalClientInfo)
  })

  return Array.from(merged.values()).sort((a, b) => {
    const aOnline = a.status !== "offline"
    const bOnline = b.status !== "offline"
    if (aOnline !== bOnline) {
      return aOnline ? -1 : 1
    }
    return getTerminalDisplayName(a).localeCompare(getTerminalDisplayName(b))
  })
}

function getTerminalStatusBadgeClassName(isRunning: boolean) {
  return isRunning
    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
    : "border-border bg-secondary text-secondary-foreground"
}

function parseShadowBotResult(value: string | null | undefined) {
  if (!value) return null
  try {
    const parsed = JSON.parse(value) as ShadowBotResult
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      ("success" in parsed || "exitCode" in parsed || "taskLog" in parsed)
    ) {
      return parsed
    }
  } catch {}
  return null
}

async function fetchExecutionLogWindow(
  executionId: number,
  skip?: number,
  limit = HISTORY_LOG_PAGE_SIZE,
): Promise<ClientExecutionLogWindow> {
  const token = localStorage.getItem("access_token") || ""
  const apiBase = import.meta.env.VITE_API_URL || window.location.origin
  const url = new URL(`/api/v1/remote/executions/${executionId}/logs`, apiBase)
  url.searchParams.set("limit", String(limit))
  if (typeof skip === "number") {
    url.searchParams.set("skip", String(skip))
  }

  const response = await fetch(url.toString(), {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  })
  if (!response.ok) {
    throw new Error(`加载日志失败 (${response.status})`)
  }
  return (await response.json()) as ClientExecutionLogWindow
}

async function searchExecutionLogs(
  executionId: number,
  query: string,
): Promise<ClientExecutionLogSearchResponse> {
  const token = localStorage.getItem("access_token") || ""
  const apiBase = import.meta.env.VITE_API_URL || window.location.origin
  const url = new URL(
    `/api/v1/remote/executions/${executionId}/logs/search`,
    apiBase,
  )
  url.searchParams.set("query", query)
  url.searchParams.set("limit", "200")

  const response = await fetch(url.toString(), {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  })
  if (!response.ok) {
    throw new Error(`搜索日志失败 (${response.status})`)
  }
  return (await response.json()) as ClientExecutionLogSearchResponse
}

function ExecutionResultCell({ execution }: { execution: ClientExecution }) {
  const rawResult = execution.result_message || execution.extra_info || ""
  const parsed = parseShadowBotResult(rawResult)

  if (!parsed) {
    return (
      <div
        className="truncate text-xs text-muted-foreground"
        title={rawResult || "-"}
      >
        {rawResult || "-"}
      </div>
    )
  }

  const isSuccess = parsed.success !== false
  const summary =
    parsed.error ||
    parsed.taskLog ||
    parsed.message ||
    (isSuccess ? "执行完成" : "执行失败")
  const meta = [
    parsed.exitCode !== undefined ? `exitCode=${parsed.exitCode}` : null,
    parsed.logSize ? `日志 ${parsed.logSize}` : null,
    parsed.robotName && parsed.robotName !== "-" ? parsed.robotName : null,
  ]
    .filter(Boolean)
    .join(" · ")
  const title = [summary, meta, parsed.lastLog, rawResult]
    .filter(Boolean)
    .join("\n")

  return (
    <div
      className="flex min-w-0 items-center gap-2 text-xs leading-5"
      title={title}
    >
      <span
        className={cn(
          "size-2 shrink-0 rounded-full",
          isSuccess ? "bg-primary" : "bg-destructive",
        )}
      />
      <span className="shrink-0 text-muted-foreground">
        {isSuccess ? "成功" : "失败"}
      </span>
      <span
        className={cn(
          "truncate",
          isSuccess ? "text-muted-foreground" : "font-medium text-destructive",
        )}
      >
        {summary}
      </span>
    </div>
  )
}

function ScreenshotPreviewDialog({
  open,
  onOpenChange,
  onDispatch,
  onRefresh,
  onRemoteClick,
  onRemoteClickModeChange,
  onRemoteTextSend,
  onRemoteKeySend,
  terminalName,
  imageSrc,
  capturedAt,
  imageWidth,
  imageHeight,
  isLoading,
  remoteClickEnabled,
  remoteClickPending,
  remoteTextPending,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onDispatch: (portalContainer?: HTMLElement | null) => void
  onRefresh: () => void
  onRemoteClick: (point: { x: number; y: number }) => void
  onRemoteClickModeChange: (enabled: boolean) => void
  onRemoteTextSend: (text: string) => boolean
  onRemoteKeySend: (action: "backspace" | "clear") => boolean
  terminalName: string
  imageSrc: string | null
  capturedAt: number | null
  imageWidth: number | null
  imageHeight: number | null
  isLoading: boolean
  remoteClickEnabled: boolean
  remoteClickPending: boolean
  remoteTextPending: boolean
}) {
  const [viewerScale, setViewerScale] = useState(1)
  const [viewerOffset, setViewerOffset] = useState({ x: 0, y: 0 })
  const [isDragging, setIsDragging] = useState(false)
  const [isRemoteClickMode, setIsRemoteClickMode] = useState(false)
  const [isRemoteTextPanelOpen, setIsRemoteTextPanelOpen] = useState(false)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [remoteTextValue, setRemoteTextValue] = useState("")
  const dragStartRef = useRef<{
    x: number
    y: number
    offsetX: number
    offsetY: number
  } | null>(null)
  const imageRef = useRef<HTMLImageElement | null>(null)
  const dialogContentRef = useRef<HTMLDivElement | null>(null)
  const remoteTextInputRef = useRef<HTMLInputElement | null>(null)
  const pointerMovedRef = useRef(false)

  useEffect(() => {
    if (!open) {
      setViewerScale(1)
      setViewerOffset({ x: 0, y: 0 })
      setIsDragging(false)
      setIsRemoteClickMode(false)
      setIsRemoteTextPanelOpen(false)
      setRemoteTextValue("")
      dragStartRef.current = null
      pointerMovedRef.current = false
    }
  }, [open])

  useEffect(() => {
    if (!open || !isRemoteTextPanelOpen) return
    const timer = window.setTimeout(() => {
      remoteTextInputRef.current?.focus()
    }, 0)
    return () => window.clearTimeout(timer)
  }, [isRemoteTextPanelOpen, open])

  useEffect(() => {
    if (!remoteClickEnabled) {
      setIsRemoteClickMode(false)
    }
  }, [remoteClickEnabled])

  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(document.fullscreenElement === dialogContentRef.current)
    }

    document.addEventListener("fullscreenchange", handleFullscreenChange)
    return () => {
      document.removeEventListener("fullscreenchange", handleFullscreenChange)
    }
  }, [])

  useEffect(() => {
    onRemoteClickModeChange(open && isRemoteClickMode && remoteClickEnabled)
  }, [isRemoteClickMode, onRemoteClickModeChange, open, remoteClickEnabled])

  const handleViewerWheel = useCallback(
    (event: React.WheelEvent<HTMLDivElement>) => {
      event.preventDefault()
      const delta = event.deltaY < 0 ? 0.12 : -0.12
      setViewerScale((current) => {
        const next = Math.min(
          4,
          Math.max(0.5, Number((current + delta).toFixed(2))),
        )
        if (next <= 1) {
          setViewerOffset({ x: 0, y: 0 })
        }
        return next
      })
    },
    [],
  )

  const handlePointerDown = useCallback(
    (event: React.PointerEvent<HTMLDivElement>) => {
      if (isRemoteClickMode || viewerScale <= 1) return
      setIsDragging(true)
      pointerMovedRef.current = false
      dragStartRef.current = {
        x: event.clientX,
        y: event.clientY,
        offsetX: viewerOffset.x,
        offsetY: viewerOffset.y,
      }
    },
    [isRemoteClickMode, viewerOffset.x, viewerOffset.y, viewerScale],
  )

  const handlePointerMove = useCallback(
    (event: React.PointerEvent<HTMLDivElement>) => {
      if (!dragStartRef.current || viewerScale <= 1) return
      const dx = event.clientX - dragStartRef.current.x
      const dy = event.clientY - dragStartRef.current.y
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
        pointerMovedRef.current = true
      }
      setViewerOffset({
        x: dragStartRef.current.offsetX + dx,
        y: dragStartRef.current.offsetY + dy,
      })
    },
    [viewerScale],
  )

  const handlePointerUp = useCallback(() => {
    setIsDragging(false)
    dragStartRef.current = null
  }, [])

  const handleRemoteViewerClick = useCallback(
    (event: React.MouseEvent<HTMLDivElement>) => {
      if (
        !isRemoteClickMode ||
        !imageRef.current ||
        pointerMovedRef.current
      ) {
        return
      }

      const imageRect = imageRef.current.getBoundingClientRect()
      if (imageRect.width <= 0 || imageRect.height <= 0) return
      const ratioX = (event.clientX - imageRect.left) / imageRect.width
      const ratioY = (event.clientY - imageRect.top) / imageRect.height
      if (ratioX < 0 || ratioX > 1 || ratioY < 0 || ratioY > 1) return

      const naturalWidth = imageWidth || imageRef.current.naturalWidth || imageRect.width
      const naturalHeight =
        imageHeight || imageRef.current.naturalHeight || imageRect.height
      onRemoteClick({
        x: Math.round(ratioX * naturalWidth),
        y: Math.round(ratioY * naturalHeight),
      })
    },
    [imageHeight, imageWidth, isRemoteClickMode, onRemoteClick],
  )

  const handleRemoteTextSubmit = useCallback(() => {
    if (!remoteTextValue.length) return
    const sent = onRemoteTextSend(remoteTextValue)
    if (sent) {
      setRemoteTextValue("")
    }
  }, [onRemoteTextSend, remoteTextValue])

  const handleRemoteKeySend = useCallback(
    (action: "backspace" | "clear") => {
      onRemoteKeySend(action)
    },
    [onRemoteKeySend],
  )

  const handleToggleFullscreen = useCallback(async () => {
    try {
      if (document.fullscreenElement === dialogContentRef.current) {
        await document.exitFullscreen()
        return
      }
      await dialogContentRef.current?.requestFullscreen()
    } catch {
      // ignore browser fullscreen failures
    }
  }, [])

  const remoteTextComposer = (
    <div className="pointer-events-none absolute inset-x-4 bottom-4 z-20 flex justify-center">
      <div
        className="pointer-events-auto flex items-center gap-2"
        onPointerDown={(event) => event.stopPropagation()}
        onClick={(event) => event.stopPropagation()}
      >
        {isRemoteTextPanelOpen ? (
          <div className="flex w-full max-w-5xl flex-wrap items-center gap-2 rounded-2xl border border-border/70 bg-background/82 px-3 py-2 shadow-2xl backdrop-blur-md">
            <Input
              ref={remoteTextInputRef}
              value={remoteTextValue}
              onChange={(event) => setRemoteTextValue(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Escape") {
                  event.preventDefault()
                  setIsRemoteTextPanelOpen(false)
                  return
                }
                if (event.key !== "Enter" || event.nativeEvent.isComposing) {
                  return
                }
                event.preventDefault()
                handleRemoteTextSubmit()
              }}
              placeholder="输入内容后回车发送"
              className="h-9 min-w-48 flex-1 border-border/70 bg-background/70"
            />
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type="button"
                  variant="secondary"
                  size="icon"
                  className="size-8 shrink-0 rounded-xl"
                  onClick={() => handleRemoteKeySend("backspace")}
                >
                  <Delete className="size-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>退格</TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type="button"
                  variant="secondary"
                  size="icon"
                  className="size-8 shrink-0 rounded-xl"
                  onClick={() => handleRemoteKeySend("clear")}
                >
                  <Eraser className="size-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>清空</TooltipContent>
            </Tooltip>
            {remoteTextPending && (
              <span className="shrink-0 rounded-full border border-border/70 bg-background/60 px-2 py-1 text-xs text-muted-foreground">
                处理中...
              </span>
            )}
            <Button
              type="button"
              variant="secondary"
              size="icon"
              className="size-8 shrink-0 rounded-xl"
              disabled={!remoteTextValue.length}
              onClick={handleRemoteTextSubmit}
            >
              <Send className="size-4" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="size-8 shrink-0 rounded-xl"
              onClick={() => setIsRemoteTextPanelOpen(false)}
            >
              <X className="size-4" />
            </Button>
          </div>
        ) : (
          <>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type="button"
                  variant="secondary"
                  size="icon"
                  className="size-10 rounded-2xl border border-border/70 bg-background/82 shadow-2xl backdrop-blur-md"
                  onClick={() => onDispatch(dialogContentRef.current)}
                >
                  <Send className="size-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>下发应用</TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type="button"
                  variant="secondary"
                  size="icon"
                  className="size-10 rounded-2xl border border-border/70 bg-background/82 shadow-2xl backdrop-blur-md"
                  onClick={() => setIsRemoteTextPanelOpen(true)}
                >
                  <MessageSquare className="size-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>发送文本</TooltipContent>
            </Tooltip>
          </>
        )}
      </div>
    </div>
  )

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        ref={dialogContentRef}
        showCloseButton={false}
        className={cn(
          "fixed! inset-2! top-2! left-2! right-2! bottom-2! flex! h-auto! w-auto! max-h-none! max-w-none! translate-x-0! translate-y-0! items-center! justify-center! overflow-hidden rounded-2xl border-border/70 bg-[#101010] p-0 shadow-2xl sm:inset-4! sm:top-4! sm:left-4! sm:right-4! sm:bottom-4!",
          isFullscreen &&
            "inset-0! h-screen! w-screen! rounded-none! border-0! shadow-none!",
        )}
      >
        <DialogHeader className="sr-only">
          <DialogTitle>{terminalName || "远程终端截图"}</DialogTitle>
          <DialogDescription>查看远程终端截图预览。</DialogDescription>
        </DialogHeader>
        <div className="flex h-full w-full flex-col overflow-hidden rounded-[inherit]">
          {isLoading && !imageSrc ? (
            <div className="flex flex-1 items-center justify-center gap-2 bg-muted text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" />
              正在请求终端截图...
            </div>
          ) : imageSrc ? (
            <>
              <div
                className={cn(
                  "relative flex-1 overflow-hidden bg-muted",
                  isRemoteClickMode
                    ? "cursor-crosshair"
                    : viewerScale > 1
                    ? isDragging
                      ? "cursor-grabbing"
                      : "cursor-grab"
                    : "cursor-default",
                )}
                onWheel={handleViewerWheel}
                onPointerDown={handlePointerDown}
                onPointerMove={handlePointerMove}
                onPointerUp={handlePointerUp}
                onPointerLeave={handlePointerUp}
                onClick={handleRemoteViewerClick}
              >
                <div className="pointer-events-none absolute inset-x-3 top-3 z-20 flex items-start justify-between gap-3">
                  <div
                    className="pointer-events-auto min-w-0 rounded-2xl border border-border/70 bg-background/82 px-3 py-2 shadow-xl backdrop-blur-md"
                    onPointerDown={(event) => event.stopPropagation()}
                    onClick={(event) => event.stopPropagation()}
                  >
                    <div className="truncate text-sm font-medium">
                      {terminalName || "远程终端截图"}
                    </div>
                    <div className="mt-0.5 text-[11px] text-muted-foreground">
                      {capturedAt
                        ? new Date(capturedAt).toLocaleString("zh-CN", {
                            hour12: false,
                          })
                        : "截图预览"}
                    </div>
                  </div>

                  <div
                    className="pointer-events-auto flex max-w-[80%] flex-wrap items-center justify-end gap-2 rounded-2xl border border-border/70 bg-background/82 px-3 py-2 text-xs shadow-xl backdrop-blur-md"
                    onPointerDown={(event) => event.stopPropagation()}
                    onClick={(event) => event.stopPropagation()}
                  >
                    <span className="rounded-full border border-border/70 bg-background/60 px-2 py-1 text-muted-foreground">
                      缩放 {Math.round(viewerScale * 100)}%
                    </span>
                    <button
                      type="button"
                      className="rounded-full border border-border/70 bg-background/60 px-2 py-1 transition-colors hover:bg-accent"
                      onClick={onRefresh}
                    >
                      {isLoading ? "刷新中..." : "刷新截图"}
                    </button>
                    {isRemoteClickMode && (
                      <span className="rounded-full border border-primary/40 bg-primary/12 px-2 py-1 text-primary">
                        点击画面即可操作远端
                      </span>
                    )}
                    <button
                      type="button"
                      className={cn(
                        "inline-flex items-center gap-1 rounded-full border border-border/70 bg-background/60 px-2 py-1 transition-colors hover:bg-accent disabled:pointer-events-none disabled:opacity-50",
                        isRemoteClickMode &&
                          "border-primary bg-primary text-primary-foreground hover:bg-primary/90",
                      )}
                      disabled={!remoteClickEnabled}
                      onClick={() => {
                        pointerMovedRef.current = false
                        setIsRemoteClickMode((current) => !current)
                      }}
                    >
                      <MousePointerClick className="size-3" />
                      {isRemoteClickMode ? "远程点击开" : "远程点击"}
                    </button>
                    {remoteClickPending && isRemoteClickMode && (
                      <span className="rounded-full border border-border/70 bg-background/60 px-2 py-1 text-muted-foreground">
                        同步中...
                      </span>
                    )}
                    <button
                      type="button"
                      className="rounded-full border border-border/70 bg-background/60 px-2 py-1 transition-colors hover:bg-accent"
                      onClick={() => {
                        setViewerScale(1)
                        setViewerOffset({ x: 0, y: 0 })
                      }}
                    >
                      适应窗口
                    </button>
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 rounded-full border border-border/70 bg-background/60 px-2 py-1 transition-colors hover:bg-accent"
                      onClick={handleToggleFullscreen}
                    >
                      {isFullscreen ? (
                        <Minimize className="size-3" />
                      ) : (
                        <Expand className="size-3" />
                      )}
                      {isFullscreen ? "退出全屏" : "全屏"}
                    </button>
                    <button
                      type="button"
                      className="rounded-full border border-border/70 bg-background/60 px-2 py-1 transition-colors hover:bg-accent"
                      onClick={() =>
                        window.open(imageSrc, "_blank", "noopener,noreferrer")
                      }
                    >
                      打开原图
                    </button>
                    <button
                      type="button"
                      className="rounded-full border border-border/70 bg-background/60 px-2 py-1 transition-colors hover:bg-accent"
                      onClick={() => onOpenChange(false)}
                    >
                      关闭
                    </button>
                  </div>
                </div>

                <div className="flex h-full w-full items-center justify-center overflow-hidden">
                  <img
                    ref={imageRef}
                    src={imageSrc}
                    alt={`${terminalName} 截图大图预览`}
                    draggable={false}
                    className="max-h-full max-w-full select-none object-contain"
                    style={{
                      transform: `translate(${viewerOffset.x}px, ${viewerOffset.y}px) scale(${viewerScale})`,
                      transformOrigin: "center center",
                      transition: isDragging
                        ? "none"
                        : "transform 120ms ease-out",
                    }}
                  />
                </div>
              </div>
            </>
          ) : (
            <div className="flex flex-1 items-center justify-center bg-muted text-sm text-muted-foreground">
              暂无截图可显示
            </div>
          )}
          {remoteTextComposer}
        </div>
      </DialogContent>
    </Dialog>
  )
}

function TerminalActionButtons({
  onDispatch,
  onScreenshot,
  onLiveLog,
  onHistory,
  onStop,
  size = "icon",
  layout = "row",
}: {
  onDispatch: () => void
  onScreenshot: () => void
  onLiveLog: () => void
  onHistory: () => void
  onStop: () => void
  size?: "icon" | "sm"
  layout?: "row" | "grid"
}) {
  const buttonClassName = size === "icon" ? "size-8" : "h-8 px-2"
  const iconClassName = "size-3.5"
  const actionButtonClassName = cn(
    buttonClassName,
    layout === "grid" && "w-full",
  )

  return (
    <div
      className={cn(
        layout === "grid"
          ? "grid grid-cols-5 gap-1"
          : "flex flex-nowrap items-center gap-1",
      )}
    >
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size={size}
            className={actionButtonClassName}
            onClick={(event) => {
              event.stopPropagation()
              onDispatch()
            }}
          >
            <Send className={iconClassName} />
          </Button>
        </TooltipTrigger>
        <TooltipContent>下发应用</TooltipContent>
      </Tooltip>

      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size={size}
            className={actionButtonClassName}
            onClick={(event) => {
              event.stopPropagation()
              onScreenshot()
            }}
          >
            <Image className={iconClassName} />
          </Button>
        </TooltipTrigger>
        <TooltipContent>查看截图</TooltipContent>
      </Tooltip>

      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size={size}
            className={actionButtonClassName}
            onClick={(event) => {
              event.stopPropagation()
              onLiveLog()
            }}
          >
            <FileText className={iconClassName} />
          </Button>
        </TooltipTrigger>
        <TooltipContent>查看实时日志</TooltipContent>
      </Tooltip>

      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size={size}
            className={actionButtonClassName}
            onClick={(event) => {
              event.stopPropagation()
              onHistory()
            }}
          >
            <Monitor className={iconClassName} />
          </Button>
        </TooltipTrigger>
        <TooltipContent>筛选该终端记录</TooltipContent>
      </Tooltip>

      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size={size}
            className={cn(
              actionButtonClassName,
              "text-destructive",
            )}
            onClick={(event) => {
              event.stopPropagation()
              onStop()
            }}
          >
            <Square className={iconClassName} />
          </Button>
        </TooltipTrigger>
        <TooltipContent>停止运行</TooltipContent>
      </Tooltip>
    </div>
  )
}

const stickyActionCellClass = "sticky right-0 z-10 bg-background"

const stickyActionHeadClass = cn(stickyActionCellClass, "z-20 bg-muted")

export const Route = createFileRoute("/_layout/remote")({
  component: Remote,
  beforeLoad: async () => {
    await requirePermission("remote")
  },
  head: () => ({ meta: [{ title: "远程终端 - XbotProject" }] }),
})

function TokenDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [name, setName] = useState("")
  const [newToken, setNewToken] = useState<string | null>(null)
  const [copiedId, setCopiedId] = useState<number | null>(null)

  const { data: tokens } = useQuery<TerminalTokenPublic[]>({
    queryKey: ["terminal-tokens"],
    queryFn: () => TerminalTokensService.listTokens(),
    enabled: open,
  })

  const createMutation = useMutation({
    mutationFn: (data: { name: string }) =>
      TerminalTokensService.createToken({ requestBody: data }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] })
      setNewToken(data.token)
      setName("")
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) =>
      TerminalTokensService.deleteToken({ tokenId: id }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const unbindMutation = useMutation({
    mutationFn: (id: number) =>
      TerminalTokensService.unbindToken({ tokenId: id }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const toggleMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      TerminalTokensService.updateToken({
        tokenId: id,
        requestBody: { is_active: isActive },
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const handleCopy = async (token: string, id: number) => {
    let copied = false
    try {
      await navigator.clipboard.writeText(token)
      copied = true
    } catch {}

    if (!copied) {
      const textarea = document.createElement("textarea")
      textarea.value = token
      textarea.style.position = "fixed"
      textarea.style.left = "-9999px"
      document.body.appendChild(textarea)
      textarea.focus()
      textarea.select()
      try {
        copied = document.execCommand("copy")
      } catch {}
      document.body.removeChild(textarea)
    }

    if (copied) {
      setCopiedId(id)
      toast.showSuccessToast?.("复制成功")
      setTimeout(() => setCopiedId(null), 2000)
    }
  }

  const handleCreate = () => {
    if (!name.trim()) return
    createMutation.mutate({ name: name.trim() })
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        if (!value) setNewToken(null)
        onOpenChange(value)
      }}
    >
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>令牌管理</DialogTitle>
          <DialogDescription>
            创建、停用、解绑和删除终端令牌，客户端首次连接时可使用这些令牌完成绑定。
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          {newToken && (
            <div className="rounded-md border bg-muted p-3">
              <p className="text-sm font-medium">
                新令牌已生成，请立即复制保存
              </p>
              <code className="mt-1 block break-all text-sm select-all">
                {newToken}
              </code>
              <Button
                size="sm"
                variant="outline"
                className="mt-2"
                onClick={() => {
                  void navigator.clipboard.writeText(newToken)
                  toast.showSuccessToast?.("复制成功")
                }}
              >
                <Copy className="size-3.5" /> 复制
              </Button>
            </div>
          )}

          <div className="flex items-center gap-2">
            <Input
              placeholder="输入终端名称或备注"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleCreate()}
              className="h-9"
            />
            <Button
              size="sm"
              onClick={handleCreate}
              disabled={createMutation.isPending || !name.trim()}
            >
              {createMutation.isPending ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Plus className="size-4" />
              )}
              新增
            </Button>
          </div>

          <div className="max-h-64 space-y-2 overflow-y-auto">
            {!tokens || tokens.length === 0 ? (
              <p className="py-4 text-center text-sm text-muted-foreground">
                暂无终端令牌
              </p>
            ) : (
              tokens.map((token) => (
                <div key={token.id} className="space-y-2 rounded-lg border p-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate text-sm font-medium">
                        {token.name}
                      </span>
                      {token.is_active ? (
                        <Badge variant="secondary" className="shrink-0 text-xs">
                          启用
                        </Badge>
                      ) : (
                        <Badge
                          variant="outline"
                          className="shrink-0 text-xs text-muted-foreground"
                        >
                          停用
                        </Badge>
                      )}
                      {token.bind_machine ? (
                        <Badge
                          variant="outline"
                          className="shrink-0 text-xs"
                          title={`绑定机器：${token.bind_machine}`}
                        >
                          已绑定
                        </Badge>
                      ) : (
                        <Badge
                          variant="outline"
                          className="shrink-0 text-xs text-muted-foreground"
                        >
                          未绑定
                        </Badge>
                      )}
                    </div>

                    <div className="flex shrink-0 items-center gap-0.5">
                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7"
                        onClick={() =>
                          toggleMutation.mutate({
                            id: token.id,
                            isActive: !token.is_active,
                          })
                        }
                        title={token.is_active ? "停用" : "启用"}
                      >
                        {token.is_active ? (
                          <ToggleRight className="size-4 text-primary" />
                        ) : (
                          <ToggleLeft className="size-4 text-muted-foreground" />
                        )}
                      </Button>

                      {token.bind_machine && (
                        <Button
                          size="icon"
                          variant="ghost"
                          className="size-7"
                          onClick={() => unbindMutation.mutate(token.id)}
                          title="解绑机器"
                        >
                          <Unlink className="size-3.5" />
                        </Button>
                      )}

                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7"
                        onClick={() => handleCopy(token.token || "", token.id)}
                      >
                        {copiedId === token.id ? (
                          <Check className="size-3.5 text-primary" />
                        ) : (
                          <Copy className="size-3.5" />
                        )}
                      </Button>

                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7 text-destructive"
                        onClick={() => deleteMutation.mutate(token.id)}
                      >
                        <Trash2 className="size-3.5" />
                      </Button>
                    </div>
                  </div>

                  <code className="block break-all text-xs text-muted-foreground">
                    {token.token}
                  </code>
                </div>
              ))
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}

function DispatchDialog({
  open,
  onOpenChange,
  clientId,
  portalContainer,
  send,
  onMessage,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  clientId: string
  portalContainer?: HTMLElement | null
  send: (data: Record<string, unknown>) => boolean
  onMessage: (type: string, handler: (data: any) => void) => () => void
}) {
  const toast = useCustomToast()
  const [appId, setAppId] = useState("")
  const [selectedAppLabel, setSelectedAppLabel] = useState("")
  const [params, setParams] = useState("{}")
  const [tokenRequesting, setTokenRequesting] = useState(false)
  const [clientToken, setClientToken] = useState<string | null>(null)
  const [appOptions, setAppOptions] = useState<DispatchAppHistoryItem[]>([])
  const [appSearchLoading, setAppSearchLoading] = useState(false)
  const [appSearchOpen, setAppSearchOpen] = useState(false)
  const [appSearchQuery, setAppSearchQuery] = useState("")
  const [appHistory, setAppHistory] = useState<DispatchAppHistoryItem[]>([])
  const [appSearchActiveIndex, setAppSearchActiveIndex] = useState(-1)
  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const appSearchInputRef = useRef<HTMLInputElement | null>(null)
  const appSearchRequestRef = useRef(0)
  const dispatchClientRef = useRef(clientId)
  const dispatchTokenRef = useRef<string | null>(null)

  useEffect(() => {
    dispatchClientRef.current = clientId
  }, [clientId])

  useEffect(() => {
    dispatchTokenRef.current = clientToken
  }, [clientToken])

  const dispatchMutation = useMutation({
    mutationFn: (data: DispatchCommandIn) =>
      DefaultService.dispatchCommand({ requestBody: data }),
    onSuccess: (_result, variables) => {
      if (variables.appId && selectedAppLabel) {
        const next = saveDispatchAppHistoryItem(variables.clientId, {
          value: variables.appId,
          label: selectedAppLabel,
        })
        if (variables.clientId === clientId) {
          setAppHistory(next)
        }
      }
      toast.showSuccessToast?.("下发成功")
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  useEffect(() => {
    if (!open) return

    setAppId("")
    setSelectedAppLabel("")
    setAppOptions([])
    setClientToken(null)
    setParams("{}")
    setAppSearchQuery("")
    setAppHistory(getDispatchAppHistory(clientId))
    setAppSearchActiveIndex(-1)
    setTokenRequesting(true)
    appSearchRequestRef.current += 1
    if (searchTimerRef.current) {
      clearTimeout(searchTimerRef.current)
      searchTimerRef.current = null
    }

    const requestId = `token-req-${Date.now()}`
    send({ type: "REQUEST_TOKEN", clientId, requestId })

    const unsubscribe = onMessage("TOKEN_RESPONSE", (data: any) => {
      if (data.requestId && data.requestId !== requestId) {
        return
      }
      if (data.clientId && data.clientId !== clientId) {
        return
      }
      if (!data.requestId && !data.clientId) {
        return
      }

      if (data.token) setClientToken(data.token)
      setTokenRequesting(false)
    })

    const timeout = setTimeout(() => {
      setTokenRequesting(false)
    }, 5000)

    return () => {
      unsubscribe()
      clearTimeout(timeout)
      if (searchTimerRef.current) {
        clearTimeout(searchTimerRef.current)
        searchTimerRef.current = null
      }
    }
  }, [open, clientId, send, onMessage])

  const handleAppSearch = useCallback(
    (query: string) => {
      const normalizedQuery = query.trim()
      if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
      appSearchRequestRef.current += 1

      if (!clientToken) {
        setAppSearchLoading(false)
        setAppOptions([])
        return
      }

      if (!normalizedQuery) {
        setAppSearchLoading(false)
        setAppOptions([])
        return
      }

      const requestId = appSearchRequestRef.current
      const searchClientId = clientId
      const searchToken = clientToken
      setAppOptions([])

      searchTimerRef.current = setTimeout(async () => {
        setAppSearchLoading(true)
        try {
          const response = await WinrobotService.getAppsWithToken({
            requestBody: {
              token: searchToken,
              page: 1,
              size: 50,
              name: normalizedQuery,
            },
          })
          if (
            appSearchRequestRef.current !== requestId ||
            dispatchClientRef.current !== searchClientId ||
            dispatchTokenRef.current !== searchToken
          ) {
            return
          }
          setAppOptions(
            response.results.map((app: WinrobotApp) => ({
              value: app.app_id,
              label: app.name,
            })),
          )
        } catch (error: any) {
          if (
            appSearchRequestRef.current !== requestId ||
            dispatchClientRef.current !== searchClientId ||
            dispatchTokenRef.current !== searchToken
          ) {
            return
          }
          toast.showErrorToast?.(extractErrorMessage(error))
          setAppOptions([])
        } finally {
          if (
            appSearchRequestRef.current === requestId &&
            dispatchClientRef.current === searchClientId &&
            dispatchTokenRef.current === searchToken
          ) {
            setAppSearchLoading(false)
          }
        }
      }, 300)
    },
    [clientId, clientToken, toast],
  )

  const selectedLabel =
    selectedAppLabel ||
    (appId ? appOptions.find((option) => option.value === appId)?.label || appId : "")
  const showAppHistory =
    !appSearchLoading && !appSearchQuery.trim() && appHistory.length > 0
  const appSearchItemCount = showAppHistory
    ? appHistory.length
    : appSearchLoading
      ? 0
      : appOptions.length

  useEffect(() => {
    if (!appSearchOpen || appSearchLoading || appSearchItemCount === 0) {
      setAppSearchActiveIndex(-1)
      return
    }
    setAppSearchActiveIndex(0)
  }, [
    appSearchItemCount,
    appSearchLoading,
    appSearchOpen,
    appSearchQuery,
    showAppHistory,
  ])

  useEffect(() => {
    if (!appSearchOpen) return

    window.setTimeout(() => appSearchInputRef.current?.focus(), 0)
  }, [appSearchOpen])

  const handleSelectAppOption = useCallback(
    (option: DispatchAppHistoryItem) => {
      setAppId(option.value)
      setSelectedAppLabel(option.label)
      setAppSearchQuery("")
      setAppSearchOpen(false)
      setAppSearchActiveIndex(-1)
    },
    [],
  )

  const handleClearAppSearch = useCallback(() => {
    setAppSearchQuery("")
    setAppSearchActiveIndex(-1)
    handleAppSearch("")
    appSearchInputRef.current?.focus()
  }, [handleAppSearch])

  const handleDeleteAppHistory = useCallback(
    (value: string) => {
      const next = deleteDispatchAppHistoryItem(clientId, value)
      setAppHistory(next)
      setAppSearchActiveIndex((current) => {
        if (next.length === 0) return -1
        if (current < 0) return -1
        return Math.min(current, next.length - 1)
      })
      appSearchInputRef.current?.focus()
    },
    [clientId],
  )

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent portalContainer={portalContainer}>
        <DialogHeader>
          <DialogTitle>下发应用</DialogTitle>
          <DialogDescription>
            向指定终端下发应用，并传入运行参数。
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4 py-2">
          <div className="grid gap-2">
            <Label>终端 ID</Label>
            <Input value={clientId} disabled />
          </div>

          <div className="grid gap-2">
            <Label>应用</Label>
            {tokenRequesting ? (
              <div className="flex h-9 items-center gap-2 rounded-md border px-3 text-sm text-muted-foreground">
                <Loader2 className="size-3.5 animate-spin" />
                正在向终端请求令牌...
              </div>
            ) : clientToken ? (
              <Popover open={appSearchOpen} onOpenChange={setAppSearchOpen}>
                <PopoverTrigger asChild>
                  <button
                    type="button"
                    className={cn(
                      "flex h-9 w-full items-center justify-between rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-xs transition-colors",
                      "hover:bg-accent hover:text-accent-foreground",
                      !appId && "text-muted-foreground",
                    )}
                  >
                    <span className="truncate">
                      {selectedLabel || "请选择应用..."}
                    </span>
                    <ChevronsUpDown className="ml-2 size-4 shrink-0 opacity-50" />
                  </button>
                </PopoverTrigger>

                <PopoverContent
                  className="w-(--radix-popover-trigger-width) p-0"
                  align="start"
                  portal={false}
                  onOpenAutoFocus={(event) => {
                    event.preventDefault()
                    appSearchInputRef.current?.focus()
                  }}
                  onPointerDown={(event) => {
                    event.stopPropagation()
                  }}
                >
                  <div className="flex items-center gap-2 border-b px-3">
                    <Search className="size-4 shrink-0 opacity-50" />
                    <input
                      ref={appSearchInputRef}
                      className="flex h-9 w-full rounded-md bg-transparent py-3 text-sm outline-none placeholder:text-muted-foreground"
                      placeholder="搜索应用..."
                      value={appSearchQuery}
                      onChange={(e) => {
                        setAppSearchQuery(e.target.value)
                        setAppSearchActiveIndex(-1)
                        handleAppSearch(e.target.value)
                      }}
                      onKeyDown={(event) => {
                        if (event.key === "ArrowDown") {
                          if (!appSearchOpen) {
                            setAppSearchOpen(true)
                          }
                          if (appSearchItemCount > 0) {
                            event.preventDefault()
                            setAppSearchActiveIndex((current) =>
                              current < 0
                                ? 0
                                : (current + 1) % appSearchItemCount,
                            )
                          }
                          return
                        }

                        if (event.key === "ArrowUp") {
                          if (appSearchItemCount > 0) {
                            event.preventDefault()
                            setAppSearchActiveIndex((current) =>
                              current < 0
                                ? appSearchItemCount - 1
                                : (current - 1 + appSearchItemCount) %
                                  appSearchItemCount,
                            )
                          }
                          return
                        }

                        if (event.key === "Enter") {
                          if (
                            appSearchActiveIndex >= 0 &&
                            appSearchActiveIndex < appSearchItemCount
                          ) {
                            event.preventDefault()
                            if (showAppHistory) {
                              handleSelectAppOption(
                                appHistory[appSearchActiveIndex],
                              )
                            } else {
                              handleSelectAppOption(
                                appOptions[appSearchActiveIndex],
                              )
                            }
                          }
                          return
                        }

                        if (event.key === "Escape") {
                          setAppSearchOpen(false)
                          setAppSearchActiveIndex(-1)
                        }
                      }}
                    />
                    {appSearchQuery && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="size-7 shrink-0 text-muted-foreground"
                        onClick={handleClearAppSearch}
                      >
                        <X className="size-3.5" />
                      </Button>
                    )}
                  </div>

                  <div className="max-h-48 overflow-y-auto">
                    {appSearchLoading ? (
                      <div className="flex items-center justify-center py-6">
                        <Loader2 className="size-4 animate-spin text-muted-foreground" />
                      </div>
                    ) : showAppHistory ? (
                      <div className="py-1">
                        <div className="px-3 py-1.5 text-xs text-muted-foreground">
                          最近下发
                        </div>
                        {appHistory.map((item, index) => (
                          <div
                            key={item.value}
                            className={cn(
                              "flex items-center gap-1 px-1",
                              appSearchActiveIndex === index && "bg-accent",
                            )}
                            onMouseEnter={() =>
                              setAppSearchActiveIndex(index)
                            }
                          >
                            <button
                              type="button"
                              className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-sm px-2 py-2 text-left text-sm"
                              onClick={() => {
                                handleSelectAppOption(item)
                              }}
                            >
                              <Check className="size-3.5 shrink-0 text-muted-foreground" />
                              <span className="min-w-0 flex-1 truncate">
                                {item.label}
                              </span>
                              <span className="shrink-0 font-mono text-xs text-muted-foreground">
                                {item.value.slice(0, 8)}
                              </span>
                            </button>
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              className="size-7 shrink-0 text-muted-foreground"
                              onClick={(event) => {
                                event.stopPropagation()
                                handleDeleteAppHistory(item.value)
                              }}
                            >
                              <X className="size-3.5" />
                            </Button>
                          </div>
                        ))}
                      </div>
                    ) : appOptions.length === 0 ? (
                      <div className="py-6 text-center text-sm text-muted-foreground">
                        {appSearchQuery ? "未找到匹配应用" : "请输入关键词搜索"}
                      </div>
                    ) : (
                      appOptions.map((option, index) => (
                        <button
                          key={option.value}
                          type="button"
                          className={cn(
                            "flex w-full cursor-pointer items-center gap-2 px-3 py-2 text-left text-sm hover:bg-accent",
                            (appId === option.value ||
                              appSearchActiveIndex === index) &&
                              "bg-accent",
                          )}
                          onMouseEnter={() => setAppSearchActiveIndex(index)}
                          onClick={() => {
                            handleSelectAppOption(option)
                          }}
                        >
                          <Check
                            className={cn(
                              "size-4 shrink-0",
                              appId === option.value
                                ? "opacity-100"
                                : "opacity-0",
                            )}
                          />
                          <span className="truncate">{option.label}</span>
                          <span className="ml-auto shrink-0 font-mono text-xs text-muted-foreground">
                            {option.value.slice(0, 8)}
                          </span>
                        </button>
                      ))
                    )}
                  </div>
                </PopoverContent>
              </Popover>
            ) : (
              <div className="space-y-2">
                <div className="flex h-9 items-center gap-2 rounded-md border px-3 text-sm text-muted-foreground">
                  未获取到终端令牌，可手动输入应用 UUID
                </div>
                <Input
                  value={appId}
                  onChange={(e) => {
                    setAppId(e.target.value)
                    setSelectedAppLabel("")
                  }}
                  placeholder="请输入应用 UUID"
                  className="font-mono text-xs"
                />
              </div>
            )}
          </div>

          <div className="grid gap-2">
            <Label>参数 (JSON)</Label>
            <Textarea
              value={params}
              onChange={(e) => setParams(e.target.value)}
              placeholder='{"key": "value"}'
              rows={4}
            />
          </div>
        </div>

        <DialogFooter>
          <LoadingButton
            onClick={() => {
              try {
                dispatchMutation.mutate({
                  clientId,
                  appId,
                  appName: selectedLabel || appId,
                  params: JSON.parse(params),
                })
              } catch {
                toast.showErrorToast?.("JSON 格式错误")
              }
            }}
            loading={dispatchMutation.isPending}
          >
            <Send className="size-4" /> 下发
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Remote() {
  const toast = useCustomToast()
  const queryClient = useQueryClient()
  const { send, onMessage } = useAdminWebSocket()
  const [tokenOpen, setTokenOpen] = useState(false)
  const [dispatchClient, setDispatchClient] = useState<string | null>(null)
  const [dispatchPortalContainer, setDispatchPortalContainer] =
    useState<HTMLElement | null>(null)
  const [stopTarget, setStopTarget] = useState<string | null>(null)
  const [deleteExecutionTarget, setDeleteExecutionTarget] =
    useState<ClientExecution | null>(null)
  const [liveLogClientId, setLiveLogClientId] = useState<string | null>(null)
  const [liveLogClientName, setLiveLogClientName] = useState("")
  const [logLevelFilter, setLogLevelFilter] = useState<LogLevelFilter>("all")
  const [liveLogSearchQuery, setLiveLogSearchQuery] = useState("")
  const [liveLogSearchMatches, setLiveLogSearchMatches] = useState<number[]>([])
  const [liveLogSearchActiveIndex, setLiveLogSearchActiveIndex] = useState(0)
  const [activeTab, setActiveTab] = useState("monitor")
  const [monitorView, setMonitorView] = useState<"cards" | "list">("cards")
  const [historySearch, setHistorySearch] = useState("")
  const [historyExecution, setHistoryExecution] =
    useState<ClientExecution | null>(null)
  const [screenshotTerminalId, setScreenshotTerminalId] = useState<
    string | null
  >(null)
  const [screenshotTerminalName, setScreenshotTerminalName] = useState("")
  const [screenshotRequestId, setScreenshotRequestId] = useState<string | null>(
    null,
  )
  const [screenshotImageSrc, setScreenshotImageSrc] = useState<string | null>(
    null,
  )
  const [screenshotCapturedAt, setScreenshotCapturedAt] = useState<
    number | null
  >(null)
  const [screenshotImageSize, setScreenshotImageSize] = useState<{
    width: number | null
    height: number | null
  }>({ width: null, height: null })
  const [screenshotLoading, setScreenshotLoading] = useState(false)
  const [remotePointerPendingCount, setRemotePointerPendingCount] = useState(0)
  const [remoteTextPendingCount, setRemoteTextPendingCount] = useState(0)
  const [remoteClickModeActive, setRemoteClickModeActive] = useState(false)
  const [terminalScreenshots, setTerminalScreenshots] = useState<
    Record<string, TerminalScreenshotPreview>
  >({})
  const [historyLogWindow, setHistoryLogWindow] =
    useState<ClientExecutionLogWindow | null>(null)
  const [historyLogError, setHistoryLogError] = useState<string | null>(null)
  const [historyLogSearchQuery, setHistoryLogSearchQuery] = useState("")
  const [historyLogSearchMatches, setHistoryLogSearchMatches] = useState<
    ClientExecutionLogSearchMatch[]
  >([])
  const [historyLogSearchTotalMatches, setHistoryLogSearchTotalMatches] =
    useState(0)
  const [historyLogSearchTotalLogs, setHistoryLogSearchTotalLogs] = useState(0)
  const [historyLogSearchActiveIndex, setHistoryLogSearchActiveIndex] =
    useState(0)
  const [historyLogSearchLoading, setHistoryLogSearchLoading] = useState(false)
  const [historyLogLoading, setHistoryLogLoading] = useState(false)
  const [historyLogLoadingBefore, setHistoryLogLoadingBefore] = useState(false)
  const [historyLogLoadingAfter, setHistoryLogLoadingAfter] = useState(false)
  const lastLoadedHistoryExecutionRef = useRef<number | null>(null)
  const historyLogPrefetchRef = useRef<Map<number, ClientExecutionLogWindow>>(
    new Map(),
  )
  const pendingHistoryMatchPositionRef = useRef<number | null>(null)
  const screenshotPendingRequestIdsRef = useRef<Set<string>>(new Set())
  const screenshotPreviewRequestIdsRef = useRef<Set<string>>(new Set())
  const screenshotDetailRequestIdsRef = useRef<Set<string>>(new Set())
  const screenshotQuietRequestIdsRef = useRef<Set<string>>(new Set())
  const remotePointerRequestIdsRef = useRef<Set<string>>(new Set())
  const remoteTextRequestIdsRef = useRef<Set<string>>(new Set())
  const previewScreenshotPendingClientIdsRef = useRef<Set<string>>(new Set())
  const terminalListRef = useRef<TerminalClientInfo[]>([])

  const { data: terminals, refetch: refetchTerminals } = useQuery<any[]>({
    queryKey: ["terminals"],
    queryFn: () => DefaultService.getTerminals() as Promise<any[]>,
    refetchInterval: POLL_INTERVAL,
  })

  const { data: terminalTokens = [] } = useQuery<TerminalTokenPublic[]>({
    queryKey: ["terminal-tokens"],
    queryFn: () => TerminalTokensService.listTokens(),
    refetchInterval: POLL_INTERVAL,
  })

  const { data: appTimezone } = useQuery<string>({
    queryKey: ["app-timezone"],
    queryFn: async () =>
      (await UtilsService.getAppTimezone()).timezone || "UTC",
    staleTime: Number.POSITIVE_INFINITY,
  })

  const terminalList: TerminalClientInfo[] = useMemo(() => {
    const onlineTerminals = Array.isArray(terminals) ? terminals : []
    return mergeTerminalList(onlineTerminals, terminalTokens)
  }, [terminalTokens, terminals])

  useEffect(() => {
    terminalListRef.current = terminalList
  }, [terminalList])

  const {
    data: liveLogData,
    isLoading: liveLogLoading,
    refetch: refetchLiveLogs,
  } = useQuery<any>({
    queryKey: ["client-logs", liveLogClientId],
    queryFn: () => DefaultService.getLogs({ clientId: liveLogClientId! }),
    enabled: !!liveLogClientId,
    refetchInterval: 3000,
  })

  const liveLogs: string[] = useMemo(() => {
    const raw = liveLogData?.logs
    if (!Array.isArray(raw)) return []
    return raw.map((entry: any) =>
      typeof entry === "string"
        ? entry
        : entry.message || entry.text || JSON.stringify(entry),
    )
  }, [liveLogData?.logs])

  const { data: executionsData, isLoading: executionsLoading } = useQuery({
    queryKey: ["client-executions"],
    queryFn: () => DefaultService.getClientExecutions({ skip: 0, limit: 100 }),
    refetchInterval: POLL_INTERVAL,
  })
  const executions = executionsData?.items ?? []

  const deleteExecutionMutation = useMutation({
    mutationFn: (executionId: number) =>
      DefaultService.deleteClientExecutionEndpoint({ executionId }),
    onSuccess: (_, executionId) => {
      toast.showSuccessToast?.("删除记录成功")
      if (historyExecution?.id === executionId) {
        setHistoryExecution(null)
      }
      setDeleteExecutionTarget(null)
      void queryClient.invalidateQueries({ queryKey: ["client-executions"] })
    },
    onError: (error) => {
      toast.showErrorToast(String(error))
    },
  })

  const historyLogs = useMemo(
    () => historyLogWindow?.logs.map((entry) => entry.message) ?? [],
    [historyLogWindow?.logs],
  )

  const clearPreviewScreenshotRequests = useCallback(() => {
    screenshotPreviewRequestIdsRef.current.forEach((requestId) => {
      screenshotPendingRequestIdsRef.current.delete(requestId)
    })
    screenshotPreviewRequestIdsRef.current.clear()
    previewScreenshotPendingClientIdsRef.current.clear()
  }, [])

  const handleStop = (clientId: string) => {
    send({ type: "STOP_CLIENT", clientId })
    toast.showSuccessToast?.("停止指令已发送")
    setStopTarget(null)
  }

  const handleRequestScreenshot = useCallback(
    (
      terminal: TerminalClientInfo,
      options?: {
        silent?: boolean
        profile?: "preview" | "detail"
        keepImage?: boolean
        showLoading?: boolean
        jpegQuality?: number
        maxWidth?: number
        updatePreview?: boolean
        quiet?: boolean
      },
    ) => {
      const clientId = terminal.clientId || (terminal as any).id
      if (!clientId) {
        toast.showErrorToast("未找到终端 ID")
        return
      }
      const silent = options?.silent === true
      const profile = options?.profile || (silent ? "preview" : "detail")
      const keepImage = options?.keepImage === true
      const quiet = options?.quiet === true
      const showLoading = options?.showLoading ?? !keepImage
      const updatePreview = options?.updatePreview !== false
      const isPreviewRequest = profile === "preview" && updatePreview
      const jpegQuality =
        options?.jpegQuality ??
        (profile === "preview" ? PREVIEW_SCREENSHOT_JPEG_QUALITY : undefined)
      const maxWidth =
        options?.maxWidth ??
        (profile === "preview" ? PREVIEW_SCREENSHOT_MAX_WIDTH : undefined)

      const requestId = `screenshot-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
      screenshotPendingRequestIdsRef.current.add(requestId)
      if (quiet) {
        screenshotQuietRequestIdsRef.current.add(requestId)
      }
      if (!silent) {
        setScreenshotTerminalId(clientId)
        setScreenshotTerminalName(
          terminal.clientName || terminal.hostname || clientId,
        )
        setScreenshotRequestId(requestId)
        if (!keepImage) {
          setScreenshotImageSrc(null)
          setScreenshotCapturedAt(null)
          setScreenshotImageSize({ width: null, height: null })
        }
        setScreenshotLoading(showLoading)
      }
      if (!silent && profile === "detail") {
        screenshotDetailRequestIdsRef.current.add(requestId)
      }
      if (isPreviewRequest) {
        screenshotPreviewRequestIdsRef.current.add(requestId)
        previewScreenshotPendingClientIdsRef.current.add(clientId)
      }
      if (updatePreview) {
        setTerminalScreenshots((current) => ({
          ...current,
          [clientId]: {
            imageSrc: current[clientId]?.imageSrc || null,
            capturedAt: current[clientId]?.capturedAt || null,
            width: current[clientId]?.width || null,
            height: current[clientId]?.height || null,
            loading: !current[clientId]?.imageSrc,
            error: null,
          },
        }))
      }

      const sent = send({
        type: "REQUEST_SCREENSHOT",
        clientId,
        requestId,
        profile,
        ...(jpegQuality ? { jpegQuality } : {}),
        ...(maxWidth ? { maxWidth } : {}),
      })

      if (!sent) {
        screenshotPendingRequestIdsRef.current.delete(requestId)
        screenshotQuietRequestIdsRef.current.delete(requestId)
        if (isPreviewRequest) {
          screenshotPreviewRequestIdsRef.current.delete(requestId)
          previewScreenshotPendingClientIdsRef.current.delete(clientId)
          return
        }
        screenshotDetailRequestIdsRef.current.delete(requestId)
        if (!silent && !quiet) {
          setScreenshotLoading(false)
          toast.showErrorToast("WebSocket 未连接，无法请求截图")
        }
        if (!updatePreview) {
          return
        }
        setTerminalScreenshots((current) => ({
          ...current,
          [clientId]: {
            imageSrc: current[clientId]?.imageSrc || null,
            capturedAt: current[clientId]?.capturedAt || null,
            width: current[clientId]?.width || null,
            height: current[clientId]?.height || null,
            loading: false,
            error: "WebSocket 未连接",
          },
        }))
        return
      }

      window.setTimeout(() => {
        if (!screenshotPendingRequestIdsRef.current.has(requestId)) {
          return
        }
        screenshotPendingRequestIdsRef.current.delete(requestId)
        screenshotQuietRequestIdsRef.current.delete(requestId)
        if (isPreviewRequest) {
          screenshotPreviewRequestIdsRef.current.delete(requestId)
          previewScreenshotPendingClientIdsRef.current.delete(clientId)
          return
        }
        screenshotDetailRequestIdsRef.current.delete(requestId)
        if (!updatePreview) {
          if (!silent && !quiet) {
            setScreenshotLoading(false)
            toast.showErrorToast("截图请求超时，请确认终端客户端已更新")
          }
          return
        }
        setTerminalScreenshots((current) => {
          const preview = current[clientId]
          if (!preview?.loading) {
            return current
          }
          if (!silent && !quiet) {
            setScreenshotLoading(false)
            toast.showErrorToast("截图请求超时，请确认终端客户端已更新")
          }
          return {
            ...current,
            [clientId]: {
              imageSrc: preview.imageSrc,
              capturedAt: preview.capturedAt,
              width: preview.width,
              height: preview.height,
              loading: false,
              error: "截图请求超时",
            },
          }
        })
      }, isPreviewRequest ? PREVIEW_SCREENSHOT_TIMEOUT : DETAIL_SCREENSHOT_TIMEOUT)
    },
    [send, toast],
  )
  const handleRemoteScreenshotClick = useCallback(
    ({
      x,
      y,
    }: {
      x: number
      y: number
    }) => {
      if (!screenshotTerminalId) {
        toast.showErrorToast("未找到当前终端")
        return
      }
      const requestId = `remote-pointer-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
      remotePointerRequestIdsRef.current.add(requestId)
      setRemotePointerPendingCount((current) => current + 1)
      const sent = send({
        type: "REMOTE_POINTER",
        clientId: screenshotTerminalId,
        requestId,
        action: "click",
        button: "left",
        x,
        y,
      })

      if (!sent) {
        remotePointerRequestIdsRef.current.delete(requestId)
        setRemotePointerPendingCount((current) => Math.max(0, current - 1))
        toast.showErrorToast("WebSocket 未连接，无法发送远程点击")
        return
      }

      window.setTimeout(() => {
        setRemotePointerPendingCount((count) => {
          if (!remotePointerRequestIdsRef.current.has(requestId)) {
            return count
          }
          remotePointerRequestIdsRef.current.delete(requestId)
          if (count <= 0) return 0
          toast.showErrorToast("远程点击超时，请确认终端客户端已更新")
          return Math.max(0, count - 1)
        })
      }, 8000)
    },
    [
      screenshotTerminalId,
      send,
      toast,
    ],
  )

  const handleRemoteTextSend = useCallback(
    (text: string) => {
      if (!screenshotTerminalId) {
        toast.showErrorToast("未找到当前终端")
        return false
      }
      if (!text) {
        return false
      }
      const requestId = `remote-text-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
      remoteTextRequestIdsRef.current.add(requestId)
      setRemoteTextPendingCount((current) => current + 1)
      const sent = send({
        type: "REMOTE_TEXT",
        clientId: screenshotTerminalId,
        requestId,
        text,
      })

      if (!sent) {
        remoteTextRequestIdsRef.current.delete(requestId)
        setRemoteTextPendingCount((current) => Math.max(0, current - 1))
        toast.showErrorToast("WebSocket 未连接，无法发送文本")
        return false
      }

      window.setTimeout(() => {
        setRemoteTextPendingCount((count) => {
          if (!remoteTextRequestIdsRef.current.has(requestId)) {
            return count
          }
          remoteTextRequestIdsRef.current.delete(requestId)
          if (count <= 0) return 0
          toast.showErrorToast("文本发送超时，请确认终端客户端已更新")
          return Math.max(0, count - 1)
        })
      }, 8000)

      return true
    },
    [screenshotTerminalId, send, toast],
  )

  const handleRemoteKeySend = useCallback(
    (action: "backspace" | "clear") => {
      if (!screenshotTerminalId) {
        toast.showErrorToast("未找到当前终端")
        return false
      }
      const requestId = `remote-key-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
      remoteTextRequestIdsRef.current.add(requestId)
      setRemoteTextPendingCount((current) => current + 1)
      const sent = send({
        type: "REMOTE_KEY",
        clientId: screenshotTerminalId,
        requestId,
        action,
      })

      if (!sent) {
        remoteTextRequestIdsRef.current.delete(requestId)
        setRemoteTextPendingCount((current) => Math.max(0, current - 1))
        toast.showErrorToast("WebSocket 未连接，无法发送远端按键")
        return false
      }

      window.setTimeout(() => {
        setRemoteTextPendingCount((count) => {
          if (!remoteTextRequestIdsRef.current.has(requestId)) {
            return count
          }
          remoteTextRequestIdsRef.current.delete(requestId)
          if (count <= 0) return 0
          toast.showErrorToast("按键发送超时，请确认终端客户端已更新")
          return Math.max(0, count - 1)
        })
      }, 8000)

      return true
    },
    [screenshotTerminalId, send, toast],
  )

  const handleRemoteClickModeChange = useCallback((enabled: boolean) => {
    setRemoteClickModeActive(enabled)
  }, [])

  const onlineCount = terminalList.filter(
    (terminal) => terminal.status !== "offline",
  ).length
  const isHistoryDialogOpen = !!historyExecution
  const isLiveDialogOpen = !!liveLogClientId
  const dialogTitle = isHistoryDialogOpen ? "历史日志" : "实时日志"
  const dialogSubtitle = isHistoryDialogOpen
    ? `${historyExecution.client_name || historyExecution.client_id} / ${historyExecution.app_name || historyExecution.app_id || "-"}`
    : `${liveLogClientName} / ${(liveLogClientId || "").slice(0, 8)}...`
  const activeHistoryMatchPosition =
    historyLogSearchMatches[historyLogSearchActiveIndex]?.position ?? null
  const activeLiveMatchIndex =
    liveLogSearchMatches[liveLogSearchActiveIndex] ?? null
  const activeHistoryMatchLocalIndex =
    activeHistoryMatchPosition != null &&
    historyLogWindow &&
    activeHistoryMatchPosition >= historyLogWindow.window_start &&
    activeHistoryMatchPosition < historyLogWindow.window_end
      ? activeHistoryMatchPosition - historyLogWindow.window_start
      : null
  const dialogLogs = isHistoryDialogOpen ? historyLogs : liveLogs
  const visibleDialogEntries = useMemo(() => {
    const entries = dialogLogs.map((log, index) => ({
      log,
      index,
      level: getLogLevel(log),
    }))
    if (logLevelFilter === "all") {
      return entries
    }
    return entries.filter((entry) => entry.level === logLevelFilter)
  }, [dialogLogs, logLevelFilter])
  const dialogLoading = isHistoryDialogOpen ? historyLogLoading : liveLogLoading
  const normalizedHistorySearch = historySearch.trim().toLowerCase()
  const filteredExecutions = normalizedHistorySearch
    ? executions.filter((execution) => {
        const haystack = [
          execution.client_name,
          execution.client_id,
          execution.app_name,
          execution.app_id,
          execution.result_message,
          execution.extra_info,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase()

        return haystack.includes(normalizedHistorySearch)
      })
    : executions

  const openLiveLogForTerminal = useCallback((terminal: any) => {
    const clientId = terminal.clientId || terminal.id
    setHistoryExecution(null)
    setLiveLogClientId(clientId)
    setLiveLogClientName(terminal.hostname || clientId)
  }, [])

  const openHistoryForTerminal = useCallback((terminal: any) => {
    setActiveTab("history")
    setHistorySearch(terminal.clientId || terminal.id)
  }, [])

  const loadHistoryLogWindow = useCallback(
    async (
      executionId: number,
      skip?: number,
      options?: { background?: boolean },
    ) => {
      const background = options?.background === true
      if (!background) {
        setHistoryLogLoading(true)
      }
      setHistoryLogError(null)
      try {
        const prefetched =
          skip == null
            ? historyLogPrefetchRef.current.get(executionId)
            : undefined
        const windowData =
          prefetched ?? (await fetchExecutionLogWindow(executionId, skip))
        if (prefetched) {
          historyLogPrefetchRef.current.delete(executionId)
        }
        setHistoryLogWindow(windowData)
      } catch (error) {
        setHistoryLogWindow(null)
        const message =
          error instanceof Error ? error.message : "加载历史日志失败"
        setHistoryLogError(message)
        toast.showErrorToast(message)
      } finally {
        if (!background) {
          setHistoryLogLoading(false)
        }
      }
    },
    [toast],
  )

  const prefetchHistoryLogWindow = useCallback((executionId: number) => {
    if (historyLogPrefetchRef.current.has(executionId)) {
      return
    }
    void fetchExecutionLogWindow(executionId)
      .then((windowData) => {
        historyLogPrefetchRef.current.set(executionId, windowData)
      })
      .catch(() => {
        historyLogPrefetchRef.current.delete(executionId)
      })
  }, [])

  const loadOlderHistoryLogs = useCallback(async () => {
    if (
      !historyExecution ||
      !historyLogWindow?.has_more_before ||
      historyLogLoadingBefore
    ) {
      return
    }

    setHistoryLogLoadingBefore(true)
    try {
      const nextSkip = Math.max(
        0,
        historyLogWindow.window_start - HISTORY_LOG_PAGE_SIZE,
      )
      const windowData = await fetchExecutionLogWindow(
        historyExecution.id,
        nextSkip,
      )
      setHistoryLogWindow(windowData)
      setHistoryLogError(null)
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "加载更早日志失败"
      setHistoryLogError(message)
      toast.showErrorToast(message)
    } finally {
      setHistoryLogLoadingBefore(false)
    }
  }, [historyExecution, historyLogLoadingBefore, historyLogWindow, toast])

  const loadNewerHistoryLogs = useCallback(async () => {
    if (
      !historyExecution ||
      !historyLogWindow?.has_more_after ||
      historyLogLoadingAfter
    ) {
      return
    }

    setHistoryLogLoadingAfter(true)
    try {
      const windowData = await fetchExecutionLogWindow(
        historyExecution.id,
        historyLogWindow.window_end,
      )
      setHistoryLogWindow(windowData)
      setHistoryLogError(null)
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "加载更新日志失败"
      setHistoryLogError(message)
      toast.showErrorToast(message)
    } finally {
      setHistoryLogLoadingAfter(false)
    }
  }, [historyExecution, historyLogLoadingAfter, historyLogWindow, toast])

  const jumpToHistoryMatch = useCallback(
    async (matchIndex: number, totalLogsOverride?: number) => {
      const match = historyLogSearchMatches[matchIndex]
      if (!historyExecution || !match) {
        return
      }

      setHistoryLogSearchActiveIndex(matchIndex)
      pendingHistoryMatchPositionRef.current = match.position
      if (logLevelFilter !== "all") {
        return
      }
      const totalLogs =
        totalLogsOverride ||
        historyLogSearchTotalLogs ||
        historyLogWindow?.total ||
        0

      const targetStart = Math.max(
        0,
        Math.min(
          match.position - Math.floor(HISTORY_LOG_PAGE_SIZE / 2),
          Math.max(0, totalLogs - HISTORY_LOG_PAGE_SIZE),
        ),
      )
      await loadHistoryLogWindow(historyExecution.id, targetStart)
    },
    [
      historyExecution,
      historyLogSearchMatches,
      historyLogSearchTotalLogs,
      historyLogWindow?.total,
      loadHistoryLogWindow,
      logLevelFilter,
    ],
  )

  const moveHistoryMatch = useCallback(
    async (direction: 1 | -1) => {
      if (historyLogSearchMatches.length === 0) return
      const next =
        direction === 1
          ? (historyLogSearchActiveIndex + 1) % historyLogSearchMatches.length
          : (historyLogSearchActiveIndex - 1 + historyLogSearchMatches.length) %
            historyLogSearchMatches.length
      await jumpToHistoryMatch(next)
    },
    [
      historyLogSearchActiveIndex,
      historyLogSearchMatches.length,
      jumpToHistoryMatch,
    ],
  )

  const moveLiveMatch = useCallback(
    (direction: 1 | -1) => {
      if (liveLogSearchMatches.length === 0) return
      setLiveLogSearchActiveIndex((current) =>
        direction === 1
          ? (current + 1) % liveLogSearchMatches.length
          : (current - 1 + liveLogSearchMatches.length) %
            liveLogSearchMatches.length,
      )
    },
    [liveLogSearchMatches.length],
  )

  const performHistoryLogSearch = useCallback(
    async (query: string) => {
      setHistoryLogSearchQuery(query)
      const keyword = query.trim()
      if (!historyExecution || !keyword) {
        setHistoryLogSearchMatches([])
        setHistoryLogSearchTotalLogs(0)
        setHistoryLogSearchTotalMatches(0)
        setHistoryLogSearchActiveIndex(0)
        pendingHistoryMatchPositionRef.current = null
        return
      }

      if (logLevelFilter !== "all") {
        const matches = visibleDialogEntries.reduce<
          ClientExecutionLogSearchMatch[]
        >((result, entry, visibleIndex) => {
          const rawIndex = entry.index ?? visibleIndex
          if (entry.log.toLowerCase().includes(keyword.toLowerCase())) {
            result.push({
              id: rawIndex,
              execution_id: historyExecution.id,
              position: rawIndex,
            })
          }
          return result
        }, [])
        setHistoryLogSearchMatches(matches)
        setHistoryLogSearchTotalLogs(visibleDialogEntries.length)
        setHistoryLogSearchTotalMatches(matches.length)
        setHistoryLogSearchActiveIndex(0)
        pendingHistoryMatchPositionRef.current = matches[0]?.position ?? null
        return
      }

      setHistoryLogSearchLoading(true)
      try {
        const result = await searchExecutionLogs(historyExecution.id, keyword)
        setHistoryLogSearchMatches(result.matches)
        setHistoryLogSearchTotalLogs(result.total_logs)
        setHistoryLogSearchTotalMatches(result.total_matches)
        setHistoryLogSearchActiveIndex(0)
        if (result.matches.length > 0) {
          await jumpToHistoryMatch(0, result.total_logs)
        } else {
          pendingHistoryMatchPositionRef.current = null
        }
      } catch (error) {
        const message = error instanceof Error ? error.message : "搜索日志失败"
        toast.showErrorToast(message)
      } finally {
        setHistoryLogSearchLoading(false)
      }
    },
    [
      historyExecution,
      jumpToHistoryMatch,
      logLevelFilter,
      toast,
      visibleDialogEntries,
    ],
  )

  useEffect(() => {
    if (!isLiveDialogOpen) {
      return
    }
    const keyword = liveLogSearchQuery.trim().toLowerCase()
    if (!keyword) {
      setLiveLogSearchMatches([])
      setLiveLogSearchActiveIndex(0)
      return
    }

    const matches = visibleDialogEntries.reduce<number[]>((result, entry) => {
      const log = entry.log
      if (log.toLowerCase().includes(keyword)) {
        result.push(entry.index)
      }
      return result
    }, [])

    setLiveLogSearchMatches(matches)
    setLiveLogSearchActiveIndex((current) => {
      if (matches.length === 0) return 0
      return Math.min(current, matches.length - 1)
    })
  }, [isLiveDialogOpen, liveLogSearchQuery, visibleDialogEntries])

  useEffect(() => {
    if (!historyExecution || !historyLogSearchQuery.trim()) {
      return
    }
    void performHistoryLogSearch(historyLogSearchQuery)
  }, [historyExecution, historyLogSearchQuery, performHistoryLogSearch])

  const handleRefresh = () => {
    void refetchTerminals()
    if (
      activeTab === "monitor" &&
      monitorView === "cards" &&
      !screenshotTerminalId
    ) {
      terminalList.forEach((terminal) => {
        handleRequestScreenshot(terminal, { silent: true, profile: "preview" })
      })
    }
    if (liveLogClientId) void refetchLiveLogs()
    if (historyExecution) {
      void loadHistoryLogWindow(
        historyExecution.id,
        historyLogWindow?.window_start,
      )
    }
  }

  useEffect(() => {
    const unsubscribeCmdResult = onMessage("CMD_RESULT", () => {
      void queryClient.invalidateQueries({ queryKey: ["client-executions"] })
      if (historyExecution) {
        const isViewingLatestWindow =
          historyLogWindow == null || historyLogWindow.has_more_after === false
        if (isViewingLatestWindow) {
          void loadHistoryLogWindow(historyExecution.id)
        }
      }
    })

    return () => {
      unsubscribeCmdResult()
    }
  }, [
    historyExecution,
    historyLogWindow,
    loadHistoryLogWindow,
    onMessage,
    queryClient,
  ])

  useEffect(() => {
    const unsubscribeScreenshot = onMessage(
      "SCREENSHOT_RESPONSE",
      (data: {
        clientId?: string
        requestId?: string
        payload?: ScreenshotResponsePayload
      }) => {
        if (!data.clientId) {
          return
        }
        const payload = data.payload || {}
        const isActivePreviewRequest =
          !!data.requestId &&
          screenshotPreviewRequestIdsRef.current.has(data.requestId)
        const isPreviewResponse =
          (payload.profile || "").toLowerCase() === "preview" ||
          isActivePreviewRequest
        const isQuietRequest =
          !!data.requestId &&
          screenshotQuietRequestIdsRef.current.has(data.requestId)
        if (data.requestId) {
          screenshotPendingRequestIdsRef.current.delete(data.requestId)
          screenshotPreviewRequestIdsRef.current.delete(data.requestId)
          screenshotQuietRequestIdsRef.current.delete(data.requestId)
        }
        const previewImageSrc =
          payload.success && payload.imageBase64
            ? `data:${payload.mimeType || "image/png"};base64,${payload.imageBase64}`
            : null

        if (isPreviewResponse) {
          if (!isActivePreviewRequest) {
            return
          }
          previewScreenshotPendingClientIdsRef.current.delete(data.clientId)
          if (!payload.success || !payload.imageBase64) {
            setTerminalScreenshots((current) => {
              const preview = current[data.clientId!]
              if (!preview?.loading) return current
              return {
                ...current,
                [data.clientId!]: {
                  imageSrc: preview.imageSrc,
                  capturedAt: preview.capturedAt,
                  width: preview.width,
                  height: preview.height,
                  loading: false,
                  error: null,
                },
              }
            })
            return
          }
          setTerminalScreenshots((current) => ({
            ...current,
            [data.clientId!]: {
              imageSrc: previewImageSrc,
              capturedAt: payload.capturedAt || null,
              width: payload.width || null,
              height: payload.height || null,
              loading: false,
              error: null,
            },
          }))
        }

        const shouldUpdateDialog =
          data.clientId === screenshotTerminalId &&
          !!data.requestId &&
          (data.requestId === screenshotRequestId ||
            screenshotDetailRequestIdsRef.current.has(data.requestId))
        if (data.requestId) {
          screenshotDetailRequestIdsRef.current.delete(data.requestId)
        }
        if (!shouldUpdateDialog) {
          return
        }
        setScreenshotLoading(false)
        if (!payload.success || !payload.imageBase64) {
          if (!isQuietRequest) {
            toast.showErrorToast(payload.error || "终端截图失败")
          }
          return
        }
        setScreenshotCapturedAt(payload.capturedAt || Date.now())
        setScreenshotImageSize({
          width: payload.width || null,
          height: payload.height || null,
        })
        setScreenshotImageSrc(previewImageSrc)
      },
    )

    return () => {
      unsubscribeScreenshot()
    }
  }, [onMessage, screenshotRequestId, screenshotTerminalId, toast])

  useEffect(() => {
    const unsubscribeRemotePointer = onMessage(
      "REMOTE_POINTER_RESULT",
      (data: {
        clientId?: string
        requestId?: string
        payload?: RemotePointerPayload
      }) => {
        if (
          data.clientId !== screenshotTerminalId ||
          !data.requestId ||
          !remotePointerRequestIdsRef.current.has(data.requestId)
        ) {
          return
        }
        remotePointerRequestIdsRef.current.delete(data.requestId)
        setRemotePointerPendingCount((current) => Math.max(0, current - 1))
        const payload = data.payload || {}
        if (!payload.success) {
          toast.showErrorToast(payload.error || "远程点击失败")
          return
        }
      },
    )

    return () => {
      unsubscribeRemotePointer()
    }
  }, [
    onMessage,
    screenshotTerminalId,
    toast,
  ])

  useEffect(() => {
    const unsubscribeRemoteText = onMessage(
      "REMOTE_TEXT_RESULT",
      (data: {
        clientId?: string
        requestId?: string
        payload?: RemoteTextPayload
      }) => {
        if (
          data.clientId !== screenshotTerminalId ||
          !data.requestId ||
          !remoteTextRequestIdsRef.current.has(data.requestId)
        ) {
          return
        }
        remoteTextRequestIdsRef.current.delete(data.requestId)
        setRemoteTextPendingCount((current) => Math.max(0, current - 1))
        const payload = data.payload || {}
        if (!payload.success) {
          toast.showErrorToast(payload.error || "文本发送失败")
        }
      },
    )

    return () => {
      unsubscribeRemoteText()
    }
  }, [onMessage, screenshotTerminalId, toast])

  useEffect(() => {
    const unsubscribeRemoteKey = onMessage(
      "REMOTE_KEY_RESULT",
      (data: {
        clientId?: string
        requestId?: string
        payload?: RemoteKeyPayload
      }) => {
        if (
          data.clientId !== screenshotTerminalId ||
          !data.requestId ||
          !remoteTextRequestIdsRef.current.has(data.requestId)
        ) {
          return
        }
        remoteTextRequestIdsRef.current.delete(data.requestId)
        setRemoteTextPendingCount((current) => Math.max(0, current - 1))
        const payload = data.payload || {}
        if (!payload.success) {
          toast.showErrorToast(payload.error || "按键发送失败")
        }
      },
    )

    return () => {
      unsubscribeRemoteKey()
    }
  }, [onMessage, screenshotTerminalId, toast])

  useEffect(() => {
    if (!historyExecution) {
      setHistoryLogWindow(null)
      setHistoryLogError(null)
      setHistoryLogSearchQuery("")
      setHistoryLogSearchMatches([])
      setHistoryLogSearchTotalLogs(0)
      setHistoryLogSearchTotalMatches(0)
      setHistoryLogSearchActiveIndex(0)
      setHistoryLogSearchLoading(false)
      setHistoryLogLoading(false)
      setHistoryLogLoadingBefore(false)
      setHistoryLogLoadingAfter(false)
      lastLoadedHistoryExecutionRef.current = null
      pendingHistoryMatchPositionRef.current = null
      return
    }
    if (lastLoadedHistoryExecutionRef.current === historyExecution.id) {
      return
    }
    setHistoryLogWindow(null)
    setHistoryLogError(null)
    lastLoadedHistoryExecutionRef.current = historyExecution.id
    void loadHistoryLogWindow(historyExecution.id)
  }, [historyExecution, loadHistoryLogWindow])

  useEffect(() => {
    if (
      !historyExecution ||
      !isHistoryDialogOpen ||
      historyLogLoading ||
      historyLogLoadingBefore ||
      historyLogLoadingAfter ||
      historyLogSearchLoading ||
      historyLogSearchQuery.trim() ||
      historyLogWindow?.has_more_after
    ) {
      return
    }

    const timer = window.setInterval(() => {
      void loadHistoryLogWindow(historyExecution.id, undefined, {
        background: true,
      })
    }, HISTORY_LOG_REFRESH_INTERVAL)

    return () => {
      window.clearInterval(timer)
    }
  }, [
    historyExecution,
    historyLogLoading,
    historyLogLoadingAfter,
    historyLogLoadingBefore,
    historyLogSearchLoading,
    historyLogSearchQuery,
    historyLogWindow?.has_more_after,
    isHistoryDialogOpen,
    loadHistoryLogWindow,
  ])

  useEffect(() => {
    if (
      activeTab !== "monitor" ||
      monitorView !== "cards" ||
      screenshotTerminalId
    ) {
      clearPreviewScreenshotRequests()
      return
    }

    const requestPreviewFrame = () => {
      terminalListRef.current.forEach((terminal) => {
        const clientId = terminal.clientId || (terminal as any).id
        if (
          !clientId ||
          terminal.status === "offline" ||
          previewScreenshotPendingClientIdsRef.current.has(clientId)
        ) {
          return
        }
        handleRequestScreenshot(terminal, {
          silent: true,
          profile: "preview",
        })
      })
    }

    requestPreviewFrame()
    const timer = window.setInterval(
      requestPreviewFrame,
      PREVIEW_SCREENSHOT_REFRESH_INTERVAL,
    )

    return () => {
      window.clearInterval(timer)
      clearPreviewScreenshotRequests()
    }
  }, [
    activeTab,
    clearPreviewScreenshotRequests,
    handleRequestScreenshot,
    monitorView,
    screenshotTerminalId,
  ])

  useEffect(() => {
    if (!screenshotTerminalId || !remoteClickModeActive) {
      return
    }

    const requestDetailFrame = () => {
      const terminal = terminalListRef.current.find((item) => {
        const clientId = item.clientId || (item as any).id
        return clientId === screenshotTerminalId
      })
      if (!terminal || screenshotDetailRequestIdsRef.current.size > 0) {
        return
      }
      handleRequestScreenshot(terminal, {
        profile: "detail",
        keepImage: true,
        showLoading: false,
        updatePreview: false,
        quiet: true,
      })
    }

    requestDetailFrame()
    const timer = window.setInterval(
      requestDetailFrame,
      DETAIL_SCREENSHOT_REFRESH_INTERVAL,
    )

    return () => {
      window.clearInterval(timer)
    }
  }, [handleRequestScreenshot, remoteClickModeActive, screenshotTerminalId])

  return (
    <div className="xbot-page">
      <div className="xbot-page-header">
        <h1 className="xbot-page-title">远程终端</h1>
        <p className="xbot-page-description">当前在线终端数：{onlineCount}</p>
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <div className="xbot-table-toolbar">
          <div className="xbot-toolbar-group">
            <TabsList>
              <TabsTrigger value="monitor">监控预览</TabsTrigger>
              <TabsTrigger value="history">运行记录</TabsTrigger>
            </TabsList>
          </div>

          <div className="xbot-toolbar-group">
            {activeTab === "monitor" && (
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  setMonitorView((current) =>
                    current === "cards" ? "list" : "cards",
                  )
                }
                title={
                  monitorView === "cards" ? "切换到列表视图" : "切换到卡片视图"
                }
              >
                {monitorView === "cards" ? (
                  <LayoutList className="size-4" />
                ) : (
                  <LayoutGrid className="size-4" />
                )}
                {monitorView === "cards" ? "列表视图" : "卡片视图"}
              </Button>
            )}
            {activeTab === "history" && (
              <div className="relative w-full sm:w-80">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={historySearch}
                  onChange={(event) => setHistorySearch(event.target.value)}
                  placeholder="搜索终端、应用或结果..."
                  className="pl-9"
                />
              </div>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={() => setTokenOpen(true)}
            >
              <Key className="size-4" /> 令牌管理
            </Button>
            <Button variant="outline" size="sm" onClick={handleRefresh}>
              <RefreshCw className="size-4" /> 刷新
            </Button>
          </div>
        </div>

        <TabsContent value="monitor">
          {terminalList.length === 0 ? (
            <div className="rounded-lg border py-10 text-center text-sm text-muted-foreground">
              暂无终端，或尚未绑定终端令牌
            </div>
          ) : monitorView === "list" ? (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>终端</TableHead>
                  <TableHead>终端 ID</TableHead>
                  <TableHead>主机名</TableHead>
                  <TableHead>系统</TableHead>
                  <TableHead>状态</TableHead>
                  <TableHead>最后心跳</TableHead>
                  <TableHead className={cn("w-44", stickyActionHeadClass)}>
                    操作
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {terminalList.map((terminal: any) => (
                  <TableRow key={terminal.clientId || terminal.id}>
                    <TableCell className="py-2.5">
                      <div className="flex items-center gap-2">
                        <span
                          className={cn(
                            "inline-block size-2 shrink-0 rounded-full",
                            isTerminalRunning(terminal)
                              ? "bg-emerald-500"
                              : "bg-foreground",
                          )}
                        />
                        <Monitor className="size-4 shrink-0" />
                        <span className="truncate text-xs">
                          {getTerminalDisplayName(terminal)}
                        </span>
                      </div>
                    </TableCell>

                    <TableCell className="py-2.5 font-mono text-xs text-muted-foreground">
                      {terminal.clientId || terminal.id}
                    </TableCell>

                    <TableCell className="py-2.5 text-xs text-muted-foreground">
                      {terminal.hostname || "-"}
                    </TableCell>

                    <TableCell className="py-2.5">
                      <Badge variant="outline" className="text-xs">
                        {terminal.os || "未知"}
                      </Badge>
                    </TableCell>

                    <TableCell className="py-2.5">
                      <Badge
                        variant="outline"
                        className={cn(
                          "text-xs",
                          getTerminalStatusBadgeClassName(
                            isTerminalRunning(terminal),
                          ),
                        )}
                      >
                        {getTerminalStatusText(terminal)}
                      </Badge>
                    </TableCell>

                    <TableCell className="py-2.5 text-xs text-muted-foreground">
                      {terminal.lastHeartbeat
                        ? new Date(terminal.lastHeartbeat * 1000).toLocaleString()
                        : "-"}
                    </TableCell>

                    <TableCell
                      className={cn("w-44 py-2.5", stickyActionCellClass)}
                    >
                      <TerminalActionButtons
                        onDispatch={() =>
                          setDispatchClient(terminal.clientId || terminal.id)
                        }
                        onScreenshot={() => handleRequestScreenshot(terminal)}
                        onLiveLog={() => openLiveLogForTerminal(terminal)}
                        onHistory={() => openHistoryForTerminal(terminal)}
                        onStop={() =>
                          setStopTarget(terminal.clientId || terminal.id)
                        }
                      />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
              {terminalList.map((terminal) => {
                const clientId = terminal.clientId || (terminal as any).id
                const isRunning = isTerminalRunning(terminal)
                const preview = terminalScreenshots[clientId] || {
                  imageSrc: null,
                  capturedAt: null,
                  width: null,
                  height: null,
                  loading: false,
                  error: null,
                }
                const terminalName =
                  terminal.clientName || terminal.hostname || clientId
                const previewUpdatedText = preview.capturedAt
                  ? new Date(preview.capturedAt).toLocaleTimeString("zh-CN", {
                      hour12: false,
                    })
                  : "-"
                const lastHeartbeatText = terminal.lastHeartbeat
                  ? new Date(terminal.lastHeartbeat * 1000).toLocaleString(
                      "zh-CN",
                      { hour12: false },
                    )
                  : "-"
                const openPreview = () => {
                  setScreenshotTerminalId(clientId)
                  setScreenshotTerminalName(terminalName)
                  setScreenshotRequestId(null)
                  setScreenshotImageSrc(preview.imageSrc)
                  setScreenshotCapturedAt(preview.capturedAt)
                  setScreenshotImageSize({
                    width: preview.width,
                    height: preview.height,
                  })
                  setScreenshotLoading(true)
                  handleRequestScreenshot(terminal, {
                    profile: "detail",
                    keepImage: true,
                    showLoading: true,
                    updatePreview: false,
                  })
                }

                return (
                  <div
                    key={clientId}
                    className="overflow-hidden rounded-lg border bg-card"
                  >
                    <div className="relative">
                      <div
                        role="button"
                        tabIndex={0}
                        className="group block w-full cursor-pointer text-left outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
                        onClick={openPreview}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault()
                            openPreview()
                          }
                        }}
                      >
                        <div className="relative aspect-video overflow-hidden bg-muted">
                          <div className="absolute inset-x-0 top-0 z-10 flex items-center justify-between gap-2 bg-linear-to-b from-background/80 via-background/35 to-transparent p-2">
                            <div className="min-w-0 rounded-md bg-background/75 px-2 py-1 backdrop-blur-sm">
                              <div
                                className="flex min-w-0 items-center gap-2"
                                title={`${getTerminalStatusText(terminal)}，最后心跳 ${lastHeartbeatText}`}
                              >
                                <span
                                  className={cn(
                                    "inline-block size-2 shrink-0 rounded-full",
                                    isRunning
                                      ? "bg-emerald-500"
                                      : "bg-foreground",
                                  )}
                                />
                                <span className="truncate text-xs font-medium">
                                  {terminalName}
                                </span>
                              </div>
                            </div>
                            <div className="flex shrink-0 items-center gap-1.5">
                              <Button
                                type="button"
                                variant="secondary"
                                size="icon"
                                className="size-7 bg-background/80 backdrop-blur-sm"
                                onClick={(event) => {
                                  event.stopPropagation()
                                  handleRequestScreenshot(terminal, {
                                    silent: true,
                                    profile: "preview",
                                  })
                                }}
                                title="刷新截图"
                              >
                                <RefreshCw className="size-3" />
                              </Button>
                            </div>
                          </div>

                          {preview.imageSrc ? (
                            <img
                              src={preview.imageSrc}
                              alt={`${terminalName} 监控预览`}
                              className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
                            />
                          ) : preview.loading ? (
                            <div className="flex h-full items-center justify-center gap-2 text-sm text-muted-foreground">
                              <Loader2 className="size-4 animate-spin" />
                              正在请求截图...
                            </div>
                          ) : (
                            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                              {preview.error || "暂未获取到截图"}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-col gap-2 border-t px-3 py-3">
                      <div className="flex min-w-0 items-center justify-between gap-3 text-xs text-muted-foreground">
                        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                          <span className="truncate">
                            主机名 {terminal.hostname || "-"}
                          </span>
                          <span className="truncate">
                            系统 {terminal.os || "未知"}
                          </span>
                        </div>
                        <span className="shrink-0 text-[11px] text-muted-foreground">
                          更新 {previewUpdatedText}
                        </span>
                      </div>

                      <div className="flex items-center justify-between gap-3">
                        <TerminalActionButtons
                          size="icon"
                          onDispatch={() => setDispatchClient(clientId)}
                          onScreenshot={openPreview}
                          onLiveLog={() => openLiveLogForTerminal(terminal)}
                          onHistory={() => openHistoryForTerminal(terminal)}
                          onStop={() => setStopTarget(clientId)}
                        />
                        <span
                          className="shrink-0 font-mono text-[11px] text-muted-foreground"
                          title={`终端 ID ${clientId}`}
                        >
                          {String(clientId).slice(0, 8)}
                        </span>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </TabsContent>

        <TabsContent value="history">
          <div className="xbot-table-section">
            {executionsLoading ? (
              <div className="rounded-lg border py-10 text-center text-sm text-muted-foreground">
                正在加载运行记录...
              </div>
            ) : filteredExecutions.length === 0 ? (
              <div className="rounded-lg border py-10 text-center text-sm text-muted-foreground">
                {normalizedHistorySearch
                  ? "没有匹配的运行记录"
                  : "暂无运行记录"}
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>终端</TableHead>
                    <TableHead>应用</TableHead>
                    <TableHead>状态</TableHead>
                    <TableHead>开始时间</TableHead>
                    <TableHead>耗时</TableHead>
                    <TableHead>结果</TableHead>
                    <TableHead
                      className={cn("w-40 text-right", stickyActionHeadClass)}
                    >
                      操作
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredExecutions.map((execution) => (
                    <TableRow key={execution.id}>
                      <TableCell className="min-w-0 py-2.5">
                        <div className="flex min-w-0 items-center gap-2">
                          <span className="truncate font-medium">
                            {execution.client_name || execution.client_id}
                          </span>
                          <span
                            className="truncate font-mono text-[11px] text-muted-foreground"
                            title={execution.client_id}
                          >
                            {execution.client_id}
                          </span>
                        </div>
                      </TableCell>

                      <TableCell className="min-w-0 py-2.5">
                        <div
                          className="flex min-w-0 items-center gap-2"
                          title={`App ID: ${execution.app_id || "-"}\nParams: ${formatParams(execution.params)}`}
                        >
                          <span className="truncate font-medium">
                            {execution.app_name || execution.app_id || "-"}
                          </span>
                          <span className="truncate font-mono text-[11px] text-muted-foreground">
                            {execution.app_id || "-"}
                          </span>
                        </div>
                      </TableCell>

                      <TableCell className="py-2.5">
                        <Badge
                          variant={getExecutionStatusVariant(execution.status)}
                        >
                          {execution.status}
                        </Badge>
                      </TableCell>

                      <TableCell className="py-2.5 text-xs text-muted-foreground">
                        {formatDateTime(execution.started_at, appTimezone)}
                      </TableCell>

                      <TableCell className="py-2.5 text-xs text-muted-foreground">
                        {formatDuration(execution.duration)}
                      </TableCell>

                      <TableCell className="max-w-xs py-2.5">
                        <ExecutionResultCell execution={execution} />
                      </TableCell>

                      <TableCell
                        className={cn(
                          "py-2.5 text-right",
                          stickyActionCellClass,
                        )}
                      >
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onMouseEnter={() =>
                              prefetchHistoryLogWindow(execution.id)
                            }
                            onClick={(event) => {
                              event.stopPropagation()
                              setLiveLogClientId(null)
                              setLiveLogClientName("")
                              startTransition(() => {
                                setHistoryExecution(execution)
                              })
                            }}
                          >
                            查看日志
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="text-destructive hover:text-destructive"
                            onClick={(event) => {
                              event.stopPropagation()
                              setDeleteExecutionTarget(execution)
                            }}
                          >
                            删除
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        </TabsContent>
      </Tabs>

      <TokenDialog open={tokenOpen} onOpenChange={setTokenOpen} />

      {dispatchClient && (
        <DispatchDialog
          open={!!dispatchClient}
          onOpenChange={() => {
            setDispatchClient(null)
            setDispatchPortalContainer(null)
          }}
          clientId={dispatchClient}
          portalContainer={dispatchPortalContainer}
          send={send}
          onMessage={onMessage}
        />
      )}

      <ExecutionLogDialog
        open={isLiveDialogOpen || isHistoryDialogOpen}
        onOpenChange={(open) => {
          if (!open) {
            setLiveLogClientId(null)
            setLiveLogClientName("")
            setLogLevelFilter("all")
            setLiveLogSearchQuery("")
            setLiveLogSearchMatches([])
            setLiveLogSearchActiveIndex(0)
            setHistoryExecution(null)
            setHistoryLogWindow(null)
          }
        }}
        title={dialogTitle}
        subtitle={dialogSubtitle}
        logs={
          isHistoryDialogOpen && historyLogError
            ? [`[ERROR] ${historyLogError}`]
            : dialogLogs
        }
        isLoading={dialogLoading}
        searchQuery={
          isHistoryDialogOpen ? historyLogSearchQuery : liveLogSearchQuery
        }
        searchPlaceholder={
          isHistoryDialogOpen ? "搜索全部历史日志..." : "搜索当前实时日志..."
        }
        searchResultText={
          isHistoryDialogOpen
            ? historyLogSearchQuery.trim()
              ? historyLogSearchTotalMatches === 0
                ? "0"
                : historyLogSearchTotalMatches > historyLogSearchMatches.length
                  ? `${historyLogSearchActiveIndex + 1}/${historyLogSearchMatches.length} · 共${historyLogSearchTotalMatches}`
                  : `${historyLogSearchActiveIndex + 1}/${historyLogSearchTotalMatches}`
              : undefined
            : liveLogSearchQuery.trim()
              ? liveLogSearchMatches.length === 0
                ? "0"
                : `${liveLogSearchActiveIndex + 1}/${liveLogSearchMatches.length}`
              : undefined
        }
        searchCanNavigate={
          isHistoryDialogOpen
            ? historyLogSearchMatches.length > 0
            : liveLogSearchMatches.length > 0
        }
        isSearching={isHistoryDialogOpen && historyLogSearchLoading}
        highlightedIndex={
          isHistoryDialogOpen
            ? activeHistoryMatchLocalIndex
            : activeLiveMatchIndex
        }
        showLevelFilter
        levelFilter={logLevelFilter}
        onLevelFilterChange={(value) => setLogLevelFilter(value)}
        onSearchChange={(value) => {
          if (isHistoryDialogOpen) {
            void performHistoryLogSearch(value)
          } else {
            setLiveLogSearchQuery(value)
          }
        }}
        onSearchNext={() => {
          if (isHistoryDialogOpen) {
            void moveHistoryMatch(1)
          } else {
            moveLiveMatch(1)
          }
        }}
        onSearchPrev={() => {
          if (isHistoryDialogOpen) {
            void moveHistoryMatch(-1)
          } else {
            moveLiveMatch(-1)
          }
        }}
        hasMoreBefore={
          isHistoryDialogOpen && !!historyLogWindow?.has_more_before
        }
        hasMoreAfter={isHistoryDialogOpen && !!historyLogWindow?.has_more_after}
        isLoadingMoreBefore={historyLogLoadingBefore}
        isLoadingMoreAfter={historyLogLoadingAfter}
        onLoadMoreBefore={() => {
          if (isHistoryDialogOpen) {
            void loadOlderHistoryLogs()
          }
        }}
        onLoadMoreAfter={() => {
          if (isHistoryDialogOpen) {
            void loadNewerHistoryLogs()
          }
        }}
      />

      <ScreenshotPreviewDialog
        open={!!screenshotTerminalId}
        onOpenChange={(open) => {
          if (!open) {
            setScreenshotTerminalId(null)
            setScreenshotTerminalName("")
            setScreenshotRequestId(null)
            setScreenshotImageSrc(null)
            setScreenshotCapturedAt(null)
            setScreenshotImageSize({ width: null, height: null })
            setScreenshotLoading(false)
            setRemoteClickModeActive(false)
            screenshotDetailRequestIdsRef.current.forEach((requestId) => {
              screenshotPendingRequestIdsRef.current.delete(requestId)
              screenshotQuietRequestIdsRef.current.delete(requestId)
            })
            screenshotDetailRequestIdsRef.current.clear()
            setRemotePointerPendingCount(0)
            remotePointerRequestIdsRef.current.clear()
            setRemoteTextPendingCount(0)
            remoteTextRequestIdsRef.current.clear()
          }
        }}
        onDispatch={(portalContainer) => {
          setDispatchPortalContainer(portalContainer ?? null)
          if (screenshotTerminalId) {
            setDispatchClient(screenshotTerminalId)
          }
        }}
        onRefresh={() => {
          const terminal = terminalList.find((item) => {
            const clientId = item.clientId || (item as any).id
            return clientId === screenshotTerminalId
          })
          if (!terminal) {
            toast.showErrorToast("未找到当前终端")
            return
          }
          handleRequestScreenshot(terminal, { profile: "detail" })
        }}
        onRemoteClick={handleRemoteScreenshotClick}
        onRemoteClickModeChange={handleRemoteClickModeChange}
        onRemoteTextSend={handleRemoteTextSend}
        onRemoteKeySend={handleRemoteKeySend}
        terminalName={screenshotTerminalName}
        imageSrc={screenshotImageSrc}
        capturedAt={screenshotCapturedAt}
        imageWidth={screenshotImageSize.width}
        imageHeight={screenshotImageSize.height}
        isLoading={screenshotLoading}
        remoteClickEnabled={!!screenshotTerminalId && !screenshotLoading}
        remoteClickPending={remotePointerPendingCount > 0}
        remoteTextPending={remoteTextPendingCount > 0}
      />

      <AlertDialog open={!!stopTarget} onOpenChange={() => setStopTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>停止运行</AlertDialogTitle>
            <AlertDialogDescription>
              {`确定要向终端 ${stopTarget} 发送停止指令吗？`}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              onClick={() => stopTarget && handleStop(stopTarget)}
            >
              确认停止
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      <AlertDialog
        open={!!deleteExecutionTarget}
        onOpenChange={(open) => {
          if (!open && !deleteExecutionMutation.isPending) {
            setDeleteExecutionTarget(null)
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>删除运行记录</AlertDialogTitle>
            <AlertDialogDescription>
              删除后将同时清空这条运行记录及其日志，且无法恢复。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleteExecutionMutation.isPending}>
              取消
            </AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              disabled={deleteExecutionMutation.isPending}
              onClick={(event) => {
                event.preventDefault()
                if (!deleteExecutionTarget) return
                deleteExecutionMutation.mutate(deleteExecutionTarget.id)
              }}
            >
              {deleteExecutionMutation.isPending ? "删除中..." : "确认删除"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}

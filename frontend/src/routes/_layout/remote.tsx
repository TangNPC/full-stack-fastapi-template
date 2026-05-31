import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import {
  Check,
  ChevronsUpDown,
  Copy,
  FileText,
  Key,
  Loader2,
  Monitor,
  Plus,
  RefreshCw,
  Search,
  Send,
  Square,
  ToggleLeft,
  ToggleRight,
  Trash2,
  Unlink,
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

const POLL_INTERVAL = 5000
const HISTORY_LOG_PAGE_SIZE = 500
const HISTORY_LOG_REFRESH_INTERVAL = 3000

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
          isSuccess ? "bg-emerald-500" : "bg-destructive",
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

const stickyActionCellClass =
  "sticky right-0 z-10 bg-background shadow-[-12px_0_12px_-12px_rgba(0,0,0,0.18)]"

const stickyActionHeadClass = cn(
  stickyActionCellClass,
  "z-20 bg-muted/95 backdrop-blur supports-[backdrop-filter]:bg-muted/80",
)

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
            <div className="rounded-md border border-green-200 bg-green-50 p-3 dark:border-green-800 dark:bg-green-950">
              <p className="text-sm font-medium text-green-800 dark:text-green-200">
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
                          <ToggleRight className="size-4 text-green-500" />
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
                          <Unlink className="size-3.5 text-orange-500" />
                        </Button>
                      )}

                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7"
                        onClick={() => handleCopy(token.token || "", token.id)}
                      >
                        {copiedId === token.id ? (
                          <Check className="size-3.5 text-green-500" />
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
  send,
  onMessage,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  clientId: string
  send: (data: Record<string, unknown>) => boolean
  onMessage: (type: string, handler: (data: any) => void) => () => void
}) {
  const toast = useCustomToast()
  const [appId, setAppId] = useState("")
  const [params, setParams] = useState("{}")
  const [tokenRequesting, setTokenRequesting] = useState(false)
  const [clientToken, setClientToken] = useState<string | null>(null)
  const [appOptions, setAppOptions] = useState<
    { value: string; label: string }[]
  >([])
  const [appSearchLoading, setAppSearchLoading] = useState(false)
  const [appSearchOpen, setAppSearchOpen] = useState(false)
  const [appSearchQuery, setAppSearchQuery] = useState("")
  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const dispatchMutation = useMutation({
    mutationFn: (data: DispatchCommandIn) =>
      DefaultService.dispatchCommand({ requestBody: data }),
    onSuccess: () => {
      toast.showSuccessToast?.("下发成功")
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  useEffect(() => {
    if (!open) return

    setAppId("")
    setAppOptions([])
    setClientToken(null)
    setParams("{}")
    setAppSearchQuery("")
    setTokenRequesting(true)

    const requestId = `token-req-${Date.now()}`
    send({ type: "REQUEST_TOKEN", clientId, requestId })

    const unsubscribe = onMessage("TOKEN_RESPONSE", (data: any) => {
      if (data.requestId === requestId || data.clientId === clientId) {
        if (data.token) setClientToken(data.token)
        setTokenRequesting(false)
      }
    })

    const timeout = setTimeout(() => {
      setTokenRequesting(false)
    }, 5000)

    return () => {
      unsubscribe()
      clearTimeout(timeout)
    }
  }, [open, clientId, send, onMessage])

  const handleAppSearch = useCallback(
    (query: string) => {
      if (!clientToken) return

      if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
      if (!query.trim()) {
        setAppOptions([])
        return
      }

      searchTimerRef.current = setTimeout(async () => {
        setAppSearchLoading(true)
        try {
          const response = await WinrobotService.getAppsWithToken({
            requestBody: {
              token: clientToken,
              page: 1,
              size: 50,
              name: query,
            },
          })
          setAppOptions(
            response.results.map((app: WinrobotApp) => ({
              value: app.app_id,
              label: app.name,
            })),
          )
        } catch (error: any) {
          toast.showErrorToast?.(error?.message || "搜索应用失败")
          setAppOptions([])
        } finally {
          setAppSearchLoading(false)
        }
      }, 300)
    },
    [clientToken, toast],
  )

  const selectedLabel = appId
    ? appOptions.find((option) => option.value === appId)?.label || appId
    : ""

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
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
                  className="w-[var(--radix-popover-trigger-width)] p-0"
                  align="start"
                >
                  <div className="flex items-center border-b px-3">
                    <Search className="mr-2 size-4 shrink-0 opacity-50" />
                    <input
                      className="flex h-9 w-full rounded-md bg-transparent py-3 text-sm outline-none placeholder:text-muted-foreground"
                      placeholder="搜索应用..."
                      value={appSearchQuery}
                      onChange={(e) => {
                        setAppSearchQuery(e.target.value)
                        handleAppSearch(e.target.value)
                      }}
                    />
                  </div>

                  <div className="max-h-48 overflow-y-auto">
                    {appSearchLoading ? (
                      <div className="flex items-center justify-center py-6">
                        <Loader2 className="size-4 animate-spin text-muted-foreground" />
                      </div>
                    ) : appOptions.length === 0 ? (
                      <div className="py-6 text-center text-sm text-muted-foreground">
                        {appSearchQuery ? "未找到匹配应用" : "请输入关键词搜索"}
                      </div>
                    ) : (
                      appOptions.map((option) => (
                        <button
                          key={option.value}
                          type="button"
                          className={cn(
                            "flex w-full cursor-pointer items-center gap-2 px-3 py-2 text-left text-sm hover:bg-accent",
                            appId === option.value && "bg-accent",
                          )}
                          onClick={() => {
                            setAppId(option.value)
                            setAppSearchQuery("")
                            setAppSearchOpen(false)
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
                  onChange={(e) => setAppId(e.target.value)}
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
  const [stopTarget, setStopTarget] = useState<string | null>(null)
  const [deleteExecutionTarget, setDeleteExecutionTarget] =
    useState<ClientExecution | null>(null)
  const [liveLogClientId, setLiveLogClientId] = useState<string | null>(null)
  const [liveLogClientName, setLiveLogClientName] = useState("")
  const [logLevelFilter, setLogLevelFilter] = useState<LogLevelFilter>("all")
  const [liveLogSearchQuery, setLiveLogSearchQuery] = useState("")
  const [liveLogSearchMatches, setLiveLogSearchMatches] = useState<number[]>([])
  const [liveLogSearchActiveIndex, setLiveLogSearchActiveIndex] = useState(0)
  const [activeTab, setActiveTab] = useState("terminals")
  const [historySearch, setHistorySearch] = useState("")
  const [historyExecution, setHistoryExecution] =
    useState<ClientExecution | null>(null)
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

  const { data: terminals, refetch: refetchTerminals } = useQuery<any[]>({
    queryKey: ["terminals"],
    queryFn: () => DefaultService.getTerminals() as Promise<any[]>,
    refetchInterval: POLL_INTERVAL,
  })

  const { data: appTimezone } = useQuery<string>({
    queryKey: ["app-timezone"],
    queryFn: async () =>
      (await UtilsService.getAppTimezone()).timezone || "UTC",
    staleTime: Number.POSITIVE_INFINITY,
  })

  const terminalList: TerminalClientInfo[] = Array.isArray(terminals)
    ? terminals
    : []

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

  const { data: executions = [], isLoading: executionsLoading } = useQuery<
    ClientExecution[]
  >({
    queryKey: ["client-executions"],
    queryFn: () => DefaultService.getClientExecutions({ skip: 0, limit: 100 }),
    refetchInterval: POLL_INTERVAL,
  })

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

  const handleStop = (clientId: string) => {
    send({ type: "STOP_CLIENT", clientId })
    toast.showSuccessToast?.("停止指令已发送")
    setStopTarget(null)
  }

  const onlineCount = terminalList.length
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

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">远程终端</h1>
        <p className="text-muted-foreground">当前在线终端数：{onlineCount}</p>
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 flex-wrap">
            <TabsList>
              <TabsTrigger value="terminals">终端列表</TabsTrigger>
              <TabsTrigger value="history">运行记录</TabsTrigger>
            </TabsList>
          </div>

          <div className="flex items-center gap-2">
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

        <TabsContent value="terminals">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>终端</TableHead>
                <TableHead>终端 ID</TableHead>
                <TableHead>主机名</TableHead>
                <TableHead>系统</TableHead>
                <TableHead>状态</TableHead>
                <TableHead>最后心跳</TableHead>
                <TableHead className={cn("w-28", stickyActionHeadClass)}>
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
                          terminal.engineStatus?.status === "running" ||
                            (terminal.lastLogTime &&
                              Date.now() / 1000 - terminal.lastLogTime < 10)
                            ? "bg-orange-500"
                            : "bg-green-500",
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
                    {(() => {
                      const isRunning =
                        terminal.engineStatus?.status === "running" ||
                        (terminal.lastLogTime &&
                          Date.now() / 1000 - terminal.lastLogTime < 10)
                      return (
                        <Badge
                          variant={isRunning ? "default" : "secondary"}
                          className="text-xs"
                        >
                          {isRunning ? "运行中" : "空闲"}
                        </Badge>
                      )
                    })()}
                  </TableCell>

                  <TableCell className="py-2.5 text-xs text-muted-foreground">
                    {terminal.lastHeartbeat
                      ? new Date(terminal.lastHeartbeat * 1000).toLocaleString()
                      : "-"}
                  </TableCell>

                  <TableCell className={cn("py-2.5", stickyActionCellClass)}>
                    <div className="flex gap-1">
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8"
                            onClick={(event) => {
                              event.stopPropagation()
                              setDispatchClient(
                                terminal.clientId || terminal.id,
                              )
                            }}
                          >
                            <Send className="size-3.5" />
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent>下发应用</TooltipContent>
                      </Tooltip>

                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8"
                            onClick={(event) => {
                              event.stopPropagation()
                              setHistoryExecution(null)
                              setLiveLogClientId(
                                terminal.clientId || terminal.id,
                              )
                              setLiveLogClientName(
                                terminal.hostname ||
                                  terminal.clientId ||
                                  terminal.id,
                              )
                            }}
                          >
                            <FileText className="size-3.5" />
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent>查看实时日志</TooltipContent>
                      </Tooltip>

                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8"
                            onClick={(event) => {
                              event.stopPropagation()
                              setActiveTab("history")
                              setHistorySearch(terminal.clientId || terminal.id)
                            }}
                          >
                            <Monitor className="size-3.5" />
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent>筛选该终端记录</TooltipContent>
                      </Tooltip>

                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8 text-destructive"
                            onClick={(event) => {
                              event.stopPropagation()
                              setStopTarget(terminal.clientId || terminal.id)
                            }}
                          >
                            <Square className="size-3.5" />
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent>停止运行</TooltipContent>
                      </Tooltip>
                    </div>
                  </TableCell>
                </TableRow>
              ))}

              {terminalList.length === 0 && (
                <TableRow>
                  <TableCell
                    colSpan={7}
                    className="text-center text-muted-foreground"
                  >
                    暂无在线终端
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </TabsContent>

        <TabsContent value="history">
          <div className="space-y-4">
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
          onOpenChange={() => setDispatchClient(null)}
          clientId={dispatchClient}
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

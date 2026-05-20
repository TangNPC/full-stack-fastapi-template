import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"
import {
  Plus,
  Trash2,
  Copy,
  Check,
  Unlink,
  Monitor,
  Send,
  Square,
  FileText,
  RefreshCw,
  Key,
  ToggleLeft,
  ToggleRight,
  Loader2,
  Maximize,
  Minimize,
  Terminal,
  X,
} from "lucide-react"

import {
  type TerminalTokenPublic,
  TerminalTokensService,
  DefaultService,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { LoadingButton } from "@/components/ui/loading-button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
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
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import useCustomToast from "@/hooks/useCustomToast"

const POLL_INTERVAL = 5000

export const Route = createFileRoute("/_layout/remote")({
  component: Remote,
  head: () => ({ meta: [{ title: "终端管理 - XbotProject" }] }),
})

function TokenDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (v: boolean) => void }) {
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
    mutationFn: (id: number) => TerminalTokensService.deleteToken({ tokenId: id }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const unbindMutation = useMutation({
    mutationFn: (id: number) => TerminalTokensService.unbindToken({ tokenId: id }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const toggleMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      TerminalTokensService.updateToken({ tokenId: id, requestBody: { is_active: isActive } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["terminal-tokens"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const handleCopy = async (token: string, id: number) => {
    let copied = false
    try { await navigator.clipboard.writeText(token); copied = true } catch {}
    if (!copied) {
      const ta = document.createElement('textarea')
      ta.value = token
      ta.style.position = 'fixed'
      ta.style.left = '-9999px'
      document.body.appendChild(ta)
      ta.focus()
      ta.select()
      try { copied = document.execCommand('copy') } catch {}
      document.body.removeChild(ta)
    }
    if (copied) {
      setCopiedId(id)
      toast.showSuccessToast?.("已复制")
      setTimeout(() => setCopiedId(null), 2000)
    }
  }

  const handleCreate = () => {
    if (!name.trim()) return
    createMutation.mutate({ name: name.trim() })
  }

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) setNewToken(null); onOpenChange(v); }}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>终端令牌管理</DialogTitle>
        </DialogHeader>
        <div className="space-y-4">
          {newToken && (
            <div className="bg-green-50 dark:bg-green-950 border border-green-200 dark:border-green-800 rounded-md p-3">
              <p className="text-sm font-medium text-green-800 dark:text-green-200">
                新令牌已创建（仅显示一次，请复制保存）:
              </p>
              <code className="text-sm mt-1 break-all block select-all">{newToken}</code>
              <Button
                size="sm"
                variant="outline"
                className="mt-2"
                onClick={() => {
                  navigator.clipboard.writeText(newToken)
                  toast.showSuccessToast?.("已复制")
                }}
              >
                <Copy className="size-3.5" /> 复制
              </Button>
            </div>
          )}

          <div className="flex items-center gap-2">
            <Input
              placeholder="令牌名称（如：张三的电脑）"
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
              创建
            </Button>
          </div>

          <div className="space-y-2 max-h-64 overflow-y-auto">
            {(!tokens || tokens.length === 0) ? (
              <p className="text-center text-sm text-muted-foreground py-4">
                暂无令牌，创建一个吧
              </p>
            ) : (
              tokens.map((t) => (
                <div key={t.id} className="rounded-lg border p-3 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="text-sm font-medium truncate">{t.name}</span>
                      {t.is_active ? (
                        <Badge variant="secondary" className="text-xs shrink-0">启用</Badge>
                      ) : (
                        <Badge variant="outline" className="text-xs shrink-0 text-muted-foreground">禁用</Badge>
                      )}
                      {t.bind_machine ? (
                        <Badge variant="outline" className="text-xs shrink-0" title={`已绑定机器: ${t.bind_machine}`}>
                          已绑定
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="text-xs shrink-0 text-muted-foreground">
                          未绑定
                        </Badge>
                      )}
                    </div>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7"
                        onClick={() => toggleMutation.mutate({ id: t.id, isActive: !t.is_active })}
                        title={t.is_active ? "禁用" : "启用"}
                      >
                        {t.is_active ? (
                          <ToggleRight className="size-4 text-green-500" />
                        ) : (
                          <ToggleLeft className="size-4 text-muted-foreground" />
                        )}
                      </Button>
                      {t.bind_machine && (
                        <Button
                          size="icon"
                          variant="ghost"
                          className="size-7"
                          onClick={() => unbindMutation.mutate(t.id)}
                          title="解除机器码绑定"
                        >
                          <Unlink className="size-3.5 text-orange-500" />
                        </Button>
                      )}
                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7"
                        onClick={() => handleCopy(t.token || "", t.id)}
                      >
                        {copiedId === t.id ? (
                          <Check className="size-3.5 text-green-500" />
                        ) : (
                          <Copy className="size-3.5" />
                        )}
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        className="size-7 text-destructive"
                        onClick={() => deleteMutation.mutate(t.id)}
                      >
                        <Trash2 className="size-3.5" />
                      </Button>
                    </div>
                  </div>
                  <code className="text-xs text-muted-foreground break-all block">
                    {t.token}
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
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  clientId: string
}) {
  const toast = useCustomToast()
  const [appId, setAppId] = useState("")
  const [params, setParams] = useState("{}")

  const dispatchMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) =>
      DefaultService.dispatchCommand({ requestBody: data }),
    onSuccess: () => {
      toast.showSuccessToast?.("指令已下发")
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>下发指令</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 py-2">
          <div className="grid gap-2">
            <Label>目标终端</Label>
            <Input value={clientId} disabled />
          </div>
          <div className="grid gap-2">
            <Label>应用 ID / UUID</Label>
            <Input
              value={appId}
              onChange={(e) => setAppId(e.target.value)}
              placeholder="输入应用的 UUID"
            />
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

function renderLogLine(log: string) {
  const match = log.match(/^(\[[^\]]+\])(.*)$/)
  if (match) {
    return (
      <>
        <span className="text-cyan-400">{match[1]}</span>
        <span className="text-green-400">{match[2]}</span>
      </>
    )
  }
  return <span className="text-green-400">{log}</span>
}

function LogDialog({
  open,
  onOpenChange,
  clientName,
  clientId,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  clientName: string
  clientId: string
}) {
  const [isFullscreen, setIsFullscreen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const stickyRef = useRef(true)

  const { data: logData, isLoading } = useQuery<any>({
    queryKey: ["client-logs", clientId],
    queryFn: () => DefaultService.getLogs({ clientId }),
    enabled: open,
    refetchInterval: 3000,
  })

  const logs: string[] = (() => {
    const raw = (logData as any)?.logs
    if (!Array.isArray(raw)) return []
    return raw.map((entry: any) =>
      typeof entry === "string" ? entry : entry.message || entry.text || JSON.stringify(entry)
    )
  })()

  // Auto-scroll on open
  useEffect(() => {
    if (!open) return
    const el = containerRef.current
    if (!el) return
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        el.scrollTop = el.scrollHeight
        stickyRef.current = true
      })
    })
  }, [open])

  // Auto-scroll on new logs (sticky)
  useEffect(() => {
    const el = containerRef.current
    if (!el || !stickyRef.current) return
    requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight
    })
  }, [logs])

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className={
          isFullscreen
            ? "!w-screen !h-screen !max-w-none !max-h-none !rounded-none !p-0 flex flex-col transition-all duration-500"
            : "sm:max-w-4xl !h-[80vh] flex flex-col transition-all duration-500"
        }
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 pr-16">
            <Terminal className="size-4" />
            运行日志
          </DialogTitle>
          <DialogDescription>
            {clientName} · {clientId.slice(0, 8)}...
          </DialogDescription>
        </DialogHeader>

        {/* 右上角按钮组 */}
        <div className="absolute top-4 right-4 flex items-center gap-1">
          <button
            onClick={() => setIsFullscreen((f) => !f)}
            className="p-1 rounded opacity-70 hover:opacity-100 hover:bg-accent transition-all"
            title={isFullscreen ? "退出全屏" : "全屏"}
          >
            {isFullscreen ? <Minimize className="size-4" /> : <Maximize className="size-4" />}
          </button>
          <DialogClose className="ring-offset-background focus:ring-ring data-[state=open]:bg-accent data-[state=open]:text-muted-foreground rounded-xs opacity-70 transition-opacity hover:opacity-100 focus:ring-2 focus:ring-offset-2 focus:outline-hidden disabled:pointer-events-none [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4">
            <X />
            <span className="sr-only">Close</span>
          </DialogClose>
        </div>

        <div
          ref={containerRef}
          onScroll={(e) => {
            const el = e.currentTarget
            stickyRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40
          }}
          className={
            isFullscreen
              ? "flex-1 overflow-y-auto bg-black/90 rounded-md p-4 font-mono text-xs min-h-0 [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
              : "flex-1 overflow-y-auto bg-black/90 rounded-md p-4 font-mono text-xs min-h-[200px] max-h-[60vh] [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
          }
        >
          {isLoading ? (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              <Loader2 className="size-4 animate-spin mr-2" />
              加载日志...
            </div>
          ) : logs.length === 0 ? (
            <div className="text-muted-foreground text-center py-8">
              暂无日志，等待任务输出...
            </div>
          ) : (
            logs.map((log, i) => (
              <div key={i} className="leading-relaxed whitespace-pre-wrap break-all">
                {renderLogLine(log)}
              </div>
            ))
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

function Remote() {
  const toast = useCustomToast()
  const [tokenOpen, setTokenOpen] = useState(false)
  const [dispatchClient, setDispatchClient] = useState<string | null>(null)
  const [stopTarget, setStopTarget] = useState<string | null>(null)
  const [logClientId, setLogClientId] = useState<string | null>(null)
  const [logClientName, setLogClientName] = useState("")

  const { data: terminals } = useQuery<any[]>({
    queryKey: ["terminals"],
    queryFn: () => DefaultService.getTerminals() as Promise<any[]>,
    refetchInterval: POLL_INTERVAL,
  })

  const stopMutation = useMutation({
    mutationFn: (clientId: string) =>
      DefaultService.kickByToken({ requestBody: { client_id: clientId } }),
    onSuccess: () => {
      toast.showSuccessToast?.("已发送停止指令")
      setStopTarget(null)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const terminalList = Array.isArray(terminals) ? terminals : []
  const onlineCount = terminalList.length

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">终端管理</h1>
        <p className="text-muted-foreground">
          管理在线终端设备与连接状态 · 在线 {onlineCount}
        </p>
      </div>

      <div className="flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={() => setTokenOpen(true)}
        >
          <Key className="size-4" /> 令牌管理
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            // trigger refetch
          }}
        >
          <RefreshCw className="size-4" /> 刷新
        </Button>
      </div>

      <Table>
          <TableHeader>
            <TableRow>
              <TableHead>终端</TableHead>
              <TableHead>客户端 ID</TableHead>
              <TableHead>主机名</TableHead>
              <TableHead>系统</TableHead>
              <TableHead>状态</TableHead>
              <TableHead>最近心跳</TableHead>
              <TableHead className="w-28">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {terminalList.map((t: any) => (
              <TableRow key={t.clientId || t.id}>
                <TableCell>
                  <div className="flex items-center gap-2">
                    <span
                      className={`size-2 rounded-full inline-block shrink-0 ${
                        t.status === "running" ? "bg-orange-500" : "bg-green-500"
                      }`}
                    />
                    <Monitor className="size-4 shrink-0" />
                    <span className="truncate">{t.hostname || t.clientId || t.id}</span>
                  </div>
                </TableCell>
                <TableCell className="font-mono text-xs text-muted-foreground">{t.clientId || t.id}</TableCell>
                <TableCell>{t.hostname || "-"}</TableCell>
                <TableCell>
                  <Badge variant="outline" className="text-xs">{t.os || "未知"}</Badge>
                </TableCell>
                <TableCell>
                  <Badge variant={t.status === "running" ? "default" : "secondary"} className="text-xs">
                    {t.status === "running" ? "运行中" : "空闲"}
                  </Badge>
                </TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {t.lastHeartbeat
                    ? new Date(t.lastHeartbeat * 1000).toLocaleString()
                    : "-"}
                </TableCell>
                <TableCell>
                  <div className="flex gap-1">
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="size-8"
                          onClick={() => setDispatchClient(t.clientId || t.id)}
                        >
                          <Send className="size-3.5" />
                        </Button>
                      </TooltipTrigger>
                      <TooltipContent>下发指令</TooltipContent>
                    </Tooltip>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="size-8"
                          onClick={() => {
                            setLogClientId(t.clientId || t.id)
                            setLogClientName(t.hostname || t.clientId || t.id)
                          }}
                        >
                          <FileText className="size-3.5" />
                        </Button>
                      </TooltipTrigger>
                      <TooltipContent>查看日志</TooltipContent>
                    </Tooltip>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="size-8 text-destructive"
                          onClick={() => setStopTarget(t.clientId || t.id)}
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
                <TableCell colSpan={7} className="text-center text-muted-foreground">
                  暂无在线终端
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>

      <TokenDialog open={tokenOpen} onOpenChange={setTokenOpen} />

      {dispatchClient && (
        <DispatchDialog
          open={!!dispatchClient}
          onOpenChange={() => setDispatchClient(null)}
          clientId={dispatchClient}
        />
      )}

      <LogDialog
        open={!!logClientId}
        onOpenChange={() => setLogClientId(null)}
        clientId={logClientId || ""}
        clientName={logClientName}
      />

      <AlertDialog open={!!stopTarget} onOpenChange={() => setStopTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认停止</AlertDialogTitle>
            <AlertDialogDescription>
              确定要强制停止终端 "{stopTarget}" 的当前任务吗？
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              onClick={() => stopTarget && stopMutation.mutate(stopTarget)}
            >
              确认停止
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}

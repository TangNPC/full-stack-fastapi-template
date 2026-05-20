import { useMutation, useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"
import { Send, Terminal, Clock, Activity, Play } from "lucide-react"

import { DefaultService, ExecutionsService } from "@/client"
import type { TaskExecutionPublic } from "@/client"
import { Badge } from "@/components/ui/badge"
import { LoadingButton } from "@/components/ui/loading-button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import useCustomToast from "@/hooks/useCustomToast"

const POLL_INTERVAL = 10000

export const Route = createFileRoute("/_layout/dispatch")({
  component: Dispatch,
  head: () => ({ meta: [{ title: "指令下发 - XbotProject" }] }),
})

function statusBadge(status?: string) {
  const map: Record<string, { label: string; variant: "default" | "secondary" | "destructive" | "outline" }> = {
    success: { label: "成功", variant: "default" },
    failed: { label: "失败", variant: "destructive" },
    pending: { label: "等待中", variant: "secondary" },
    running: { label: "执行中", variant: "default" },
    timeout: { label: "超时", variant: "destructive" },
    cancelled: { label: "已取消", variant: "outline" },
  }
  const s = map[status || ""] || { label: status || "未知", variant: "outline" as const }
  return <Badge variant={s.variant}>{s.label}</Badge>
}

function Dispatch() {
  const toast = useCustomToast()
  const [selectedClient, setSelectedClient] = useState("")
  const [appId, setAppId] = useState("")
  const [params, setParams] = useState("{}")

  const { data: terminals } = useQuery<any[]>({
    queryKey: ["terminals"],
    queryFn: () => DefaultService.getTerminals() as Promise<any[]>,
    refetchInterval: POLL_INTERVAL,
  })

  const { data: executions } = useQuery<TaskExecutionPublic[]>({
    queryKey: ["executions"],
    queryFn: () => ExecutionsService.listExecutions({} as any),
    refetchInterval: POLL_INTERVAL,
  })

  const dispatchMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) =>
      DefaultService.dispatchCommand({ requestBody: data }),
    onSuccess: () => {
      toast.showSuccessToast?.("指令已下发")
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const terminalList = Array.isArray(terminals) ? terminals : []
  const recentExecutions = (executions || []).slice(0, 8)

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">指令下发</h1>
        <p className="text-muted-foreground">
          向终端设备下发远程指令 · 在线 {terminalList.length} 台
        </p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <Terminal className="size-3.5" /> 在线终端
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{terminalList.length}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <Play className="size-3.5" /> 今日执行
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{executions?.length || 0}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <Activity className="size-3.5" /> 成功率
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {executions?.length
                ? `${Math.round(
                    (executions.filter((e) => e.status === "success").length /
                      executions.length) *
                      100,
                  )}%`
                : "-"}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <Clock className="size-3.5" /> 最近更新
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm">
              {executions?.[0]?.created_at
                ? new Date(executions[0].created_at).toLocaleTimeString()
                : "-"}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">远程启动控制台</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <div className="grid gap-2">
              <Label>目标终端</Label>
              <Select value={selectedClient} onValueChange={setSelectedClient}>
                <SelectTrigger>
                  <SelectValue placeholder="选择在线终端" />
                </SelectTrigger>
                <SelectContent>
                  {terminalList.map((t: any) => (
                    <SelectItem key={t.clientId || t.id} value={t.clientId || t.id}>
                      {t.hostname || t.clientId || t.id}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label>应用 UUID</Label>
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
            <LoadingButton
              className="w-fit"
              onClick={() => {
                if (!selectedClient) {
                  toast.showErrorToast?.("请选择目标终端")
                  return
                }
                try {
                  dispatchMutation.mutate({
                    clientId: selectedClient,
                    appId,
                    params: JSON.parse(params),
                  })
                } catch {
                  toast.showErrorToast?.("JSON 格式错误")
                }
              }}
              loading={dispatchMutation.isPending}
            >
              <Send className="size-4" /> 下发指令
            </LoadingButton>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">运行状态面板</CardTitle>
          </CardHeader>
          <CardContent>
            {recentExecutions.length > 0 ? (
              <div className="grid gap-3">
                {recentExecutions.map((e) => (
                  <div
                    key={e.id}
                    className="flex items-start justify-between rounded-md border p-3 text-sm"
                  >
                    <div className="min-w-0">
                      <p className="font-medium truncate">{e.task_name || `Execution #${e.id}`}</p>
                      <p className="text-xs text-muted-foreground">
                        {e.shop_name || e.platform_name || "—"} · 耗时: {e.duration ? `${e.duration}s` : "—"}
                      </p>
                      {e.result_message && (
                        <p className="text-xs text-muted-foreground truncate mt-0.5">
                          {e.result_message}
                        </p>
                      )}
                    </div>
                    <div className="ml-2 shrink-0">{statusBadge(e.status)}</div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-muted-foreground text-sm">暂无执行记录</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

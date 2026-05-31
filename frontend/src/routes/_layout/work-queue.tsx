import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import {
  CheckCircle,
  Clock,
  Eye,
  Inbox,
  Layers,
  ListOrdered,
  MoreHorizontal,
  Pause,
  PauseCircle,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Trash,
  Trash2,
  XCircle,
} from "lucide-react"
import { useEffect, useState } from "react"

import {
  type ApiError,
  type CancelablePromise,
  type WorkQueueItemCreate,
  type WorkQueueItemPublic,
  type WorkQueuePublic,
  WorkQueuesService,
} from "@/client"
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
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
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
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"
import { handleError } from "@/utils"

const ITEM_POLL = 8000

export const Route = createFileRoute("/_layout/work-queue")({
  component: WorkQueue,
  beforeLoad: async () => {
    await requirePermission("work_queue")
  },
  head: () => ({ meta: [{ title: "工作队列 - XbotProject" }] }),
})

function itemStatusBadge(status?: string) {
  const map: Record<
    string,
    {
      label: string
      variant: "default" | "secondary" | "destructive" | "outline"
    }
  > = {
    queued: { label: "排队中", variant: "secondary" },
    processing: { label: "处理中", variant: "default" },
    processed: { label: "已完成", variant: "default" },
    exception: { label: "异常", variant: "destructive" },
    onhold: { label: "挂起", variant: "outline" },
    expired: { label: "已过期", variant: "secondary" },
  }
  const s = map[status || ""] || {
    label: status || "未知",
    variant: "outline" as const,
  }
  return <Badge variant={s.variant}>{s.label}</Badge>
}

function formatDateTime(value?: string | null) {
  if (!value) return "-"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString("zh-CN", { hour12: false })
}

function formatJson(value: unknown) {
  if (
    !value ||
    (typeof value === "object" &&
      Object.keys(value as Record<string, unknown>).length === 0)
  ) {
    return "{}"
  }
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function QueueForm({
  open,
  onOpenChange,
  queue,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  queue?: WorkQueuePublic
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const isEdit = !!queue
  const [form, setForm] = useState({
    name: queue?.name || "",
    description: queue?.description || "",
    max_retry_times: queue?.max_retry_times ?? 3,
    timeout_seconds: queue?.timeout_seconds ?? 300,
    max_concurrent: queue?.max_concurrent ?? 1,
  })

  useEffect(() => {
    setForm({
      name: queue?.name || "",
      description: queue?.description || "",
      max_retry_times: queue?.max_retry_times ?? 3,
      timeout_seconds: queue?.timeout_seconds ?? 300,
      max_concurrent: queue?.max_concurrent ?? 1,
    })
  }, [queue])

  const createMutation = useMutation({
    mutationFn: () => WorkQueuesService.createQueue({ requestBody: form }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      onOpenChange(false)
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const updateMutation = useMutation({
    mutationFn: () =>
      WorkQueuesService.updateQueue({ queueId: queue!.id, requestBody: form }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      onOpenChange(false)
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const isPending = createMutation.isPending || updateMutation.isPending

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>{isEdit ? "编辑队列" : "新建队列"}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 py-2">
          <div className="grid gap-2">
            <Label>队列名称</Label>
            <Input
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="例如：默认队列"
            />
          </div>
          <div className="grid gap-2">
            <Label>描述</Label>
            <Textarea
              value={form.description}
              onChange={(e) =>
                setForm({ ...form, description: e.target.value })
              }
              rows={2}
            />
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div className="grid gap-2">
              <Label>最大重试</Label>
              <Input
                type="number"
                value={form.max_retry_times}
                onChange={(e) =>
                  setForm({ ...form, max_retry_times: Number(e.target.value) })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label>超时 (秒)</Label>
              <Input
                type="number"
                value={form.timeout_seconds}
                onChange={(e) =>
                  setForm({ ...form, timeout_seconds: Number(e.target.value) })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label>最大并发</Label>
              <Input
                type="number"
                value={form.max_concurrent}
                onChange={(e) =>
                  setForm({ ...form, max_concurrent: Number(e.target.value) })
                }
              />
            </div>
          </div>
        </div>
        <DialogFooter>
          <LoadingButton
            onClick={() =>
              isEdit ? updateMutation.mutate() : createMutation.mutate()
            }
            loading={isPending}
            disabled={!form.name.trim()}
          >
            保存
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ItemForm({
  open,
  onOpenChange,
  queueId,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  queueId?: number
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const { data: queues } = useQuery<WorkQueuePublic[]>({
    queryKey: ["work-queues"],
    queryFn: () => WorkQueuesService.listQueues(),
    enabled: open,
  })
  const [form, setForm] = useState({
    queue_id: queueId || 0,
    name: "",
    priority: 0,
    business_data: "{}",
  })

  useEffect(() => {
    setForm({
      queue_id: queueId || 0,
      name: "",
      priority: 0,
      business_data: "{}",
    })
  }, [queueId])

  const createMutation = useMutation({
    mutationFn: () =>
      WorkQueuesService.createItem({
        requestBody: {
          ...form,
          business_data: JSON.parse(form.business_data || "{}"),
        },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["queue-items"] })
      onOpenChange(false)
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>添加队列项</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 py-2">
          <div className="grid gap-2">
            <Label>队列</Label>
            <Select
              value={String(form.queue_id)}
              onValueChange={(v) => setForm({ ...form, queue_id: Number(v) })}
            >
              <SelectTrigger>
                <SelectValue placeholder="选择队列" />
              </SelectTrigger>
              <SelectContent>
                {queues?.map((q) => (
                  <SelectItem key={q.id} value={String(q.id)}>
                    {q.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label>名称</Label>
            <Input
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div className="grid gap-2">
            <Label>优先级</Label>
            <Input
              type="number"
              value={form.priority}
              onChange={(e) =>
                setForm({ ...form, priority: Number(e.target.value) })
              }
            />
          </div>
          <div className="grid gap-2">
            <Label>业务数据 (JSON)</Label>
            <Textarea
              value={form.business_data}
              onChange={(e) =>
                setForm({ ...form, business_data: e.target.value })
              }
              rows={3}
            />
          </div>
        </div>
        <DialogFooter>
          <LoadingButton
            onClick={() => createMutation.mutate()}
            loading={createMutation.isPending}
            disabled={!form.name.trim() || !form.queue_id}
          >
            添加
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function BatchItemForm({
  open,
  onOpenChange,
  queueId,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  queueId?: number
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const { data: queues } = useQuery<WorkQueuePublic[]>({
    queryKey: ["work-queues"],
    queryFn: () => WorkQueuesService.listQueues(),
    enabled: open,
  })
  const [selectedQueueId, setSelectedQueueId] = useState(queueId || 0)
  const [payload, setPayload] = useState(
    JSON.stringify(
      [
        {
          name: "任务A",
          priority: 10,
          business_data: { type: "demo" },
        },
      ],
      null,
      2,
    ),
  )

  useEffect(() => {
    setSelectedQueueId(queueId || 0)
    setPayload(
      JSON.stringify(
        [
          {
            name: "任务A",
            priority: 10,
            business_data: { type: "demo" },
          },
        ],
        null,
        2,
      ),
    )
  }, [queueId])

  const batchMutation = useMutation({
    mutationFn: () =>
      // The batch endpoint currently validates each item as WorkQueueItemCreate,
      // so we inject the selected queue id per item to satisfy the API contract.
      WorkQueuesService.batchCreateItems({
        requestBody: {
          queue_id: selectedQueueId,
          items: (
            JSON.parse(payload) as Array<Omit<WorkQueueItemCreate, "queue_id">>
          ).map(
            (item): WorkQueueItemCreate => ({
              ...item,
              queue_id: selectedQueueId,
            }),
          ),
        },
      }),
    onSuccess: (data: { count?: number }) => {
      queryClient.invalidateQueries({ queryKey: ["queue-items"] })
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      toast.showSuccessToast(`批量添加成功，共 ${data?.count || 0} 项`)
      onOpenChange(false)
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>批量添加队列项</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 py-2">
          <div className="grid gap-2">
            <Label>队列</Label>
            <Select
              value={String(selectedQueueId)}
              onValueChange={(v) => setSelectedQueueId(Number(v))}
            >
              <SelectTrigger>
                <SelectValue placeholder="选择队列" />
              </SelectTrigger>
              <SelectContent>
                {queues?.map((q) => (
                  <SelectItem key={q.id} value={String(q.id)}>
                    {q.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label>批量 JSON</Label>
            <Textarea
              value={payload}
              onChange={(e) => setPayload(e.target.value)}
              rows={16}
              className="font-mono text-xs"
            />
            <p className="text-xs text-muted-foreground">
              传入数组，每项至少包含 `name`。当前所选队列的 `queue_id`
              会自动注入，无需手填；可选 `priority`、`business_data`、
              `description`、`expire_time`。
            </p>
          </div>
        </div>
        <DialogFooter>
          <LoadingButton
            onClick={() => batchMutation.mutate()}
            loading={batchMutation.isPending}
            disabled={!selectedQueueId}
          >
            批量添加
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function WorkQueue() {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [workerId, setWorkerId] = useState(() => {
    if (typeof window === "undefined") return "admin-ui"
    return localStorage.getItem("workQueueWorkerId") || "admin-ui"
  })
  const [queueFormOpen, setQueueFormOpen] = useState(false)
  const [editingQueue, setEditingQueue] = useState<
    WorkQueuePublic | undefined
  >()
  const [itemFormOpen, setItemFormOpen] = useState(false)
  const [batchItemFormOpen, setBatchItemFormOpen] = useState(false)
  const [itemQueueId, setItemQueueId] = useState<number | undefined>()
  const [deleteTarget, setDeleteTarget] = useState<WorkQueuePublic | null>(null)
  const [deleteItemTarget, setDeleteItemTarget] =
    useState<WorkQueueItemPublic | null>(null)
  const [selectedItem, setSelectedItem] = useState<WorkQueueItemPublic | null>(
    null,
  )
  const [statusFilter, setStatusFilter] = useState("")
  const [queueFilter, setQueueFilter] = useState("")

  useEffect(() => {
    localStorage.setItem("workQueueWorkerId", workerId)
  }, [workerId])

  const { data: queues } = useQuery<WorkQueuePublic[]>({
    queryKey: ["work-queues"],
    queryFn: () => WorkQueuesService.listQueues(),
  })

  const { data: items } = useQuery<WorkQueueItemPublic[]>({
    queryKey: ["queue-items", queueFilter, statusFilter],
    queryFn: () =>
      WorkQueuesService.listItems({
        queueId:
          queueFilter && queueFilter !== "_all"
            ? Number(queueFilter)
            : undefined,
        status:
          statusFilter && statusFilter !== "_all" ? statusFilter : undefined,
      }),
    refetchInterval: ITEM_POLL,
  })

  const queueNameMap = new Map(
    (queues || []).map((queue) => [queue.id, queue.name]),
  )

  const refreshQueueData = () => {
    queryClient.invalidateQueries({ queryKey: ["queue-items"] })
    queryClient.invalidateQueries({ queryKey: ["work-queues"] })
  }

  const deleteQueueMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.deleteQueue({ queueId: id }),
    onSuccess: () => {
      refreshQueueData()
      toast.showSuccessToast("队列已删除")
      setDeleteTarget(null)
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const pauseMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.pauseQueue({ queueId: id }),
    onSuccess: () => {
      refreshQueueData()
      toast.showSuccessToast("队列已暂停")
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const resumeMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.resumeQueue({ queueId: id }),
    onSuccess: () => {
      refreshQueueData()
      toast.showSuccessToast("队列已恢复")
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const clearMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.clearQueue({ queueId: id }),
    onSuccess: () => {
      refreshQueueData()
      toast.showSuccessToast("队列已清空")
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const deleteItemMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.deleteItem({ itemId: id }),
    onSuccess: () => {
      refreshQueueData()
      toast.showSuccessToast("队列项已删除")
      setDeleteItemTarget(null)
    },
    onError: handleError.bind(toast.showErrorToast),
  })

  const popNextMutation = useMutation<WorkQueueItemPublic>({
    mutationFn: () =>
      WorkQueuesService.popItem({
        requestBody: { worker_id: workerId || "admin-ui" },
      }) as CancelablePromise<WorkQueueItemPublic>,
    onSuccess: (item) => {
      refreshQueueData()
      toast.showSuccessToast(`已领取任务：${item.name}`)
      setSelectedItem(item)
    },
    onError: (err) => handleError.call(toast.showErrorToast, err as ApiError),
  })

  const itemAction = (
    id: number,
    action: "claim" | "complete" | "fail" | "hold" | "reenqueue",
  ) => {
    const mutations: Record<string, () => Promise<any>> = {
      claim: () =>
        WorkQueuesService.claimItem({
          itemId: id,
          requestBody: { worker_id: workerId || "admin-ui" },
        }),
      complete: () =>
        WorkQueuesService.completeItem({
          itemId: id,
          requestBody: { result_message: "手动完成" },
        }),
      fail: () =>
        WorkQueuesService.failItem({
          itemId: id,
          requestBody: { error_message: "手动标记失败" },
        }),
      hold: () =>
        WorkQueuesService.holdItem({
          itemId: id,
          requestBody: { description: "手动挂起" },
        }),
      reenqueue: () =>
        WorkQueuesService.reenqueueItem({
          itemId: id,
          requestBody: {},
        }),
    }
    const actionLabel: Record<typeof action, string> = {
      claim: "任务已认领",
      complete: "任务已完成",
      fail: "任务已标记失败",
      hold: "任务已挂起",
      reenqueue: "任务已重新入队",
    }
    mutations[action]()
      .then(() => {
        refreshQueueData()
        toast.showSuccessToast(actionLabel[action])
      })
      .catch(handleError.bind(toast.showErrorToast))
  }

  const totalItems = queues?.reduce((s, q) => s + (q.total_items || 0), 0) || 0
  const pendingItems =
    queues?.reduce((s, q) => s + (q.pending_items || 0), 0) || 0
  const failedItems =
    queues?.reduce((s, q) => s + (q.failed_items || 0), 0) || 0

  return (
    <div className="xbot-page">
      <div className="xbot-page-header">
        <h1 className="xbot-page-title">工作队列</h1>
        <p className="xbot-page-description">
          查看与管理任务执行队列 · {queues?.length || 0} 个队列
        </p>
      </div>

      <div className="flex flex-col gap-2 rounded-lg border bg-card p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="font-medium">手动操作 Worker 标识</div>
          <p className="text-sm text-muted-foreground">
            页面里手动认领任务时会使用这个标识，方便区分是谁处理了任务。
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Input
            className="w-52"
            value={workerId}
            onChange={(e) => setWorkerId(e.target.value)}
            placeholder="例如：admin-ui"
          />
          <Button
            variant="outline"
            size="sm"
            onClick={() => toast.showSuccessToast("Worker 标识已更新")}
          >
            保存标识
          </Button>
          <LoadingButton
            variant="default"
            size="sm"
            onClick={() => popNextMutation.mutate()}
            loading={popNextMutation.isPending}
            disabled={!workerId.trim()}
          >
            <Inbox className="size-4" /> 领取下一个任务
          </LoadingButton>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <Layers className="size-3.5" /> 队列总数
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{queues?.length || 0}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <ListOrdered className="size-3.5" /> 总项数
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{totalItems}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <Clock className="size-3.5" /> 排队中
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{pendingItems}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-1">
              <XCircle className="size-3.5" /> 异常
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{failedItems}</p>
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="items">
        <div className="xbot-table-toolbar">
          <TabsList>
            <TabsTrigger value="items">队列项</TabsTrigger>
            <TabsTrigger value="queues">队列</TabsTrigger>
          </TabsList>
          <div className="xbot-toolbar-group">
            <Button variant="outline" size="sm" onClick={refreshQueueData}>
              <RefreshCw className="size-4" /> 刷新
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setItemQueueId(undefined)
                setBatchItemFormOpen(true)
              }}
            >
              <ListOrdered className="size-4" /> 批量添加
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setItemQueueId(undefined)
                setItemFormOpen(true)
              }}
            >
              <Plus className="size-4" /> 添加项
            </Button>
          </div>
        </div>

        <TabsContent value="items">
          <div className="xbot-table-section">
            <div className="xbot-toolbar-group">
              <Select value={queueFilter} onValueChange={setQueueFilter}>
                <SelectTrigger className="w-40">
                  <SelectValue placeholder="全部队列" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="_all">全部队列</SelectItem>
                  {queues?.map((q) => (
                    <SelectItem key={q.id} value={String(q.id)}>
                      {q.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={statusFilter} onValueChange={setStatusFilter}>
                <SelectTrigger className="w-32">
                  <SelectValue placeholder="全部状态" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="_all">全部状态</SelectItem>
                  <SelectItem value="queued">排队中</SelectItem>
                  <SelectItem value="processing">处理中</SelectItem>
                  <SelectItem value="processed">已完成</SelectItem>
                  <SelectItem value="exception">异常</SelectItem>
                  <SelectItem value="onhold">挂起</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>名称</TableHead>
                  <TableHead>队列</TableHead>
                  <TableHead>状态</TableHead>
                  <TableHead>优先级</TableHead>
                  <TableHead>处理者</TableHead>
                  <TableHead>重试</TableHead>
                  <TableHead className="w-20">操作</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items?.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="font-medium">{item.name}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {queueNameMap.get(item.queue_id) ||
                        `队列 #${item.queue_id}`}
                    </TableCell>
                    <TableCell>{itemStatusBadge(item.status)}</TableCell>
                    <TableCell>
                      <Badge variant="outline">{item.priority}</Badge>
                    </TableCell>
                    <TableCell className="text-muted-foreground text-sm">
                      {item.worker_id || "-"}
                    </TableCell>
                    <TableCell className="text-sm">
                      {item.retry_count}/{item.max_retry_times ?? "-"}
                    </TableCell>
                    <TableCell>
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8"
                          >
                            <MoreHorizontal className="size-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            onClick={() => setSelectedItem(item)}
                          >
                            <Eye className="size-4" /> 查看详情
                          </DropdownMenuItem>
                          {item.status === "queued" && (
                            <DropdownMenuItem
                              onClick={() => itemAction(item.id, "claim")}
                            >
                              <Inbox className="size-4" /> 认领
                            </DropdownMenuItem>
                          )}
                          {item.status === "processing" && (
                            <>
                              <DropdownMenuItem
                                onClick={() => itemAction(item.id, "complete")}
                              >
                                <CheckCircle className="size-4" /> 标记完成
                              </DropdownMenuItem>
                              <DropdownMenuItem
                                onClick={() => itemAction(item.id, "fail")}
                              >
                                <XCircle className="size-4" /> 标记失败
                              </DropdownMenuItem>
                              <DropdownMenuItem
                                onClick={() => itemAction(item.id, "hold")}
                              >
                                <PauseCircle className="size-4" /> 挂起
                              </DropdownMenuItem>
                            </>
                          )}
                          {item.status === "onhold" && (
                            <DropdownMenuItem
                              onClick={() => itemAction(item.id, "reenqueue")}
                            >
                              <Play className="size-4" /> 重新入队
                            </DropdownMenuItem>
                          )}
                          {item.status === "exception" && (
                            <DropdownMenuItem
                              onClick={() => itemAction(item.id, "reenqueue")}
                            >
                              <Play className="size-4" /> 重新入队
                            </DropdownMenuItem>
                          )}
                          <DropdownMenuItem
                            className="text-destructive"
                            onClick={() => setDeleteItemTarget(item)}
                          >
                            <Trash2 className="size-4" /> 删除
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
                {(!items || items.length === 0) && (
                  <TableRow>
                    <TableCell
                      colSpan={7}
                      className="h-24 text-center text-muted-foreground"
                    >
                      暂无队列项
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
        </TabsContent>

        <TabsContent value="queues">
          <div className="xbot-table-section">
            <div className="xbot-toolbar-group">
              <Button
                size="sm"
                onClick={() => {
                  setEditingQueue(undefined)
                  setQueueFormOpen(true)
                }}
              >
                <Plus className="size-4" /> 新建队列
              </Button>
            </div>

            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>名称</TableHead>
                  <TableHead>状态</TableHead>
                  <TableHead>总数</TableHead>
                  <TableHead>排队/处理/完成/异常</TableHead>
                  <TableHead>策略</TableHead>
                  <TableHead className="w-20">操作</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {queues?.map((q) => (
                  <TableRow key={q.id}>
                    <TableCell className="font-medium">{q.name}</TableCell>
                    <TableCell>
                      {q.is_paused ? (
                        <Badge variant="secondary">已暂停</Badge>
                      ) : (
                        <Badge variant="default">运行中</Badge>
                      )}
                    </TableCell>
                    <TableCell>{q.total_items || 0}</TableCell>
                    <TableCell className="text-sm">
                      <span className="text-muted-foreground">
                        {q.pending_items || 0}
                      </span>
                      {" / "}
                      <span className="text-foreground">
                        {q.processing_items || 0}
                      </span>
                      {" / "}
                      <span className="text-foreground">
                        {q.completed_items || 0}
                      </span>
                      {" / "}
                      <span className="text-foreground">
                        {q.failed_items || 0}
                      </span>
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      重试:{q.max_retry_times} 超时:{q.timeout_seconds}s 并发:
                      {q.max_concurrent}
                    </TableCell>
                    <TableCell>
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8"
                          >
                            <MoreHorizontal className="size-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            onClick={() => {
                              setEditingQueue(q)
                              setQueueFormOpen(true)
                            }}
                          >
                            <Pencil className="size-4" /> 编辑
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() =>
                              q.is_paused
                                ? resumeMutation.mutate(q.id)
                                : pauseMutation.mutate(q.id)
                            }
                          >
                            {q.is_paused ? (
                              <>
                                <Play className="size-4" /> 恢复
                              </>
                            ) : (
                              <>
                                <Pause className="size-4" /> 暂停
                              </>
                            )}
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() => {
                              setItemQueueId(q.id)
                              setBatchItemFormOpen(true)
                            }}
                          >
                            <ListOrdered className="size-4" /> 批量添加
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() => {
                              setItemQueueId(q.id)
                              setItemFormOpen(true)
                            }}
                          >
                            <Plus className="size-4" /> 添加项
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() => clearMutation.mutate(q.id)}
                          >
                            <Trash className="size-4" /> 清空队列
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            className="text-destructive"
                            onClick={() => setDeleteTarget(q)}
                          >
                            <Trash2 className="size-4" /> 删除
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
                {(!queues || queues.length === 0) && (
                  <TableRow>
                    <TableCell
                      colSpan={6}
                      className="h-24 text-center text-muted-foreground"
                    >
                      暂无队列，点击"新建队列"开始
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
        </TabsContent>
      </Tabs>

      <QueueForm
        open={queueFormOpen}
        onOpenChange={setQueueFormOpen}
        queue={editingQueue}
      />

      <ItemForm
        open={itemFormOpen}
        onOpenChange={setItemFormOpen}
        queueId={itemQueueId}
      />

      <BatchItemForm
        open={batchItemFormOpen}
        onOpenChange={setBatchItemFormOpen}
        queueId={itemQueueId}
      />

      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={() => setDeleteTarget(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认删除</AlertDialogTitle>
            <AlertDialogDescription>
              确定要删除队列 "{deleteTarget?.name}"
              及其所有项吗？此操作不可撤销。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              onClick={() =>
                deleteTarget && deleteQueueMutation.mutate(deleteTarget.id)
              }
            >
              删除
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={!!deleteItemTarget}
        onOpenChange={() => setDeleteItemTarget(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认删除</AlertDialogTitle>
            <AlertDialogDescription>
              确定要删除队列项 "{deleteItemTarget?.name}" 吗？
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              onClick={() =>
                deleteItemTarget &&
                deleteItemMutation.mutate(deleteItemTarget.id)
              }
            >
              删除
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <Sheet
        open={!!selectedItem}
        onOpenChange={(open) => !open && setSelectedItem(null)}
      >
        <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
          <SheetHeader>
            <SheetTitle>{selectedItem?.name || "任务详情"}</SheetTitle>
            <SheetDescription>
              {selectedItem
                ? `${queueNameMap.get(selectedItem.queue_id) || `队列 #${selectedItem.queue_id}`} · ${selectedItem.worker_id || "未认领"}`
                : "查看队列项的运行信息、业务数据和异常内容。"}
            </SheetDescription>
          </SheetHeader>

          {selectedItem && (
            <div className="px-4 pb-6 space-y-6">
              <div className="grid grid-cols-2 gap-3">
                <Card className="gap-2">
                  <CardHeader className="pb-0">
                    <CardTitle className="text-sm text-muted-foreground">
                      当前状态
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    {itemStatusBadge(selectedItem.status)}
                  </CardContent>
                </Card>
                <Card className="gap-2">
                  <CardHeader className="pb-0">
                    <CardTitle className="text-sm text-muted-foreground">
                      优先级 / 重试
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-sm">
                    {selectedItem.priority ?? 0} /{" "}
                    {selectedItem.retry_count ?? 0}
                    {" / "}
                    {selectedItem.max_retry_times ?? 0}
                  </CardContent>
                </Card>
              </div>

              <div className="grid gap-3 rounded-lg border p-4 text-sm">
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">队列</span>
                  <span>
                    {queueNameMap.get(selectedItem.queue_id) ||
                      `队列 #${selectedItem.queue_id}`}
                  </span>
                </div>
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">处理者</span>
                  <span>{selectedItem.worker_id || "-"}</span>
                </div>
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">生效时间</span>
                  <span>{formatDateTime(selectedItem.effective_time)}</span>
                </div>
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">过期时间</span>
                  <span>{formatDateTime(selectedItem.expire_time)}</span>
                </div>
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">开始时间</span>
                  <span>{formatDateTime(selectedItem.start_time)}</span>
                </div>
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">结束时间</span>
                  <span>{formatDateTime(selectedItem.end_time)}</span>
                </div>
                <div className="grid grid-cols-[96px_1fr] gap-2">
                  <span className="text-muted-foreground">描述</span>
                  <span>{selectedItem.description || "-"}</span>
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-sm font-medium">业务数据</div>
                <pre className="overflow-x-auto rounded-lg border bg-muted p-4 text-xs leading-6">
                  {formatJson(selectedItem.business_data)}
                </pre>
              </div>

              <div className="space-y-2">
                <div className="text-sm font-medium">结果信息</div>
                <div className="rounded-lg border bg-muted p-4 text-sm">
                  {selectedItem.result_message || "-"}
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-sm font-medium">错误信息</div>
                <div className="rounded-lg border bg-muted p-4 text-sm">
                  {selectedItem.error_message || "-"}
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-sm font-medium">错误堆栈</div>
                <pre className="overflow-x-auto rounded-lg border bg-muted p-4 text-xs leading-6">
                  {selectedItem.error_traceback || "-"}
                </pre>
              </div>
            </div>
          )}
        </SheetContent>
      </Sheet>
    </div>
  )
}

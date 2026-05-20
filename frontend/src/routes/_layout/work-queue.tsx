import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"
import {
  Plus,
  Trash2,
  Pause,
  Play,
  Trash,
  RefreshCw,
  Inbox,
  CheckCircle,
  XCircle,
  PauseCircle,
  Clock,
  Layers,
  ListOrdered,
} from "lucide-react"

import {
  type WorkQueuePublic,
  type WorkQueueItemPublic,
  WorkQueuesService,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { LoadingButton } from "@/components/ui/loading-button"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"

const ITEM_POLL = 8000

export const Route = createFileRoute("/_layout/work-queue")({
  component: WorkQueue,
  head: () => ({ meta: [{ title: "工作队列 - XbotProject" }] }),
})

function itemStatusBadge(status?: string) {
  const map: Record<string, { label: string; variant: "default" | "secondary" | "destructive" | "outline" }> = {
    queued: { label: "排队中", variant: "secondary" },
    processing: { label: "处理中", variant: "default" },
    processed: { label: "已完成", variant: "default" },
    exception: { label: "异常", variant: "destructive" },
    onhold: { label: "挂起", variant: "outline" },
    expired: { label: "已过期", variant: "secondary" },
  }
  const s = map[status || ""] || { label: status || "未知", variant: "outline" as const }
  return <Badge variant={s.variant}>{s.label}</Badge>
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

  const createMutation = useMutation({
    mutationFn: () => WorkQueuesService.createQueue({ requestBody: form }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const updateMutation = useMutation({
    mutationFn: () =>
      WorkQueuesService.updateQueue({ queueId: queue!.id, requestBody: form }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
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
              onChange={(e) => setForm({ ...form, description: e.target.value })}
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
            onClick={() => (isEdit ? updateMutation.mutate() : createMutation.mutate())}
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
    onError: (err) => toast.showErrorToast(String(err)),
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
              onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })}
            />
          </div>
          <div className="grid gap-2">
            <Label>业务数据 (JSON)</Label>
            <Textarea
              value={form.business_data}
              onChange={(e) => setForm({ ...form, business_data: e.target.value })}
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

function WorkQueue() {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [queueFormOpen, setQueueFormOpen] = useState(false)
  const [editingQueue, setEditingQueue] = useState<WorkQueuePublic | undefined>()
  const [itemFormOpen, setItemFormOpen] = useState(false)
  const [itemQueueId, setItemQueueId] = useState<number | undefined>()
  const [deleteTarget, setDeleteTarget] = useState<WorkQueuePublic | null>(null)
  const [deleteItemTarget, setDeleteItemTarget] = useState<WorkQueueItemPublic | null>(null)
  const [statusFilter, setStatusFilter] = useState("")
  const [queueFilter, setQueueFilter] = useState("")

  const { data: queues } = useQuery<WorkQueuePublic[]>({
    queryKey: ["work-queues"],
    queryFn: () => WorkQueuesService.listQueues(),
  })

  const { data: items } = useQuery<WorkQueueItemPublic[]>({
    queryKey: ["queue-items", queueFilter, statusFilter],
    queryFn: () =>
      WorkQueuesService.listItems({
        queueId: queueFilter && queueFilter !== "_all" ? Number(queueFilter) : undefined,
        status: statusFilter && statusFilter !== "_all" ? statusFilter : undefined,
      }),
    refetchInterval: ITEM_POLL,
  })

  const deleteQueueMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.deleteQueue({ queueId: id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      setDeleteTarget(null)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const pauseMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.pauseQueue({ queueId: id }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["work-queues"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const resumeMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.resumeQueue({ queueId: id }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["work-queues"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const clearMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.clearQueue({ queueId: id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["work-queues"] })
      queryClient.invalidateQueries({ queryKey: ["queue-items"] })
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const deleteItemMutation = useMutation({
    mutationFn: (id: number) => WorkQueuesService.deleteItem({ itemId: id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["queue-items"] })
      setDeleteItemTarget(null)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const itemAction = (
    id: number,
    action: "claim" | "complete" | "fail" | "hold" | "reenqueue",
  ) => {
    const mutations: Record<string, () => Promise<any>> = {
      claim: () =>
        WorkQueuesService.claimItem({
          itemId: id,
          requestBody: { worker_id: "admin" },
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
    mutations[action]()
      .then(() => queryClient.invalidateQueries({ queryKey: ["queue-items"] }))
      .catch((err) => toast.showErrorToast(String(err)))
  }

  const totalItems = queues?.reduce((s, q) => s + (q.total_items || 0), 0) || 0
  const pendingItems = queues?.reduce((s, q) => s + (q.pending_items || 0), 0) || 0
  const failedItems = queues?.reduce((s, q) => s + (q.failed_items || 0), 0) || 0

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">工作队列</h1>
        <p className="text-muted-foreground">
          查看与管理任务执行队列 · {queues?.length || 0} 个队列
        </p>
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
        <div className="flex items-center justify-between">
          <TabsList>
            <TabsTrigger value="items">队列项</TabsTrigger>
            <TabsTrigger value="queues">队列</TabsTrigger>
          </TabsList>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                queryClient.invalidateQueries({ queryKey: ["queue-items"] })
                queryClient.invalidateQueries({ queryKey: ["work-queues"] })
              }}
            >
              <RefreshCw className="size-4" /> 刷新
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

        <TabsContent value="items" className="mt-4">
          <div className="flex gap-2 mb-4">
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
                      {item.queue_id}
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
                          <Button variant="ghost" size="icon" className="size-8">
                            ···
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          {item.status === "queued" && (
                            <DropdownMenuItem onClick={() => itemAction(item.id, "claim")}>
                              <Inbox className="size-4" /> 认领
                            </DropdownMenuItem>
                          )}
                          {item.status === "processing" && (
                            <>
                              <DropdownMenuItem onClick={() => itemAction(item.id, "complete")}>
                                <CheckCircle className="size-4" /> 标记完成
                              </DropdownMenuItem>
                              <DropdownMenuItem onClick={() => itemAction(item.id, "fail")}>
                                <XCircle className="size-4" /> 标记失败
                              </DropdownMenuItem>
                              <DropdownMenuItem onClick={() => itemAction(item.id, "hold")}>
                                <PauseCircle className="size-4" /> 挂起
                              </DropdownMenuItem>
                            </>
                          )}
                          {item.status === "onhold" && (
                            <DropdownMenuItem onClick={() => itemAction(item.id, "reenqueue")}>
                              <Play className="size-4" /> 重新入队
                            </DropdownMenuItem>
                          )}
                          {item.status === "exception" && (
                            <DropdownMenuItem onClick={() => itemAction(item.id, "reenqueue")}>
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
                    <TableCell colSpan={7} className="text-center text-muted-foreground">
                      暂无队列项
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
        </TabsContent>

        <TabsContent value="queues" className="mt-4">
          <div className="mb-4">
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
                      <span className="text-muted-foreground">{q.pending_items || 0}</span>
                      {" / "}
                      <span className="text-blue-600">{q.processing_items || 0}</span>
                      {" / "}
                      <span className="text-green-600">{q.completed_items || 0}</span>
                      {" / "}
                      <span className="text-red-600">{q.failed_items || 0}</span>
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      重试:{q.max_retry_times} 超时:{q.timeout_seconds}s 并发:{q.max_concurrent}
                    </TableCell>
                    <TableCell>
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button variant="ghost" size="icon" className="size-8">
                            ···
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            onClick={() => {
                              setEditingQueue(q)
                              setQueueFormOpen(true)
                            }}
                          >
                            <Pause className="size-4" /> 编辑
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() =>
                              q.is_paused
                                ? resumeMutation.mutate(q.id)
                                : pauseMutation.mutate(q.id)
                            }
                          >
                            {q.is_paused ? (
                              <><Play className="size-4" /> 恢复</>
                            ) : (
                              <><Pause className="size-4" /> 暂停</>
                            )}
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() => {
                              setItemQueueId(q.id)
                              setItemFormOpen(true)
                            }}
                          >
                            <Plus className="size-4" /> 添加项
                          </DropdownMenuItem>
                          <DropdownMenuItem onClick={() => clearMutation.mutate(q.id)}>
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
                    <TableCell colSpan={6} className="text-center text-muted-foreground">
                      暂无队列，点击"新建队列"开始
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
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

      <AlertDialog open={!!deleteTarget} onOpenChange={() => setDeleteTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认删除</AlertDialogTitle>
            <AlertDialogDescription>
              确定要删除队列 "{deleteTarget?.name}" 及其所有项吗？此操作不可撤销。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              onClick={() => deleteTarget && deleteQueueMutation.mutate(deleteTarget.id)}
            >
              删除
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={!!deleteItemTarget} onOpenChange={() => setDeleteItemTarget(null)}>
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
              onClick={() => deleteItemTarget && deleteItemMutation.mutate(deleteItemTarget.id)}
            >
              删除
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}

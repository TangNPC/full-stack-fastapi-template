import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import {
  Link,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Star,
  Trash2,
  Unlink,
} from "lucide-react"
import { useState } from "react"

import { type YDAccountPublic, YdAccountsService } from "@/client"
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
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"

export const Route = createFileRoute("/_layout/yd-accounts")({
  component: YdAccounts,
  beforeLoad: async () => {
    await requirePermission("yd_accounts")
  },
  head: () => ({ meta: [{ title: "账号管理 - XbotProject" }] }),
})

function statusBadge(status?: string) {
  const map: Record<
    string,
    {
      label: string
      variant: "default" | "secondary" | "destructive" | "outline"
    }
  > = {
    online: { label: "在线", variant: "default" },
    offline: { label: "离线", variant: "secondary" },
    connecting: { label: "连接中", variant: "outline" },
  }
  const s = map[status || ""] || {
    label: status || "未知",
    variant: "outline" as const,
  }
  return <Badge variant={s.variant}>{s.label}</Badge>
}

function YdAccounts() {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [addOpen, setAddOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<YDAccountPublic | null>(null)
  const [form, setForm] = useState({ name: "", username: "", password: "" })

  const { data: accounts } = useQuery<YDAccountPublic[]>({
    queryKey: ["yd-accounts"],
    queryFn: () => YdAccountsService.listAccounts(),
  })

  const handleAdd = () => {
    if (!form.username || !form.password) {
      toast.showErrorToast?.("请填写用户名和密码")
      return
    }
    createMutation.mutate()
  }

  const createMutation = useMutation({
    mutationFn: () => YdAccountsService.createAccount({ requestBody: form }),
    onSuccess: () => {
      toast.showSuccessToast?.("添加成功")
      queryClient.invalidateQueries({ queryKey: ["yd-accounts"] })
      setAddOpen(false)
      setForm({ name: "", username: "", password: "" })
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) =>
      YdAccountsService.deleteAccount({ accountId: id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["yd-accounts"] })
      setDeleteTarget(null)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const connectMutation = useMutation({
    mutationFn: (id: number) =>
      YdAccountsService.connectAccount({ accountId: id }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["yd-accounts"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const disconnectMutation = useMutation({
    mutationFn: (id: number) =>
      YdAccountsService.disconnectAccount({ accountId: id }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["yd-accounts"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const setDefaultMutation = useMutation({
    mutationFn: (id: number) =>
      YdAccountsService.setDefaultAccount({ accountId: id }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["yd-accounts"] }),
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const online = accounts?.filter((a) => a.status === "online").length || 0

  return (
    <div className="xbot-page">
      <div className="xbot-page-header">
        <h1 className="xbot-page-title">账号管理</h1>
        <p className="xbot-page-description">
          管理影刀账号的绑定与连接 · 在线 {online}/{accounts?.length || 0}
        </p>
      </div>

      <div className="xbot-table-section">
        <div className="xbot-toolbar-group">
          <Dialog open={addOpen} onOpenChange={setAddOpen}>
            <DialogTrigger asChild>
              <Button size="sm">
                <Plus className="size-4" /> 添加账号
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>添加影刀账号</DialogTitle>
              </DialogHeader>
              <div className="grid gap-4 py-2">
                <div className="grid gap-2">
                  <Label htmlFor="name">账号名称</Label>
                  <Input
                    id="name"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="例如：主账号"
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="username">用户名</Label>
                  <Input
                    id="username"
                    value={form.username}
                    onChange={(e) =>
                      setForm({ ...form, username: e.target.value })
                    }
                    placeholder="手机号/邮箱"
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="password">密码</Label>
                  <Input
                    id="password"
                    type="password"
                    value={form.password}
                    onChange={(e) =>
                      setForm({ ...form, password: e.target.value })
                    }
                    placeholder="登录密码"
                  />
                </div>
              </div>
              <DialogFooter>
                <Button variant="outline" onClick={() => setAddOpen(false)}>
                  取消
                </Button>
                <LoadingButton
                  onClick={handleAdd}
                  loading={createMutation.isPending}
                >
                  确认添加
                </LoadingButton>
              </DialogFooter>
            </DialogContent>
          </Dialog>

          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              queryClient.invalidateQueries({ queryKey: ["yd-accounts"] })
            }
          >
            <RefreshCw className="size-4" /> 刷新
          </Button>
        </div>

        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>账号名称</TableHead>
              <TableHead>用户名</TableHead>
              <TableHead>状态</TableHead>
              <TableHead>最后登录</TableHead>
              <TableHead className="w-20">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {accounts?.map((a) => (
              <TableRow key={a.id}>
                <TableCell className="font-medium">
                  {a.name || a.username}
                  {a.is_default && (
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Star className="ml-1.5 inline size-3.5 fill-primary text-primary" />
                      </TooltipTrigger>
                      <TooltipContent>默认账号</TooltipContent>
                    </Tooltip>
                  )}
                </TableCell>
                <TableCell>{a.username}</TableCell>
                <TableCell>{statusBadge(a.status)}</TableCell>
                <TableCell className="text-muted-foreground">
                  {a.last_login || "-"}
                </TableCell>
                <TableCell>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="ghost" size="icon" className="size-8">
                        <MoreHorizontal className="size-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      {a.status !== "online" ? (
                        <DropdownMenuItem
                          onClick={() => connectMutation.mutate(a.id)}
                        >
                          <Link className="size-4" /> 连接
                        </DropdownMenuItem>
                      ) : (
                        <DropdownMenuItem
                          onClick={() => disconnectMutation.mutate(a.id)}
                        >
                          <Unlink className="size-4" /> 断开
                        </DropdownMenuItem>
                      )}
                      {!a.is_default && (
                        <DropdownMenuItem
                          onClick={() => setDefaultMutation.mutate(a.id)}
                        >
                          <Star className="size-4" /> 设为默认
                        </DropdownMenuItem>
                      )}
                      <DropdownMenuItem
                        className="text-destructive"
                        onClick={() => setDeleteTarget(a)}
                      >
                        <Trash2 className="size-4" /> 删除
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </TableCell>
              </TableRow>
            ))}
            {(!accounts || accounts.length === 0) && (
              <TableRow>
                <TableCell
                  colSpan={5}
                  className="h-24 text-center text-muted-foreground"
                >
                  暂无账号，点击"添加账号"开始
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>

      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={() => setDeleteTarget(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认删除</AlertDialogTitle>
            <AlertDialogDescription>
              确定要删除账号 "{deleteTarget?.name || deleteTarget?.username}"
              吗？此操作不可撤销。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive hover:bg-destructive/90"
              onClick={() =>
                deleteTarget && deleteMutation.mutate(deleteTarget.id)
              }
            >
              删除
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}

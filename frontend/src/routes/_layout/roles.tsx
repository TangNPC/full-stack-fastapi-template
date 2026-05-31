import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { ChevronDown, Pencil, Plus, ShieldAlert, Trash2 } from "lucide-react"
import { useEffect, useState } from "react"

import {
  type RoleCreate,
  type RolePublic,
  RolesService,
  type RoleUpdate,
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
import { Checkbox } from "@/components/ui/checkbox"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import { Textarea } from "@/components/ui/textarea"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"

const FEATURE_LABELS: Record<string, string> = {
  dashboard: "首页",
  yd_accounts: "账号管理",
  apps: "应用管理",
  remote: "终端管理",
  work_queue: "工作队列",
  account: "账户设置",
  settings: "系统设置",
  user_management: "用户管理",
  role_management: "角色管理",
}

const PERMISSION_GROUPS = [
  { key: "overview", label: "概览", children: ["dashboard"] },
  {
    key: "yd_business",
    label: "影刀业务",
    children: ["yd_accounts", "apps", "remote", "work_queue"],
  },
  {
    key: "system",
    label: "系统管理",
    children: ["user_management", "role_management"],
  },
  {
    key: "account_group",
    label: "账户设置",
    children: ["account", "settings"],
  },
]

export const Route = createFileRoute("/_layout/roles")({
  component: Roles,
  beforeLoad: async () => {
    await requirePermission("role_management")
  },
  head: () => ({ meta: [{ title: "角色管理 - XbotProject" }] }),
})

function RoleForm({
  open,
  onOpenChange,
  role,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  role?: RolePublic
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [name, setName] = useState(role?.name || "")
  const [description, setDescription] = useState(role?.description || "")
  const [permissions, setPermissions] = useState<Record<string, boolean>>(
    (role?.permissions as Record<string, boolean>) || {},
  )
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(
    new Set(PERMISSION_GROUPS.map((g) => g.key)),
  )

  const isEdit = !!role
  const canChangeName = !role?.is_system

  useEffect(() => {
    if (!open) {
      return
    }
    setName(role?.name || "")
    setDescription(role?.description || "")
    setPermissions((role?.permissions as Record<string, boolean>) || {})
    setCollapsedGroups(new Set(PERMISSION_GROUPS.map((g) => g.key)))
  }, [open, role])

  const createMutation = useMutation({
    mutationFn: (data: RoleCreate) =>
      RolesService.createRole({ requestBody: data }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roles"] })
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const updateMutation = useMutation({
    mutationFn: (data: RoleUpdate) =>
      RolesService.updateRole({ roleId: role!.id, requestBody: data }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roles"] })
      onOpenChange(false)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const handleSave = () => {
    const data = { name, description, permissions }
    if (isEdit) {
      updateMutation.mutate(canChangeName ? data : { description, permissions })
    } else {
      createMutation.mutate(data)
    }
  }

  const isPending = createMutation.isPending || updateMutation.isPending

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>{isEdit ? "编辑角色" : "新建角色"}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 py-2">
          <div className="grid gap-2">
            <Label>角色名称</Label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={!canChangeName}
              placeholder={
                canChangeName ? "例如：运营人员" : "系统角色不可改名"
              }
            />
          </div>
          <div className="grid gap-2">
            <Label>描述</Label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="角色职责说明"
              rows={2}
            />
          </div>
          <div className="grid gap-2">
            <Label>功能权限</Label>
            <div className="space-y-1 border rounded-md p-3">
              {PERMISSION_GROUPS.map((group) => {
                const allChecked = group.children.every((k) => permissions[k])
                const someChecked = group.children.some((k) => permissions[k])
                const collapsed = collapsedGroups.has(group.key)
                const groupInputId = `permission-group-${group.key}`
                return (
                  <div key={group.key}>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        className="p-0.5 rounded hover:bg-accent transition-colors"
                        onClick={() =>
                          setCollapsedGroups((prev) => {
                            const next = new Set(prev)
                            if (next.has(group.key)) {
                              next.delete(group.key)
                            } else {
                              next.add(group.key)
                            }
                            return next
                          })
                        }
                      >
                        <ChevronDown
                          className={`size-3.5 text-muted-foreground transition-transform ${
                            collapsed ? "-rotate-90" : ""
                          }`}
                        />
                      </button>
                      <div className="flex flex-1 items-center gap-2">
                        <Checkbox
                          id={groupInputId}
                          checked={
                            allChecked
                              ? true
                              : someChecked
                                ? "indeterminate"
                                : false
                          }
                          onCheckedChange={(v) => {
                            const checked = !!v
                            setPermissions((p) => {
                              const next = { ...p }
                              group.children.forEach((k) => {
                                next[k] = checked
                              })
                              return next
                            })
                          }}
                        />
                        <Label
                          htmlFor={groupInputId}
                          className="flex flex-1 cursor-pointer items-center gap-2 text-sm font-medium"
                        >
                          {group.label}
                          {someChecked && !allChecked && (
                            <span className="text-xs font-normal text-muted-foreground">
                              (部分选中)
                            </span>
                          )}
                        </Label>
                      </div>
                    </div>
                    {!collapsed && (
                      <div className="ml-10 mt-1 space-y-1">
                        {group.children.map((key) => {
                          const permissionInputId = `permission-${key}`
                          return (
                            <div key={key} className="flex items-center gap-2">
                              <Checkbox
                                id={permissionInputId}
                                checked={permissions[key] || false}
                                onCheckedChange={(v) =>
                                  setPermissions((p) => ({
                                    ...p,
                                    [key]: !!v,
                                  }))
                                }
                              />
                              <Label
                                htmlFor={permissionInputId}
                                className="cursor-pointer text-sm text-muted-foreground"
                              >
                                {FEATURE_LABELS[key] || key}
                              </Label>
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        </div>
        <DialogFooter>
          <LoadingButton
            onClick={handleSave}
            loading={isPending}
            disabled={!name.trim()}
          >
            保存
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Roles() {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingRole, setEditingRole] = useState<RolePublic | undefined>()
  const [deleteTarget, setDeleteTarget] = useState<RolePublic | null>(null)

  const { data: roles } = useQuery<RolePublic[]>({
    queryKey: ["roles"],
    queryFn: () => RolesService.listRoles(),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => RolesService.deleteRole({ roleId: id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roles"] })
      setDeleteTarget(null)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">角色管理</h1>
          <p className="text-muted-foreground">
            管理角色权限与用户分配 · {roles?.length || 0} 个角色
          </p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setEditingRole(undefined)
            setDialogOpen(true)
          }}
        >
          <Plus className="size-4" /> 新建角色
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {roles?.map((role) => (
          <Card key={role.id}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base flex items-center gap-2">
                  {role.name}
                  {role.is_system && (
                    <Badge variant="secondary" className="text-xs">
                      <ShieldAlert className="size-3 mr-0.5" />
                      系统
                    </Badge>
                  )}
                </CardTitle>
                <div className="flex gap-1">
                  <Button
                    variant="ghost"
                    size="icon"
                    className="size-8"
                    onClick={() => {
                      setEditingRole(role)
                      setDialogOpen(true)
                    }}
                  >
                    <Pencil className="size-3.5" />
                  </Button>
                  {!role.is_system && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="size-8 text-destructive"
                      onClick={() => setDeleteTarget(role)}
                    >
                      <Trash2 className="size-3.5" />
                    </Button>
                  )}
                </div>
              </div>
              {role.description && (
                <p className="text-sm text-muted-foreground">
                  {role.description}
                </p>
              )}
            </CardHeader>
            <CardContent>
              <div className="flex flex-wrap gap-1">
                {role.permissions &&
                  Object.entries(role.permissions)
                    .filter(([, v]) => v)
                    .map(([key]) => (
                      <Badge key={key} variant="outline" className="text-xs">
                        {FEATURE_LABELS[key] || key}
                      </Badge>
                    ))}
                {(!role.permissions ||
                  !Object.values(role.permissions).some(Boolean)) && (
                  <span className="text-xs text-muted-foreground">无权限</span>
                )}
              </div>
              {role.users_count !== undefined && (
                <p className="text-xs text-muted-foreground mt-3">
                  {role.users_count} 个用户
                </p>
              )}
            </CardContent>
          </Card>
        ))}
        {(!roles || roles.length === 0) && (
          <p className="text-muted-foreground col-span-full text-center py-8">
            暂无角色，点击"新建角色"开始
          </p>
        )}
      </div>

      <RoleForm
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        role={editingRole}
      />

      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={() => setDeleteTarget(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认删除</AlertDialogTitle>
            <AlertDialogDescription>
              确定要删除角色 "{deleteTarget?.name}"
              吗？已分配此角色的用户将失去对应权限。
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

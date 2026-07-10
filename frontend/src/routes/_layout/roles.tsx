import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { ChevronDown, Pencil, Plus, ShieldAlert, Trash2 } from "lucide-react"
import { useEffect, useState } from "react"

import {
  FeaturesService,
  type FeatureNodePublic,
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
import { collectPermissionKeys, filterFeatureTree } from "@/lib/features"
import { requirePermission } from "@/lib/route-permissions"

export const Route = createFileRoute("/_layout/roles")({
  component: Roles,
  beforeLoad: async () => {
    await requirePermission("role_management")
  },
  head: () => ({ meta: [{ title: "角色管理 - Project Template" }] }),
})

function RoleForm({
  open,
  onOpenChange,
  role,
  featureTree,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  role?: RolePublic
  featureTree: FeatureNodePublic[]
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [name, setName] = useState(role?.name || "")
  const [description, setDescription] = useState(role?.description || "")
  const [permissions, setPermissions] = useState<Record<string, boolean>>(
    (role?.permissions as Record<string, boolean>) || {},
  )

  const roleEditorTree = filterFeatureTree(
    featureTree,
    (feature) => !!feature.show_in_role_editor,
  )
  const groupKeys = roleEditorTree
    .flatMap(function walk(feature): string[] {
      if (!feature.is_group) {
        return []
      }
      return [feature.key, ...(feature.children || []).flatMap(walk)]
    })
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(
    new Set(groupKeys),
  )

  const isEdit = !!role
  const isSystemRole = !!role?.is_system
  const canChangeName = !role?.is_system
  const allPermissionKeys = Array.from(
    new Set(
      roleEditorTree.flatMap(function walk(feature): string[] {
        const own = feature.permission_key ? [feature.permission_key] : []
        return [...own, ...(feature.children || []).flatMap(walk)]
      }),
    ),
  )
  const effectivePermissions = isSystemRole
    ? Object.fromEntries(allPermissionKeys.map((key) => [key, true]))
    : permissions

  useEffect(() => {
    if (!open) {
      return
    }
    setName(role?.name || "")
    setDescription(role?.description || "")
    setPermissions((role?.permissions as Record<string, boolean>) || {})
    setCollapsedGroups(new Set(groupKeys))
  }, [open, role, groupKeys.join("|")])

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
      updateMutation.mutate(
        canChangeName || !isSystemRole
          ? data
          : { description },
      )
    } else {
      createMutation.mutate(data)
    }
  }

  const isPending = createMutation.isPending || updateMutation.isPending

  const renderFeatureNode = (feature: FeatureNodePublic, depth = 0) => {
    const permissionKeys = collectPermissionKeys(feature)
    const allChecked =
      permissionKeys.length > 0 &&
      permissionKeys.every((key) => effectivePermissions[key])
    const someChecked = permissionKeys.some((key) => effectivePermissions[key])
    const collapsed = collapsedGroups.has(feature.key)
    const inputId = `feature-${feature.key}`

    if (feature.is_group) {
      return (
        <div key={feature.key}>
          <div className="flex items-center gap-1" style={{ marginLeft: depth * 20 }}>
            <button
              type="button"
              className="p-0.5 rounded hover:bg-accent transition-colors"
              onClick={() =>
                setCollapsedGroups((prev) => {
                  const next = new Set(prev)
                  if (next.has(feature.key)) {
                    next.delete(feature.key)
                  } else {
                    next.add(feature.key)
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
            {permissionKeys.length > 0 ? (
              <Checkbox
                id={inputId}
                checked={allChecked ? true : someChecked ? "indeterminate" : false}
                disabled={isSystemRole}
                onCheckedChange={(value) => {
                  const checked = !!value
                  setPermissions((prev) => {
                    const next = { ...prev }
                    permissionKeys.forEach((key) => {
                      next[key] = checked
                    })
                    return next
                  })
                }}
              />
            ) : (
              <span className="inline-block size-4" />
            )}
            <Label
              htmlFor={permissionKeys.length > 0 ? inputId : undefined}
              className="flex flex-1 cursor-pointer items-center gap-2 text-sm font-medium"
            >
              {feature.title}
              {someChecked && !allChecked && (
                <span className="text-xs font-normal text-muted-foreground">
                  (部分选中)
                </span>
              )}
            </Label>
          </div>
          {!collapsed && (
            <div className="mt-1 space-y-1">
              {(feature.children || []).map((child) => renderFeatureNode(child, depth + 1))}
            </div>
          )}
        </div>
      )
    }

    const permissionKey = feature.permission_key || feature.key
    return (
      <div
        key={feature.key}
        className="flex items-center gap-2"
        style={{ marginLeft: depth * 20 + 24 }}
      >
        <Checkbox
          id={inputId}
          checked={effectivePermissions[permissionKey] || false}
          disabled={isSystemRole}
          onCheckedChange={(value) =>
            setPermissions((prev) => ({
              ...prev,
              [permissionKey]: !!value,
            }))
          }
        />
        <Label
          htmlFor={inputId}
          className="cursor-pointer text-sm text-muted-foreground"
        >
          {feature.title}
        </Label>
      </div>
    )
  }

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
            <div className="space-y-1 rounded-md border p-3">
              {roleEditorTree.map((feature) => renderFeatureNode(feature))}
            </div>
            {isSystemRole && (
              <p className="text-xs text-muted-foreground">
                系统管理员默认拥有全部权限，不能单独取消或修改。
              </p>
            )}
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
  const { data: featureTree = [] } = useQuery<FeatureNodePublic[]>({
    queryKey: ["features", "tree"],
    queryFn: () => FeaturesService.getFeatureTree(),
  })
  const roleEditorTree = filterFeatureTree(
    featureTree,
    (item) => !!item.show_in_role_editor,
  )
  const allPermissionKeys = Array.from(
    new Set(
      roleEditorTree.flatMap(function walk(feature): string[] {
        const own = feature.permission_key ? [feature.permission_key] : []
        return [...own, ...(feature.children || []).flatMap(walk)]
      }),
    ),
  )

  const deleteMutation = useMutation({
    mutationFn: (id: number) => RolesService.deleteRole({ roleId: id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roles"] })
      setDeleteTarget(null)
    },
    onError: (err) => toast.showErrorToast(String(err)),
  })

  const permissionLabelMap = new Map<string, string>()
  for (const feature of roleEditorTree) {
    const stack = [feature]
    while (stack.length > 0) {
      const current = stack.pop()!
      if (current.permission_key) {
        permissionLabelMap.set(current.permission_key, current.title)
      }
      stack.push(...(current.children || []))
    }
  }

  return (
    <div className="app-page">
      <div className="app-page-header-row">
        <div className="app-page-header">
          <h1 className="app-page-title">角色管理</h1>
          <p className="app-page-description">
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

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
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
              {(() => {
                const displayPermissions = role.is_system
                  ? Object.fromEntries(allPermissionKeys.map((key) => [key, true]))
                  : role.permissions
                const activePermissionKeys = Object.entries(displayPermissions || {})
                  .filter(([, value]) => value)
                  .map(([key]) => key)

                return (
              <div className="flex flex-wrap gap-1">
                    {activePermissionKeys.map((key) => (
                      <Badge key={key} variant="outline" className="text-xs">
                        {permissionLabelMap.get(key) || key}
                      </Badge>
                    ))}
                    {activePermissionKeys.length === 0 && (
                  <span className="text-xs text-muted-foreground">无权限</span>
                    )}
              </div>
                )
              })()}
              {role.users_count !== undefined && (
                <p className="mt-3 text-xs text-muted-foreground">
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
        featureTree={featureTree}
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

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { ChevronDown, Copy, Plus, Trash2 } from "lucide-react"
import { useEffect, useMemo, useState } from "react"

import {
  ApiTokensService,
  FeaturesService,
  OpenAPI,
  type ApiTokenCreate,
  type ApiTokenCreateResult,
  type ApiTokenPublic,
  type FeatureNodePublic,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import useCustomToast from "@/hooks/useCustomToast"
import { collectPermissionKeys, filterFeatureTree } from "@/lib/features"
import { requirePermission } from "@/lib/route-permissions"

export const Route = createFileRoute("/_layout/api-tokens")({
  component: ApiTokensPage,
  beforeLoad: async () => {
    await requirePermission("api_tokens")
  },
  head: () => ({ meta: [{ title: "API 令牌 - Project Template" }] }),
})

function formatDateTime(value?: string | null) {
  if (!value) {
    return "未使用"
  }
  return new Date(value).toLocaleString("zh-CN", { hour12: false })
}

function buildApiExampleBase() {
  const configuredBase = OpenAPI.BASE?.trim()
  if (configuredBase) {
    return configuredBase.endsWith("/") ? configuredBase.slice(0, -1) : configuredBase
  }
  return window.location.origin
}

type ApiTokenCreateWithPermissions = ApiTokenCreate & {
  permissions: Record<string, boolean>
}

type ApiTokenPublicWithPermissions = ApiTokenPublic & {
  permissions?: Record<string, boolean>
}

function CreateTokenDialog({
  open,
  onOpenChange,
  featureTree,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  featureTree: FeatureNodePublic[]
}) {
  const queryClient = useQueryClient()
  const toast = useCustomToast()
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [expiresInDays, setExpiresInDays] = useState("30")
  const [createdResult, setCreatedResult] = useState<ApiTokenCreateResult | null>(null)
  const [permissions, setPermissions] = useState<Record<string, boolean>>({})

  const roleEditorTree = filterFeatureTree(
    featureTree,
    (feature) => !!feature.show_in_role_editor,
  )
  const groupKeys = roleEditorTree.flatMap(function walk(feature): string[] {
    if (!feature.is_group) {
      return []
    }
    return [feature.key, ...(feature.children || []).flatMap(walk)]
  })
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(new Set(groupKeys))

  useEffect(() => {
    if (!open || createdResult) {
      return
    }
    setPermissions({})
    setCollapsedGroups(new Set(groupKeys))
  }, [open, createdResult, groupKeys.join("|")])

  const createMutation = useMutation({
    mutationFn: (requestBody: ApiTokenCreateWithPermissions) =>
      ApiTokensService.createApiToken({ requestBody }),
    onSuccess: (result) => {
      setCreatedResult(result)
      queryClient.invalidateQueries({ queryKey: ["api-tokens"] })
      setName("")
      setDescription("")
      setExpiresInDays("30")
      setPermissions({})
    },
    onError: (error) => {
      toast.showErrorToast(String(error))
    },
  })

  const handleCreate = () => {
    const requestBody = {
      name: name.trim(),
      permissions,
      description: description.trim() || null,
    } as ApiTokenCreateWithPermissions
    if (expiresInDays.trim()) {
      requestBody.expires_in_days = Number(expiresInDays)
    }
    createMutation.mutate(requestBody)
  }

  const handleCopy = async () => {
    if (!createdResult?.token) {
      return
    }
    await navigator.clipboard.writeText(createdResult.token)
    toast.showSuccessToast("令牌已复制到剪贴板")
  }

  const selectedPermissionCount = Object.values(permissions).filter(Boolean).length

  const renderFeatureNode = (feature: FeatureNodePublic, depth = 0) => {
    const permissionKeys = collectPermissionKeys(feature)
    const allChecked =
      permissionKeys.length > 0 && permissionKeys.every((key) => permissions[key])
    const someChecked = permissionKeys.some((key) => permissions[key])
    const collapsed = collapsedGroups.has(feature.key)
    const inputId = `api-token-feature-${feature.key}`

    if (feature.is_group) {
      return (
        <div key={feature.key}>
          <div className="flex items-center gap-1" style={{ marginLeft: depth * 20 }}>
            <button
              type="button"
              className="rounded p-0.5 transition-colors hover:bg-accent"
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
          checked={permissions[permissionKey] || false}
          onCheckedChange={(value) =>
            setPermissions((prev) => ({
              ...prev,
              [permissionKey]: !!value,
            }))
          }
        />
        <Label htmlFor={inputId} className="cursor-pointer text-sm text-muted-foreground">
          {feature.title}
        </Label>
      </div>
    )
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) {
          setCreatedResult(null)
        }
        onOpenChange(nextOpen)
      }}
    >
      <DialogContent className="max-w-xl">
        {createdResult ? (
          <>
            <DialogHeader>
              <DialogTitle>令牌已创建</DialogTitle>
              <DialogDescription>
                这个完整令牌只会显示一次，请立即保存。
              </DialogDescription>
            </DialogHeader>
            <div className="grid gap-3">
              <div className="rounded-md border bg-muted/30 p-3">
                <code className="break-all text-sm">{createdResult.token}</code>
              </div>
              <p className="text-xs text-muted-foreground">
                令牌名称：{createdResult.item.name}，前缀：{createdResult.item.token_prefix}
              </p>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => void handleCopy()}>
                <Copy className="size-4" /> 复制令牌
              </Button>
              <Button onClick={() => onOpenChange(false)}>完成</Button>
            </DialogFooter>
          </>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>新建 API 令牌</DialogTitle>
              <DialogDescription>
                给脚本、自动化工具或第三方系统使用的长期访问凭证。
              </DialogDescription>
            </DialogHeader>
            <div className="grid gap-4 py-2">
              <div className="grid gap-2">
                <Label htmlFor="token-name">名称</Label>
                <Input
                  id="token-name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="例如：本地同步脚本"
                />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="token-description">说明</Label>
                <Textarea
                  id="token-description"
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder="可选，用来备注这个令牌的用途"
                  rows={3}
                />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="token-expire-days">有效期（天）</Label>
                <Input
                  id="token-expire-days"
                  type="number"
                  min={1}
                  value={expiresInDays}
                  onChange={(event) => setExpiresInDays(event.target.value)}
                  placeholder="留空表示永不过期"
                />
              </div>
              <div className="grid gap-2">
                <div className="flex items-center justify-between">
                  <Label>令牌权限范围</Label>
                  <span className="text-xs text-muted-foreground">
                    已勾选 {selectedPermissionCount} 项
                  </span>
                </div>
                <div className="space-y-1 rounded-md border p-3">
                  {roleEditorTree.map((feature) => renderFeatureNode(feature))}
                </div>
                <p className="text-xs text-muted-foreground">
                  令牌只能访问这里勾选的功能，而且永远不会超过当前账号本身已有的权限。
                </p>
              </div>
            </div>
            <DialogFooter>
              <LoadingButton
                onClick={handleCreate}
                loading={createMutation.isPending}
                disabled={!name.trim() || selectedPermissionCount === 0}
              >
                创建令牌
              </LoadingButton>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

function ApiTokensPage() {
  const toast = useCustomToast()
  const queryClient = useQueryClient()
  const [dialogOpen, setDialogOpen] = useState(false)

  const { data: items = [] } = useQuery<ApiTokenPublic[]>({
    queryKey: ["api-tokens"],
    queryFn: () => ApiTokensService.listApiTokens(),
  })
  const { data: featureTree = [] } = useQuery<FeatureNodePublic[]>({
    queryKey: ["features", "tree"],
    queryFn: () => FeaturesService.getFeatureTree(),
  })

  const revokeMutation = useMutation({
    mutationFn: (tokenId: number) => ApiTokensService.revokeApiToken({ tokenId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["api-tokens"] })
    },
    onError: (error) => {
      toast.showErrorToast(String(error))
    },
  })

  const exampleBase = useMemo(() => buildApiExampleBase(), [])
  const exampleCommand = `curl -X GET "${exampleBase}/api/v1/auth/profile" \\
  -H "Authorization: Bearer <YOUR_API_TOKEN>"`
  const permissionLabelMap = useMemo(() => {
    const map = new Map<string, string>()
    for (const feature of filterFeatureTree(
      featureTree,
      (item) => !!item.show_in_role_editor,
    )) {
      const stack = [feature]
      while (stack.length > 0) {
        const current = stack.pop()!
        if (current.permission_key) {
          map.set(current.permission_key, current.title)
        }
        stack.push(...(current.children || []))
      }
    }
    return map
  }, [featureTree])

  return (
    <div className="app-page">
      <div className="app-page-header-row">
        <div className="app-page-header">
          <h1 className="app-page-title">API 令牌</h1>
          <p className="app-page-description">
            为脚本、集成服务和外部系统生成长期 API 访问凭证
          </p>
        </div>
        <div className="app-page-actions">
          <Button onClick={() => setDialogOpen(true)}>
            <Plus className="size-4" /> 新建令牌
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>调用示例</CardTitle>
          <CardDescription>
            创建令牌后，把它放进 `Authorization: Bearer ...` 请求头即可访问后端 API。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-md border bg-muted/30 p-4">
            <pre className="overflow-x-auto whitespace-pre-wrap text-xs leading-5">
              {exampleCommand}
            </pre>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="text-muted-foreground">API 文档地址</span>
            <Badge variant="outline">{exampleBase}/docs</Badge>
          </div>
        </CardContent>
      </Card>

      <section className="space-y-3">
        <div className="app-page-header">
          <h2 className="text-xl font-semibold">我的令牌</h2>
          <p className="app-page-description">
            每个令牌都需要单独勾选权限范围，且不会超过当前账号本身已有权限。
          </p>
        </div>
        {items.length === 0 ? (
          <div className="rounded-lg border border-dashed bg-muted/20 px-4 py-8 text-center text-sm text-muted-foreground">
            还没有创建任何 API 令牌。
          </div>
        ) : (
          <Table className="table-fixed">
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-[280px]">令牌</TableHead>
                <TableHead className="w-[120px]">状态</TableHead>
                <TableHead className="w-[220px]">权限范围</TableHead>
                <TableHead className="w-[170px]">创建时间</TableHead>
                <TableHead className="w-[170px]">最近使用</TableHead>
                <TableHead className="w-[170px]">过期时间</TableHead>
                <TableHead className="w-[120px] text-right">操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((item) => {
                const tokenItem = item as ApiTokenPublicWithPermissions
                const isRevoked = !!item.revoked_at
                const isExpired =
                  !!item.expires_at &&
                  new Date(item.expires_at).getTime() <= Date.now()

                return (
                  <TableRow key={item.id}>
                    <TableCell className="align-middle">
                      <div className="space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">{item.name}</span>
                          <Badge variant="outline">{item.token_prefix}</Badge>
                        </div>
                        {item.description && (
                          <p className="whitespace-normal text-sm text-muted-foreground">
                            {item.description}
                          </p>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="align-middle">
                      {isRevoked && <Badge variant="secondary">已撤销</Badge>}
                      {!isRevoked && isExpired && (
                        <Badge variant="secondary">已过期</Badge>
                      )}
                      {!isRevoked && !isExpired && <Badge>生效中</Badge>}
                    </TableCell>
                    <TableCell className="align-middle">
                      <div className="flex flex-wrap gap-1.5 whitespace-normal">
                        {Object.entries(tokenItem.permissions || {})
                          .filter(([, value]) => value)
                          .map(([key]) => (
                            <Badge key={key} variant="secondary" className="text-xs">
                              {permissionLabelMap.get(key) || key}
                            </Badge>
                          ))}
                      </div>
                    </TableCell>
                    <TableCell className="align-middle text-muted-foreground">
                      {formatDateTime(item.created_at)}
                    </TableCell>
                    <TableCell className="align-middle text-muted-foreground">
                      {formatDateTime(item.last_used_at)}
                    </TableCell>
                    <TableCell className="align-middle text-muted-foreground">
                      {item.expires_at ? formatDateTime(item.expires_at) : "永不过期"}
                    </TableCell>
                    <TableCell className="align-middle text-right">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={isRevoked || revokeMutation.isPending}
                        onClick={() => revokeMutation.mutate(item.id)}
                      >
                        <Trash2 className="size-4" /> 撤销
                      </Button>
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        )}
      </section>

      <CreateTokenDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        featureTree={featureTree}
      />
    </div>
  )
}

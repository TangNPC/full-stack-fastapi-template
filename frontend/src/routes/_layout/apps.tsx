import { useMutation, useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import {
  ArrowLeftRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  FolderSync,
  Loader2,
  MoreHorizontal,
  Package,
  RefreshCw,
  Search,
  User,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { type WinrobotApp, WinrobotService, YdAccountsService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"

interface YdAccountOption {
  id: number
  name: string
  username: string
}

export const Route = createFileRoute("/_layout/apps")({
  component: Apps,
  beforeLoad: async () => {
    await requirePermission("apps")
  },
  head: () => ({ meta: [{ title: "应用管理 - XbotProject" }] }),
})

function Apps() {
  const toast = useCustomToast()

  // --- YDAccount selector ---
  const [selectedYdAccount, setSelectedYdAccount] =
    useState<YdAccountOption | null>(() => {
      if (typeof window !== "undefined") {
        const saved = localStorage.getItem("selectedYdAccount")
        return saved ? JSON.parse(saved) : null
      }
      return null
    })

  const { data: ydAccountsData } = useQuery({
    queryKey: ["yd-accounts"],
    queryFn: () => YdAccountsService.listAccounts({ limit: 100 }),
    staleTime: 5 * 60 * 1000,
  })
  const ydAccounts: YdAccountOption[] =
    (ydAccountsData as unknown as any[])?.map((a: any) => ({
      id: a.id,
      name: a.name,
      username: a.username,
    })) || []

  // --- Tab / search / pagination ---
  const [activeTab, setActiveTab] = useState("my")
  const [searchQuery, setSearchQuery] = useState("")
  const [debouncedSearch, setDebouncedSearch] = useState("")
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize, setPageSize] = useState(30)
  const [selectedApps, setSelectedApps] = useState<string[]>([])
  const [fetchTrigger, setFetchTrigger] = useState(0)
  const prevFetchTrigger = useRef(0)

  // Debounce search
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchQuery), 500)
    return () => clearTimeout(timer)
  }, [searchQuery])

  useEffect(() => {
    setCurrentPage(1)
  }, [])

  // --- Dialog state ---
  const [migrateDialogOpen, setMigrateDialogOpen] = useState(false)
  const [migratingApp, setMigratingApp] = useState<WinrobotApp | null>(null)
  const [migrateAppName, setMigrateAppName] = useState("")
  const [targetYdAccount, setTargetYdAccount] = useState<number | null>(null)

  const [batchMigrateOpen, setBatchMigrateOpen] = useState(false)
  const [batchMigrateTarget, setBatchMigrateTarget] = useState<number | null>(
    null,
  )

  const [uploadOpen, setUploadOpen] = useState(false)
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadTargetAccount, setUploadTargetAccount] = useState<number | null>(
    null,
  )
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [importShareOpen, setImportShareOpen] = useState(false)
  const [importShareUrl, setImportShareUrl] = useState("")
  const [importSharePassword, setImportSharePassword] = useState("")
  const [importShareAppName, setImportShareAppName] = useState("")

  // --- Queries ---
  const isSharedTab = activeTab === "shared"
  const isRecycleTab = activeTab === "trash"

  const {
    data: appsData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: [
      "winrobot-apps",
      selectedYdAccount?.id,
      currentPage,
      pageSize,
      activeTab,
      debouncedSearch,
      fetchTrigger,
    ],
    queryFn: async () => {
      if (!selectedYdAccount) return { results: [], count: 0 }
      if (isSharedTab) {
        return WinrobotService.getSharedApps({
          ydAccountId: selectedYdAccount.id,
          page: currentPage,
          size: pageSize,
          name: debouncedSearch,
        })
      }
      if (isRecycleTab) {
        return WinrobotService.getRecycleApps({
          ydAccountId: selectedYdAccount.id,
          page: currentPage,
          size: pageSize,
          name: debouncedSearch,
        })
      }
      return WinrobotService.getApps({
        ydAccountId: selectedYdAccount.id,
        page: currentPage,
        size: pageSize,
        name: debouncedSearch,
      })
    },
    enabled: !!selectedYdAccount,
    staleTime: 5 * 60 * 1000,
    refetchOnWindowFocus: false,
    refetchOnMount: false,
  })

  useEffect(() => {
    if (fetchTrigger !== prevFetchTrigger.current && selectedYdAccount) {
      prevFetchTrigger.current = fetchTrigger
      refetch()
    }
  }, [fetchTrigger, selectedYdAccount, refetch])

  const apps: WinrobotApp[] = appsData?.results || []
  const totalCount = appsData?.count || 0
  const totalPages = Math.ceil(totalCount / pageSize) || 1

  // --- Mutations ---
  const migrateMutation = useMutation({
    mutationFn: (data: {
      source_yd_account_id: number
      target_yd_account_id: number
      app_id: string
      app_name: string
    }) => WinrobotService.migrateApp({ requestBody: data }),
    onSuccess: () => {
      toast.showSuccessToast("应用迁移成功")
      setMigrateDialogOpen(false)
      setFetchTrigger((p) => p + 1)
    },
    onError: (err: Error) => toast.showErrorToast(err.message || "迁移失败"),
  })

  const batchMigrateMutation = useMutation({
    mutationFn: async (data: { target_yd_account_id: number }) => {
      let success = 0
      let failed = 0
      for (const appId of selectedApps) {
        const app = apps.find((a) => a.app_id === appId)
        if (app) {
          try {
            await WinrobotService.migrateApp({
              requestBody: {
                source_yd_account_id: selectedYdAccount!.id,
                target_yd_account_id: data.target_yd_account_id,
                app_id: appId,
                app_name: app.name,
              },
            })
            success++
          } catch {
            failed++
          }
        }
      }
      return { success, failed }
    },
    onSuccess: (results) => {
      toast.showSuccessToast(
        `批量迁移完成: 成功 ${results.success} 个, 失败 ${results.failed} 个`,
      )
      setBatchMigrateOpen(false)
      setSelectedApps([])
      setFetchTrigger((p) => p + 1)
    },
    onError: (err: Error) =>
      toast.showErrorToast(err.message || "批量迁移失败"),
  })

  const uploadMutation = useMutation({
    mutationFn: (data: {
      file: File
      yd_account_id: number
      app_name?: string
    }) =>
      WinrobotService.uploadApp({
        formData: {
          file: data.file,
          yd_account_id: data.yd_account_id,
          app_name: data.app_name || "",
        },
      }),
    onSuccess: () => {
      toast.showSuccessToast("应用上传成功")
      setUploadOpen(false)
      setUploadFile(null)
      setUploadTargetAccount(null)
      setFetchTrigger((p) => p + 1)
    },
    onError: (err: Error) => toast.showErrorToast(err.message || "上传失败"),
  })

  const importShareMutation = useMutation({
    mutationFn: (data: {
      yd_account_id: number
      share_url: string
      password?: string
      app_name?: string
    }) => WinrobotService.importShareApp({ requestBody: data }),
    onSuccess: (res) => {
      toast.showSuccessToast(`导入成功: ${res?.app_name || "应用"}`)
      setImportShareOpen(false)
      setImportShareUrl("")
      setImportSharePassword("")
      setImportShareAppName("")
      setFetchTrigger((p) => p + 1)
    },
    onError: (err: Error) => toast.showErrorToast(err.message || "导入失败"),
  })

  // --- Handlers ---
  const handleSelectYdAccount = (yd: YdAccountOption) => {
    setSelectedYdAccount(yd)
    localStorage.setItem("selectedYdAccount", JSON.stringify(yd))
    setCurrentPage(1)
    setFetchTrigger((p) => p + 1)
  }

  const handleClearYdAccount = () => {
    setSelectedYdAccount(null)
    localStorage.removeItem("selectedYdAccount")
  }

  const handleTabChange = (tab: string) => {
    setActiveTab(tab)
    setSelectedApps([])
    setCurrentPage(1)
    if (selectedYdAccount) setFetchTrigger((p) => p + 1)
  }

  const handleRefresh = async () => {
    if (!selectedYdAccount) {
      toast.showErrorToast("请先选择影刀用户")
      return
    }
    await refetch()
  }

  const handleSelectAll = (checked: boolean) => {
    setSelectedApps(checked ? apps.map((a) => a.app_id) : [])
  }

  const handleSelectOne = (appId: string, checked: boolean) => {
    setSelectedApps((prev) =>
      checked ? [...prev, appId] : prev.filter((id) => id !== appId),
    )
  }

  const tabTitle =
    activeTab === "my"
      ? "我的应用"
      : activeTab === "shared"
        ? "已获应用"
        : "回收站"
  const emptyMessage = !selectedYdAccount
    ? "请先选择影刀用户获取列表"
    : apps.length === 0
      ? activeTab === "my"
        ? "该用户暂无应用"
        : activeTab === "shared"
          ? "该用户暂无已获应用"
          : "回收站为空"
      : ""

  return (
    <div className="xbot-page">
      {/* 标题栏 */}
      <div className="xbot-page-header-row">
        <div className="xbot-page-header">
          <h1 className="xbot-page-title">应用管理</h1>
          <p className="xbot-page-description">管理 ShadowBot 机器人应用</p>
        </div>
        <div className="xbot-page-actions">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              if (!selectedYdAccount) {
                toast.showErrorToast("请先选择影刀用户")
                return
              }
              setImportShareOpen(true)
            }}
          >
            <FolderSync className="h-4 w-4" />
            导入分享应用
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              if (!selectedYdAccount) {
                toast.showErrorToast("请先选择影刀用户")
                return
              }
              setUploadTargetAccount(selectedYdAccount.id)
              setUploadOpen(true)
            }}
          >
            <Package className="h-4 w-4" />
            上传应用包
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              if (selectedApps.length === 0) {
                toast.showErrorToast("请先选择要迁移的应用")
                return
              }
              setBatchMigrateOpen(true)
            }}
          >
            <ArrowLeftRight className="h-4 w-4" />
            批量迁移
          </Button>
        </div>
      </div>

      <div className="xbot-table-section">
        {/* Tab + YDAccount 选择 */}
        <div className="xbot-table-toolbar">
          <div className="xbot-toolbar-group">
            <Tabs value={activeTab} onValueChange={handleTabChange}>
              <TabsList>
                <TabsTrigger value="my">我的应用</TabsTrigger>
                <TabsTrigger value="shared">已获应用</TabsTrigger>
                <TabsTrigger value="trash">回收站</TabsTrigger>
              </TabsList>
            </Tabs>

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-9 gap-1 max-w-[200px]"
                >
                  <User className="h-4 w-4 shrink-0" />
                  {selectedYdAccount ? (
                    <span className="truncate">
                      {selectedYdAccount.name} ({selectedYdAccount.username})
                    </span>
                  ) : (
                    <span className="text-muted-foreground truncate">
                      选择影刀用户
                    </span>
                  )}
                  <ChevronDown className="h-3 w-3 ml-1 shrink-0" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start">
                <DropdownMenuLabel>切换影刀用户</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onClick={handleClearYdAccount}
                  className={!selectedYdAccount ? "bg-accent" : ""}
                >
                  全部用户
                </DropdownMenuItem>
                {ydAccounts.map((yd) => (
                  <DropdownMenuItem
                    key={yd.id}
                    onClick={() => handleSelectYdAccount(yd)}
                    className={
                      selectedYdAccount?.id === yd.id ? "bg-accent" : ""
                    }
                  >
                    <User className="h-4 w-4" />
                    {yd.name} ({yd.username})
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
          <div className="xbot-toolbar-group">
            <Button
              variant="outline"
              size="sm"
              onClick={handleRefresh}
              disabled={!selectedYdAccount || isLoading}
            >
              <RefreshCw
                className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`}
              />
              刷新应用
            </Button>
            <form
              autoComplete="off"
              onSubmit={(e) => e.preventDefault()}
              className="relative flex-1 sm:w-64 sm:flex-none"
            >
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                name="search-apps"
                placeholder="搜索应用名称或 ID..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-9"
                autoComplete="off"
              />
            </form>
          </div>
        </div>

        {/* 应用表格 */}
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-10">
                <Checkbox
                  checked={
                    selectedApps.length === apps.length && apps.length > 0
                  }
                  onCheckedChange={handleSelectAll}
                />
              </TableHead>
              <TableHead>应用</TableHead>
              <TableHead className="hidden md:table-cell">uuid</TableHead>
              <TableHead className="hidden sm:table-cell">版本</TableHead>
              <TableHead>状态</TableHead>
              <TableHead className="hidden lg:table-cell">更新时间</TableHead>
              <TableHead className="w-20">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading ? (
              <TableRow>
                <TableCell colSpan={7} className="h-24 text-center">
                  <Loader2 className="h-6 w-6 animate-spin mx-auto text-muted-foreground" />
                </TableCell>
              </TableRow>
            ) : emptyMessage ? (
              <TableRow>
                <TableCell
                  colSpan={7}
                  className="h-24 text-center text-muted-foreground"
                >
                  {emptyMessage}
                </TableCell>
              </TableRow>
            ) : (
              apps.map((app) => (
                <TableRow
                  key={app.app_id}
                  data-state={
                    selectedApps.includes(app.app_id) ? "selected" : undefined
                  }
                >
                  <TableCell>
                    <Checkbox
                      checked={selectedApps.includes(app.app_id)}
                      onCheckedChange={(checked) =>
                        handleSelectOne(app.app_id, checked as boolean)
                      }
                    />
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      {app.icon ? (
                        <img
                          src={app.icon}
                          alt={`${app.name} icon`}
                          className="h-7 w-7 rounded object-contain bg-muted shrink-0"
                        />
                      ) : (
                        <div className="h-7 w-7 rounded bg-muted flex items-center justify-center text-xs font-medium text-muted-foreground shrink-0">
                          {app.name?.charAt(0) || "?"}
                        </div>
                      )}
                      <span className="truncate">{app.name}</span>
                    </div>
                  </TableCell>
                  <TableCell className="hidden md:table-cell font-mono text-xs text-muted-foreground">
                    {app.app_id}
                  </TableCell>
                  <TableCell className="hidden sm:table-cell">
                    <Badge variant="outline" className="text-xs">
                      v{app.current_version}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    {app.version_status === "p" ? (
                      <Badge variant="default" className="text-xs">
                        发布
                      </Badge>
                    ) : (
                      <Badge variant="secondary" className="text-xs">
                        本地
                      </Badge>
                    )}
                  </TableCell>
                  <TableCell className="hidden lg:table-cell text-xs text-muted-foreground">
                    {app.update_time || "-"}
                  </TableCell>
                  <TableCell>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="ghost" size="icon" className="h-7 w-7">
                          <MoreHorizontal className="h-3.5 w-3.5" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          onClick={() => {
                            setMigratingApp(app)
                            setMigrateAppName(app.name)
                            setTargetYdAccount(null)
                            setMigrateDialogOpen(true)
                          }}
                        >
                          <ArrowLeftRight className="h-4 w-4" />
                          迁移
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>

        {/* 分页 */}
        {selectedYdAccount && totalCount > 0 ? (
          <div className="flex flex-col items-start justify-between gap-4 rounded-lg border p-4 sm:flex-row sm:items-center">
            <div className="flex flex-col sm:flex-row sm:items-center gap-4">
              <div className="text-sm text-muted-foreground">
                {selectedYdAccount.name} 共有{" "}
                <span className="font-medium text-foreground">
                  {totalCount}
                </span>{" "}
                个{tabTitle}
              </div>
              <div className="flex items-center gap-x-2">
                <p className="text-sm text-muted-foreground">每页</p>
                <Select
                  value={`${pageSize}`}
                  onValueChange={(v) => {
                    setPageSize(Number(v))
                    setCurrentPage(1)
                    setFetchTrigger((p) => p + 1)
                  }}
                >
                  <SelectTrigger className="h-8 w-[70px]">
                    <SelectValue placeholder={pageSize} />
                  </SelectTrigger>
                  <SelectContent side="top">
                    {[10, 20, 30, 50, 100].map((n) => (
                      <SelectItem key={n} value={`${n}`}>
                        {n}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              {selectedApps.length > 0 && (
                <div className="text-sm text-muted-foreground">
                  已选{" "}
                  <span className="font-medium text-foreground">
                    {selectedApps.length}
                  </span>{" "}
                  项
                </div>
              )}
            </div>

            <div className="flex items-center gap-x-6">
              <div className="flex items-center gap-x-1 text-sm text-muted-foreground">
                <span>第</span>
                <span className="font-medium text-foreground">
                  {currentPage}
                </span>
                <span>页，共</span>
                <span className="font-medium text-foreground">
                  {totalPages}
                </span>
                <span>页</span>
              </div>

              <div className="flex items-center gap-x-1">
                <Button
                  variant="outline"
                  size="sm"
                  className="h-8 w-8 p-0"
                  onClick={() => {
                    setCurrentPage(1)
                    setFetchTrigger((p) => p + 1)
                  }}
                  disabled={currentPage <= 1 || isLoading}
                >
                  <span className="sr-only">第一页</span>
                  <ChevronsLeft className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-8 w-8 p-0"
                  onClick={() => {
                    setCurrentPage((p) => p - 1)
                    setFetchTrigger((p) => p + 1)
                  }}
                  disabled={currentPage <= 1 || isLoading}
                >
                  <span className="sr-only">上一页</span>
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-8 w-8 p-0"
                  onClick={() => {
                    setCurrentPage((p) => p + 1)
                    setFetchTrigger((p) => p + 1)
                  }}
                  disabled={currentPage >= totalPages || isLoading}
                >
                  <span className="sr-only">下一页</span>
                  <ChevronRight className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-8 w-8 p-0"
                  onClick={() => {
                    setCurrentPage(totalPages)
                    setFetchTrigger((p) => p + 1)
                  }}
                  disabled={currentPage >= totalPages || isLoading}
                >
                  <span className="sr-only">最后一页</span>
                  <ChevronsRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-between rounded-lg border p-4 text-sm text-muted-foreground">
            <span>{!selectedYdAccount ? "请选择影刀用户" : emptyMessage}</span>
            {selectedApps.length > 0 && (
              <span>
                已选{" "}
                <span className="font-medium text-foreground">
                  {selectedApps.length}
                </span>{" "}
                项
              </span>
            )}
          </div>
        )}
      </div>

      {/* 迁移弹窗 */}
      <Dialog open={migrateDialogOpen} onOpenChange={setMigrateDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>迁移应用</DialogTitle>
            <DialogDescription>
              将「{migratingApp?.name}」迁移到其他影刀用户
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="grid gap-2">
              <Label>应用名称</Label>
              <Input
                placeholder="输入迁移后的应用名称"
                value={migrateAppName}
                onChange={(e) => setMigrateAppName(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label>选择目标用户</Label>
              <div className="border rounded-md max-h-48 overflow-y-auto">
                {ydAccounts.map((yd) => (
                  <button
                    type="button"
                    key={yd.id}
                    className={`flex w-full cursor-pointer items-center justify-between border-b px-4 py-2.5 text-left last:border-b-0 hover:bg-muted ${
                      targetYdAccount === yd.id ? "bg-primary/5" : ""
                    }`}
                    onClick={() => setTargetYdAccount(yd.id)}
                  >
                    <div>
                      <div className="font-medium text-sm">{yd.name}</div>
                      <div className="text-xs text-muted-foreground">
                        {yd.username}
                      </div>
                    </div>
                    {targetYdAccount === yd.id && (
                      <div className="w-4 h-4 rounded-full bg-primary" />
                    )}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setMigrateDialogOpen(false)}
              disabled={migrateMutation.isPending}
            >
              取消
            </Button>
            <Button
              disabled={!targetYdAccount || migrateMutation.isPending}
              onClick={() => {
                if (targetYdAccount && migratingApp && selectedYdAccount) {
                  migrateMutation.mutate({
                    source_yd_account_id: selectedYdAccount.id,
                    target_yd_account_id: targetYdAccount,
                    app_id: migratingApp.app_id,
                    app_name: migrateAppName || migratingApp.name,
                  })
                }
              }}
            >
              {migrateMutation.isPending ? "迁移中..." : "确认迁移"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 批量迁移弹窗 */}
      <Dialog open={batchMigrateOpen} onOpenChange={setBatchMigrateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>批量迁移应用</DialogTitle>
            <DialogDescription>
              将选中的 {selectedApps.length} 个应用迁移到其他影刀用户
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="grid gap-2">
              <Label>选择目标用户</Label>
              <div className="border rounded-md max-h-48 overflow-y-auto">
                {ydAccounts
                  .filter((yd) => yd.id !== selectedYdAccount?.id)
                  .map((yd) => (
                    <button
                      type="button"
                      key={yd.id}
                      className={`flex w-full cursor-pointer items-center justify-between border-b px-4 py-2.5 text-left last:border-b-0 hover:bg-muted ${
                        batchMigrateTarget === yd.id ? "bg-primary/5" : ""
                      }`}
                      onClick={() => setBatchMigrateTarget(yd.id)}
                    >
                      <div>
                        <div className="font-medium text-sm">{yd.name}</div>
                        <div className="text-xs text-muted-foreground">
                          {yd.username}
                        </div>
                      </div>
                      {batchMigrateTarget === yd.id && (
                        <div className="w-4 h-4 rounded-full bg-primary" />
                      )}
                    </button>
                  ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setBatchMigrateOpen(false)}
              disabled={batchMigrateMutation.isPending}
            >
              取消
            </Button>
            <Button
              disabled={!batchMigrateTarget || batchMigrateMutation.isPending}
              onClick={() => {
                if (batchMigrateTarget) {
                  batchMigrateMutation.mutate({
                    target_yd_account_id: batchMigrateTarget,
                  })
                }
              }}
            >
              {batchMigrateMutation.isPending
                ? "迁移中..."
                : `确认迁移 (${selectedApps.length})`}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 上传应用包弹窗 */}
      <Dialog open={uploadOpen} onOpenChange={setUploadOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>上传应用包</DialogTitle>
            <DialogDescription>
              上传本地 .bot 或 .zip 应用包到影刀账号
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="grid gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept=".bot,.zip"
                className="hidden"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              />
              <button
                type="button"
                className="flex w-full cursor-pointer flex-col items-center rounded-lg border border-dashed p-8 text-center transition-colors hover:bg-muted"
                onClick={() => fileInputRef.current?.click()}
              >
                <Package className="h-10 w-10 mx-auto text-muted-foreground mb-2" />
                <p className="text-sm font-medium">选择文件</p>
                <p className="text-xs text-muted-foreground">
                  支持 .bot 或 .zip 格式的应用包
                </p>
              </button>
              {uploadFile && (
                <p className="text-xs text-muted-foreground text-center">
                  已选择: {uploadFile.name}
                </p>
              )}
            </div>
            <div className="grid gap-2">
              <Label>目标用户</Label>
              <div className="border rounded-md max-h-48 overflow-y-auto">
                {ydAccounts.map((yd) => (
                  <button
                    type="button"
                    key={yd.id}
                    className={`flex w-full cursor-pointer items-center justify-between border-b px-4 py-2.5 text-left last:border-b-0 hover:bg-muted ${
                      uploadTargetAccount === yd.id ? "bg-primary/5" : ""
                    }`}
                    onClick={() => setUploadTargetAccount(yd.id)}
                  >
                    <div>
                      <div className="font-medium text-sm">{yd.name}</div>
                      <div className="text-xs text-muted-foreground">
                        {yd.username}
                      </div>
                    </div>
                    {uploadTargetAccount === yd.id && (
                      <div className="w-4 h-4 rounded-full bg-primary" />
                    )}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setUploadOpen(false)}
              disabled={uploadMutation.isPending}
            >
              取消
            </Button>
            <Button
              disabled={
                !uploadFile || !uploadTargetAccount || uploadMutation.isPending
              }
              onClick={() => {
                if (uploadFile && uploadTargetAccount) {
                  uploadMutation.mutate({
                    file: uploadFile,
                    yd_account_id: uploadTargetAccount,
                  })
                }
              }}
            >
              {uploadMutation.isPending ? "上传中..." : "确认上传"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 导入分享应用弹窗 */}
      <Dialog open={importShareOpen} onOpenChange={setImportShareOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>导入分享应用</DialogTitle>
            <DialogDescription>
              通过分享链接导入 ShadowBot/Winrobot 应用到当前用户
            </DialogDescription>
          </DialogHeader>
          <form
            autoComplete="off"
            onSubmit={(e) => e.preventDefault()}
            className="space-y-4 py-4"
          >
            <div className="grid gap-2">
              <Label>导入用户</Label>
              <div className="rounded-md border bg-background px-3 py-2 text-sm text-muted-foreground">
                {selectedYdAccount?.name} ({selectedYdAccount?.username})
              </div>
            </div>
            <div className="grid gap-2">
              <Label>分享链接 *</Label>
              <Input
                name="import-share-url"
                placeholder="粘贴分享链接，如 https://api.winrobot360.com/redirect/robot/share?inviteKey=xxx"
                value={importShareUrl}
                onChange={(e) => setImportShareUrl(e.target.value)}
                autoComplete="off"
              />
              <p className="text-xs text-muted-foreground">
                从影刀客户端复制应用分享链接
              </p>
            </div>
            <div className="grid gap-2">
              <Label>分享密码</Label>
              <Input
                name="import-share-password"
                type="password"
                placeholder="如果分享设了密码，请填写"
                value={importSharePassword}
                onChange={(e) => setImportSharePassword(e.target.value)}
                autoComplete="new-password"
              />
            </div>
            <div className="grid gap-2">
              <Label>应用名称（可选）</Label>
              <Input
                name="import-share-app-name"
                placeholder="留空则使用原始名称"
                value={importShareAppName}
                onChange={(e) => setImportShareAppName(e.target.value)}
                autoComplete="off"
              />
            </div>
          </form>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setImportShareOpen(false)}
              disabled={importShareMutation.isPending}
            >
              取消
            </Button>
            <Button
              disabled={!importShareUrl.trim() || importShareMutation.isPending}
              onClick={() => {
                if (importShareUrl.trim() && selectedYdAccount) {
                  importShareMutation.mutate({
                    yd_account_id: selectedYdAccount.id,
                    share_url: importShareUrl.trim(),
                    password: importSharePassword || undefined,
                    app_name: importShareAppName.trim() || undefined,
                  })
                }
              }}
            >
              {importShareMutation.isPending ? "导入中..." : "确认导入"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import type { ColumnDef } from "@tanstack/react-table"
import { Suspense } from "react"
import { type LoginRecordPublic, LoginRecordsService } from "@/client"
import { DataTable } from "@/components/Common/DataTable"
import { Badge } from "@/components/ui/badge"
import { requirePermission } from "@/lib/route-permissions"

function getLoginRecordsQueryOptions() {
  return {
    queryFn: () => LoginRecordsService.listLoginRecords(),
    queryKey: ["login-records"],
  }
}

export const Route = createFileRoute("/_layout/login-records")({
  component: LoginRecordsPage,
  beforeLoad: async () => {
    await requirePermission("user_management")
  },
  head: () => ({
    meta: [{ title: "登录记录 - Project Template" }],
  }),
})

const columns: ColumnDef<LoginRecordPublic>[] = [
  {
    accessorKey: "id",
    header: "记录ID",
    cell: ({ row }) => (
      <span className="font-mono text-xs">{row.original.id}</span>
    ),
  },
  {
    accessorKey: "username",
    header: "登录用户",
    cell: ({ row }) => (
      <div className="flex items-center gap-2">
        <span className="font-medium">{row.original.username}</span>
        {row.original.user_id ? (
          <Badge variant="outline" className="font-mono text-[11px]">
            UID {row.original.user_id}
          </Badge>
        ) : null}
      </div>
    ),
  },
  {
    accessorKey: "logged_in_at",
    header: "登录时间",
    cell: ({ row }) => (
      <span className="text-sm text-muted-foreground">
        {new Date(row.original.logged_in_at).toLocaleString("zh-CN", {
          hour12: false,
        })}
      </span>
    ),
  },
  {
    accessorKey: "ip_address",
    header: "IP",
    cell: ({ row }) => (
      <span className="font-mono text-xs text-muted-foreground">
        {row.original.ip_address || "-"}
      </span>
    ),
  },
  {
    accessorKey: "user_agent",
    header: "设备信息",
    cell: ({ row }) => (
      <span className="line-clamp-2 max-w-[480px] text-xs text-muted-foreground">
        {row.original.user_agent || "-"}
      </span>
    ),
  },
]

function LoginRecordsTableContent() {
  const { data } = useSuspenseQuery(getLoginRecordsQueryOptions())
  return <DataTable columns={columns} data={data} />
}

function LoginRecordsTable() {
  return (
    <Suspense
      fallback={
        <div className="rounded-lg border border-dashed p-10 text-sm text-muted-foreground">
          正在加载登录记录...
        </div>
      }
    >
      <LoginRecordsTableContent />
    </Suspense>
  )
}

function LoginRecordsPage() {
  return (
    <div className="app-page">
      <div className="app-page-header">
        <h1 className="app-page-title">登录记录</h1>
        <p className="app-page-description">
          查看什么用户在什么时候以什么 ID 登录了系统
        </p>
      </div>
      <LoginRecordsTable />
    </div>
  )
}

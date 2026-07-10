import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Suspense } from "react"

import { UsersService, type UserWithRoleOut } from "@/client"
import AddUser from "@/components/Admin/AddUser"
import { columns, type UserTableData } from "@/components/Admin/columns"
import { DataTable } from "@/components/Common/DataTable"
import PendingUsers from "@/components/Pending/PendingUsers"
import useAuth from "@/hooks/useAuth"
import { requirePermission } from "@/lib/route-permissions"

function getUsersQueryOptions() {
  return {
    queryFn: () => UsersService.listUsers(),
    queryKey: ["users"],
  }
}

export const Route = createFileRoute("/_layout/admin")({
  component: Admin,
  beforeLoad: async () => {
    await requirePermission("user_management")
  },
  head: () => ({
    meta: [{ title: "User Management - Project Template" }],
  }),
})

function UsersTableContent() {
  const { user: currentUser } = useAuth()
  const { data: users } = useSuspenseQuery(getUsersQueryOptions())

  const tableData: UserTableData[] = users.map((user: UserWithRoleOut) => ({
    ...user,
    isCurrentUser: currentUser?.id === user.id,
  }))

  return <DataTable columns={columns} data={tableData} />
}

function UsersTable() {
  return (
    <Suspense fallback={<PendingUsers />}>
      <UsersTableContent />
    </Suspense>
  )
}

function Admin() {
  return (
    <div className="app-page">
      <div className="app-page-header-row">
        <div className="app-page-header">
          <h1 className="app-page-title">用户管理</h1>
          <p className="app-page-description">管理用户账号与权限</p>
        </div>
        <AddUser />
      </div>
      <UsersTable />
    </div>
  )
}

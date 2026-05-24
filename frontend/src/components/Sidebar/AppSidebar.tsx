import {
  LayoutDashboard,
  Package,
  Settings,
  Shield,
  UserCog,
} from "lucide-react"

import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { NavMain, type NavGroupItem } from "./NavMain"
import { NavProjects } from "./NavProjects"
import { User } from "./User"

export function AppSidebar() {
  const { user: currentUser, hasPermission } = useAuth()
  const businessItems = [
    hasPermission("yd_accounts") && { title: "账号管理", url: "/yd-accounts" },
    hasPermission("apps") && { title: "应用管理", url: "/apps" },
    hasPermission("remote") && { title: "终端管理", url: "/remote" },
    hasPermission("work_queue") && { title: "工作队列", url: "/work-queue" },
  ].filter(Boolean) as { title: string; url: string }[]

  const navMain: NavGroupItem[] = [
    ...(hasPermission("dashboard")
      ? [
          {
            title: "首页",
            url: "/",
            icon: LayoutDashboard,
          },
        ]
      : []),
    ...(businessItems.length
      ? [
          {
            title: "影刀业务",
            url: "#",
            icon: Package,
            defaultOpen: true,
            items: businessItems,
          },
        ]
      : []),
    ...(hasPermission("user_management") || hasPermission("role_management")
      ? [
          {
            title: "系统管理" as const,
            url: "#" as const,
            icon: Shield,
            items: [
              ...(hasPermission("user_management")
                ? [
                    { title: "用户管理" as const, url: "/admin" as const },
                    {
                      title: "登录记录" as const,
                      url: "/login-records" as const,
                    },
                  ]
                : []),
              ...(hasPermission("role_management")
                ? [{ title: "角色管理" as const, url: "/roles" as const }]
                : []),
            ],
          },
        ]
      : []),
  ]

  const projects = [
    ...(hasPermission("account")
      ? [{ name: "账户设置", url: "/settings", icon: UserCog }]
      : []),
    ...(hasPermission("settings")
      ? [{ name: "系统设置", url: "/system-settings", icon: Settings }]
      : []),
  ]

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <NavMain items={navMain} />
        <NavProjects projects={projects} />
      </SidebarContent>
      <SidebarFooter>
        <SidebarAppearance />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar

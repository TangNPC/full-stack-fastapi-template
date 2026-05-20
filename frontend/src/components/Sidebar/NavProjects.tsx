import { Link as RouterLink, useRouterState } from "@tanstack/react-router"
import type { LucideIcon } from "lucide-react"

import {
  SidebarGroup,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"

export type ProjectItem = {
  name: string
  url: string
  icon: LucideIcon
}

export function NavProjects({ projects }: { projects: ProjectItem[] }) {
  const router = useRouterState()
  const currentPath = router.location.pathname

  return (
    <SidebarGroup className="group-data-[collapsible=icon]:hidden">
      <SidebarGroupLabel>系统</SidebarGroupLabel>
      <SidebarMenu>
        {projects.map((item) => (
          <SidebarMenuItem key={item.name}>
            <SidebarMenuButton asChild isActive={currentPath === item.url}>
              <RouterLink to={item.url}>
                <item.icon />
                <span>{item.name}</span>
              </RouterLink>
            </SidebarMenuButton>
          </SidebarMenuItem>
        ))}
      </SidebarMenu>
    </SidebarGroup>
  )
}

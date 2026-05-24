import { useState, useEffect } from "react"
import { Link as RouterLink, useRouterState } from "@tanstack/react-router"
import { ChevronRight, type LucideIcon } from "lucide-react"

import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  SidebarGroup,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  useSidebar,
} from "@/components/ui/sidebar"

export type NavGroupItem = {
  title: string
  url: string
  icon?: LucideIcon
  defaultOpen?: boolean
  items?: {
    title: string
    url: string
  }[]
}

export function NavMain({ items }: { items: NavGroupItem[] }) {
  const router = useRouterState()
  const currentPath = router.location.pathname
  const { isMobile, open, setOpen } = useSidebar()

  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>(() => {
    const defaults: Record<string, boolean> = {}
    for (const item of items) {
      if (item.items?.length) {
        defaults[item.title] = item.defaultOpen ?? false
      }
    }
    return defaults
  })

  useEffect(() => {
    for (const item of items) {
      if (item.items?.length) {
        const active = item.items.some((sub) => currentPath === sub.url)
        if (active) {
          setOpenGroups((prev) => ({ ...prev, [item.title]: true }))
        }
      }
    }
  }, [currentPath, items])

  return (
    <SidebarGroup>
      <SidebarGroupLabel>导航</SidebarGroupLabel>
      <SidebarMenu>
        {items.map((item) => {
          if (item.items?.length) {
            const isOpen = openGroups[item.title] ?? false
            return (
              <Collapsible
                key={item.title}
                asChild
                open={isOpen}
                onOpenChange={(open: boolean) =>
                  setOpenGroups((prev) => ({ ...prev, [item.title]: open }))
                }
                className="group/collapsible"
              >
                <SidebarMenuItem>
                  <CollapsibleTrigger asChild>
                    <SidebarMenuButton
                      tooltip={item.title}
                      onClick={(event) => {
                        if (!isMobile && !open) {
                          event.preventDefault()
                          setOpen(true)
                          setOpenGroups((prev) => ({
                            ...prev,
                            [item.title]: true,
                          }))
                        }
                      }}
                    >
                      {item.icon && <item.icon />}
                      <span>{item.title}</span>
                      <ChevronRight className="ml-auto transition-transform duration-200 group-data-[state=open]/collapsible:rotate-90" />
                    </SidebarMenuButton>
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <SidebarMenuSub>
                      {item.items!.map((subItem) => (
                        <SidebarMenuSubItem key={subItem.title}>
                          <SidebarMenuSubButton
                            asChild
                            isActive={currentPath === subItem.url}
                          >
                            <RouterLink to={subItem.url}>
                              <span>{subItem.title}</span>
                            </RouterLink>
                          </SidebarMenuSubButton>
                        </SidebarMenuSubItem>
                      ))}
                    </SidebarMenuSub>
                  </CollapsibleContent>
                </SidebarMenuItem>
              </Collapsible>
            )
          }

          return (
            <SidebarMenuItem key={item.title}>
              <SidebarMenuButton
                asChild
                tooltip={item.title}
                isActive={currentPath === item.url}
              >
                <RouterLink to={item.url}>
                  {item.icon && <item.icon />}
                  <span>{item.title}</span>
                </RouterLink>
              </SidebarMenuButton>
            </SidebarMenuItem>
          )
        })}
      </SidebarMenu>
    </SidebarGroup>
  )
}

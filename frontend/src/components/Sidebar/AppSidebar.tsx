import { useQuery } from "@tanstack/react-query"

import {
  FeaturesService,
  type FeatureNodePublic,
} from "@/client"

import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { featureAllowsAccess, getFeatureIcon } from "@/lib/features"
import { type NavGroupItem, NavMain } from "./NavMain"
import { NavProjects } from "./NavProjects"
import { User } from "./User"

export function AppSidebar() {
  const { user: currentUser, hasPermission } = useAuth()
  const { data: featureTree = [] } = useQuery<FeatureNodePublic[]>({
    queryKey: ["features", "tree"],
    queryFn: () => FeaturesService.getFeatureTree(),
  })

  const visibleTree = featureTree.filter((feature) =>
    featureAllowsAccess(feature, hasPermission),
  )

  const navMain: NavGroupItem[] = visibleTree
    .filter((feature) => feature.nav_location === "main" || feature.is_group)
    .flatMap((feature) => {
      const mainChildren = (feature.children || []).filter(
        (child) => child.nav_location === "main" && child.path,
      )

      if (feature.is_group && mainChildren.length > 0) {
        return [
          {
            title: feature.title,
            url: "#",
            icon: getFeatureIcon(feature.icon),
            defaultOpen: true,
            items: mainChildren.map((child) => ({
              title: child.title,
              url: child.path!,
            })),
          },
        ]
      }

      if (!feature.is_group && feature.nav_location === "main" && feature.path) {
        return [
          {
            title: feature.title,
            url: feature.path,
            icon: getFeatureIcon(feature.icon),
          },
        ]
      }

      return []
    })

  const projects = visibleTree.flatMap((feature) => {
    if (feature.nav_location === "project" && feature.path) {
      const icon = getFeatureIcon(feature.icon)
      return icon
        ? [{ name: feature.title, url: feature.path, icon }]
        : []
    }

    return (feature.children || []).flatMap((child) => {
      if (child.nav_location !== "project" || !child.path) {
        return []
      }
      const icon = getFeatureIcon(child.icon)
      return icon ? [{ name: child.title, url: child.path, icon }] : []
    })
  })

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

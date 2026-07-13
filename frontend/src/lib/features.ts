import type { LucideIcon } from "lucide-react"
import {
  KeyRound,
  LayoutDashboard,
  Settings,
  Shield,
  UserCog,
} from "lucide-react"

import type { FeatureNodePublic } from "@/client"

const iconMap: Record<string, LucideIcon> = {
  LayoutDashboard,
  KeyRound,
  Settings,
  Shield,
  UserCog,
}

export function getFeatureIcon(
  iconName?: string | null,
): LucideIcon | undefined {
  if (!iconName) {
    return undefined
  }
  return iconMap[iconName]
}

export function collectPermissionKeys(feature: FeatureNodePublic): string[] {
  const keys = new Set<string>()

  if (feature.permission_key) {
    keys.add(feature.permission_key)
  }

  for (const child of feature.children || []) {
    for (const key of collectPermissionKeys(child)) {
      keys.add(key)
    }
  }

  return Array.from(keys)
}

export function filterFeatureTree(
  features: FeatureNodePublic[],
  predicate: (feature: FeatureNodePublic) => boolean,
): FeatureNodePublic[] {
  const result: FeatureNodePublic[] = []

  for (const feature of features) {
    const children = filterFeatureTree(feature.children || [], predicate)
    const includeSelf = predicate(feature)

    if (!includeSelf && children.length === 0) {
      continue
    }

    result.push({
      ...feature,
      children,
    })
  }

  return result
}

export function featureAllowsAccess(
  feature: FeatureNodePublic,
  hasPermission: (key: string) => boolean,
): boolean {
  if (feature.is_group) {
    return (feature.children || []).some((child) =>
      featureAllowsAccess(child, hasPermission),
    )
  }

  if (!feature.permission_key) {
    return !!feature.visible
  }

  return !!feature.visible && hasPermission(feature.permission_key)
}

export function getDefaultRouteFromProfile(defaultRoute?: string | null): string {
  return defaultRoute && defaultRoute !== "/login" ? defaultRoute : "/"
}

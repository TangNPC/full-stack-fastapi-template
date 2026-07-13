import { redirect } from "@tanstack/react-router"

import { ApiError, type AuthGetProfileResponse, AuthService } from "@/client"
import { getDefaultRouteFromProfile } from "./features"

type PermissionKey = keyof NonNullable<AuthGetProfileResponse["permissions"]>

const AUTH_REDIRECT_MESSAGE_KEY = "auth_redirect_message"
const AUTH_REDIRECT_IN_PROGRESS_KEY = "auth_redirect_in_progress"

const permissionRoutes: Array<{
  key: PermissionKey
  to: string
}> = [
  { key: "dashboard", to: "/" },
  { key: "account", to: "/settings" },
  { key: "api_tokens", to: "/api-tokens" },
  { key: "user_management", to: "/admin" },
  { key: "role_management", to: "/roles" },
  { key: "settings", to: "/system-settings" },
]

export function getFallbackRoute(profile: AuthGetProfileResponse) {
  if (profile.default_route) {
    return getDefaultRouteFromProfile(profile.default_route)
  }

  for (const route of permissionRoutes) {
    if (profile.permissions?.[route.key] === true) {
      return route.to
    }
  }
  return "/login"
}

export async function requirePermission(permission: PermissionKey) {
  let profile: AuthGetProfileResponse

  try {
    profile = await AuthService.getProfile()
  } catch (error) {
    if (error instanceof ApiError && [401, 403].includes(error.status)) {
      const hasAccessToken = localStorage.getItem("access_token") !== null
      localStorage.removeItem("access_token")
      if (hasAccessToken) {
        sessionStorage.setItem(
          AUTH_REDIRECT_MESSAGE_KEY,
          "登录已失效，请重新登录。",
        )
        sessionStorage.setItem(AUTH_REDIRECT_IN_PROGRESS_KEY, "true")
      }
    }
    throw redirect({ to: "/login" })
  }

  if (!profile.permissions?.[permission]) {
    throw redirect({ to: getFallbackRoute(profile) })
  }
}

import { OpenAPI } from "@/client"

export type ScreenshotSettings = {
  jpeg_quality: number
  updated_at?: string | null
}

async function requestSystemSettings<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const apiBase = OpenAPI.BASE || window.location.origin
  const token = localStorage.getItem("access_token") || ""
  const url = new URL(path, apiBase)
  const response = await fetch(url.toString(), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers || {}),
    },
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || `Request failed with status ${response.status}`)
  }

  return (await response.json()) as T
}

export function getScreenshotSettings() {
  return requestSystemSettings<ScreenshotSettings>(
    "/api/v1/system-settings/screenshot",
  )
}

export function updateScreenshotSettings(jpegQuality: number) {
  return requestSystemSettings<ScreenshotSettings>(
    "/api/v1/system-settings/screenshot",
    {
      method: "PATCH",
      body: JSON.stringify({ jpeg_quality: jpegQuality }),
    },
  )
}

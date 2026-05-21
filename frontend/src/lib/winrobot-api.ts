/**
 * Winrobot API client — manual fetch-based module for Winrobot proxy endpoints.
 * These endpoints are NOT in the auto-generated OpenAPI SDK.
 */

const API_BASE = import.meta.env.VITE_API_URL || ""

function getToken(): string | null {
  return localStorage.getItem("access_token")
}

async function fetchApi<T>(url: string, options?: RequestInit): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  }
  if (options?.headers) {
    const optsHeaders = options.headers as Record<string, string>
    for (const key of Object.keys(optsHeaders)) {
      headers[key] = optsHeaders[key]
    }
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${url}`, { ...options, headers })
  if (!res.ok) {
    const text = await res.text()
    let msg = text
    try {
      const parsed = JSON.parse(text)
      msg = parsed.detail || parsed.message || parsed.msg || text
    } catch {
      // not json
    }
    throw new Error(msg)
  }
  return res.json()
}

export interface WinrobotApp {
  app_id: string
  version_id?: string
  name: string
  description?: string
  icon?: string
  authority?: string
  version_status?: string
  uia_type?: string
  developer_count?: number
  develop_version?: string
  current_version?: string
  app_status?: string
  develop_time?: string
  update_time?: string
  lock?: boolean
}

export interface WinrobotAppsResponse {
  results: WinrobotApp[]
  count: number
}

export const winrobotApi = {
  /** 获取我的应用列表 */
  getApps: (ydAccountId: number, page = 1, size = 30, name = "") => {
    const params = new URLSearchParams({
      yd_account_id: String(ydAccountId),
      page: String(page),
      size: String(size),
    })
    if (name) params.set("name", name)
    return fetchApi<WinrobotAppsResponse>(`/api/v1/winrobot/apps?${params}`)
  },

  /** 获取已获应用列表 */
  getSharedApps: (ydAccountId: number, page = 1, size = 30, name = "") => {
    const params = new URLSearchParams({
      yd_account_id: String(ydAccountId),
      page: String(page),
      size: String(size),
    })
    if (name) params.set("name", name)
    return fetchApi<WinrobotAppsResponse>(`/api/v1/winrobot/shared-apps?${params}`)
  },

  /** 获取回收站应用列表 */
  getRecycleApps: (ydAccountId: number, page = 1, size = 30, name = "") => {
    const params = new URLSearchParams({
      yd_account_id: String(ydAccountId),
      page: String(page),
      size: String(size),
    })
    if (name) params.set("name", name)
    return fetchApi<WinrobotAppsResponse>(`/api/v1/winrobot/recycle-apps?${params}`)
  },

  /** 使用客户端 token 获取应用列表（用于远程下发时搜索应用） */
  getAppsWithToken: (token: string, page = 1, size = 50, name = "") =>
    fetchApi<WinrobotAppsResponse>("/api/v1/winrobot/apps-with-token", {
      method: "POST",
      body: JSON.stringify({ token, page, size, name }),
    }),

  /** 迁移应用到目标账号 */
  migrateApp: (data: {
    source_yd_account_id: number
    target_yd_account_id: number
    app_id: string
    app_name: string
  }) =>
    fetchApi<{ app_id: string; app_name: string }>("/api/v1/winrobot/migrate", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  /** 导入分享应用 */
  importShareApp: (data: {
    yd_account_id: number
    share_url: string
    password?: string
    app_name?: string
  }) =>
    fetchApi<{ app_id: string; app_name: string }>("/api/v1/winrobot/import-share", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  /** 上传本地应用包 */
  uploadApp: async (data: { file: File; yd_account_id: number; app_name?: string }) => {
    const token = getToken()
    const formData = new FormData()
    formData.append("file", data.file)
    formData.append("yd_account_id", String(data.yd_account_id))
    if (data.app_name) formData.append("app_name", data.app_name)

    const res = await fetch(`${API_BASE}/api/v1/winrobot/upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    })
    if (!res.ok) {
      const text = await res.text()
      let msg = text
      try {
        const parsed = JSON.parse(text)
        msg = parsed.detail || parsed.message || text
      } catch {
        // not json
      }
      throw new Error(msg)
    }
    return res.json() as Promise<{ app_id: string; app_name: string }>
  },
}

export interface ClientExecution {
  id: number
  client_id: string
  client_name: string
  app_id: string
  app_name: string
  params: Record<string, unknown>
  status: string
  started_at: string | null
  finished_at: string | null
  duration: number | null
  result_message: string | null
  extra_info?: string | null
  created_at: string | null
}

export interface ClientExecutionLog {
  id: number
  execution_id: number
  message: string
  created_at: string | null
}

export const executionApi = {
  list: (clientId?: string, skip = 0, limit = 50) => {
    const params = new URLSearchParams({ skip: String(skip), limit: String(limit) })
    if (clientId) params.set("clientId", clientId)
    return fetchApi<ClientExecution[]>(`/v1/remote/executions?${params}`)
  },

  getLogs: (executionId: number) =>
    fetchApi<ClientExecutionLog[]>(`/v1/remote/executions/${executionId}/logs`),

  remove: (executionId: number) =>
    fetchApi<{ success: boolean }>(`/v1/remote/executions/${executionId}`, {
      method: "DELETE",
    }),
}

import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"
import { createRouter, RouterProvider } from "@tanstack/react-router"
import { lazy, StrictMode, Suspense } from "react"
import ReactDOM from "react-dom/client"
import { ApiError, OpenAPI } from "./client"
import { ThemeProvider } from "./components/theme-provider"
import { Toaster } from "./components/ui/sonner"
import "./index.css"
import { routeTree } from "./routeTree.gen"

const AUTH_REDIRECT_MESSAGE_KEY = "auth_redirect_message"
const AUTH_REDIRECT_IN_PROGRESS_KEY = "auth_redirect_in_progress"

const apiBase = import.meta.env.VITE_API_URL?.trim() || window.location.origin

OpenAPI.BASE = apiBase
OpenAPI.TOKEN = async () => {
  return localStorage.getItem("access_token") || ""
}

if (import.meta.env.DEV) {
  if (
    apiBase &&
      !apiBase.includes("localhost") &&
      !apiBase.includes("127.0.0.1") &&
      !apiBase.includes("backend:8000")
  ) {
    console.warn(
      `[template] Development frontend is pointing to a non-local API: ${apiBase}. ` +
        "If this is unintentional, copy .env.local.example to .env and restart the frontend.",
    )
  }
}

const handleApiError = (error: Error) => {
  if (error instanceof ApiError && [401, 403].includes(error.status)) {
    const hasAccessToken = localStorage.getItem("access_token") !== null
    localStorage.removeItem("access_token")
    if (
      hasAccessToken &&
      sessionStorage.getItem(AUTH_REDIRECT_IN_PROGRESS_KEY) !== "true"
    ) {
      sessionStorage.setItem(AUTH_REDIRECT_IN_PROGRESS_KEY, "true")
      sessionStorage.setItem(
        AUTH_REDIRECT_MESSAGE_KEY,
        "登录已失效，请重新登录。",
      )
      window.location.href = "/login"
    }
  }
}

const shouldRetryQuery = (failureCount: number, error: Error) => {
  if (error instanceof ApiError && [401, 403].includes(error.status)) {
    return false
  }
  return failureCount < 3
}

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: handleApiError,
  }),
  mutationCache: new MutationCache({
    onError: handleApiError,
  }),
  defaultOptions: {
    queries: {
      retry: shouldRetryQuery,
    },
  },
})

const router = createRouter({ routeTree })
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}

const showDevtools = import.meta.env.DEV
const TanStackRouterDevtools = lazy(async () => {
  try {
    const mod = await import("@tanstack/react-router-devtools")
    return { default: mod.TanStackRouterDevtools }
  } catch (error) {
    console.warn("[template] Failed to load TanStack Router Devtools", error)
    return { default: () => null }
  }
})
const ReactQueryDevtools = lazy(async () => {
  try {
    const mod = await import("@tanstack/react-query-devtools")
    return { default: mod.ReactQueryDevtools }
  } catch (error) {
    console.warn("[template] Failed to load React Query Devtools", error)
    return { default: () => null }
  }
})

function Devtools() {
  if (!showDevtools) {
    return null
  }

  return (
    <Suspense fallback={null}>
      <TanStackRouterDevtools router={router} position="bottom-right" />
      <ReactQueryDevtools initialIsOpen={false} />
    </Suspense>
  )
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider defaultTheme="dark" storageKey="vite-ui-theme">
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
        <Devtools />
        <Toaster richColors closeButton />
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)

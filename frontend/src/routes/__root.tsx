import { createRootRoute, HeadContent, Outlet } from "@tanstack/react-router"
import { lazy, Suspense } from "react"
import ErrorComponent from "@/components/Common/ErrorComponent"
import NotFound from "@/components/Common/NotFound"

const showDevtools = import.meta.env.DEV
const TanStackRouterDevtools = lazy(async () => {
  const mod = await import("@tanstack/react-router-devtools")
  return { default: mod.TanStackRouterDevtools }
})
const ReactQueryDevtools = lazy(async () => {
  const mod = await import("@tanstack/react-query-devtools")
  return { default: mod.ReactQueryDevtools }
})

export const Route = createRootRoute({
  component: () => (
    <>
      <HeadContent />
      <Outlet />
      {showDevtools ? (
        <Suspense fallback={null}>
          <TanStackRouterDevtools position="bottom-right" />
          <ReactQueryDevtools initialIsOpen={false} />
        </Suspense>
      ) : null}
    </>
  ),
  notFoundComponent: () => <NotFound />,
  errorComponent: () => <ErrorComponent />,
})

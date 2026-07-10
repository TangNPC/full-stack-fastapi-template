import { zodResolver } from "@hookform/resolvers/zod"
import {
  createFileRoute,
  Link as RouterLink,
  redirect,
} from "@tanstack/react-router"
import { useEffect } from "react"
import { useForm } from "react-hook-form"
import { toast } from "sonner"
import { z } from "zod"
import { ApiError, AuthService, type LoginIn } from "@/client"
import { AuthLayout } from "@/components/Common/AuthLayout"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"
import { PasswordInput } from "@/components/ui/password-input"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"
import { getDefaultRouteFromProfile } from "@/lib/features"
import { getFallbackRoute } from "@/lib/route-permissions"

const AUTH_REDIRECT_MESSAGE_KEY = "auth_redirect_message"
const AUTH_REDIRECT_IN_PROGRESS_KEY = "auth_redirect_in_progress"

const formSchema = z.object({
  username: z.string().min(1, { message: "Username is required" }),
  password: z
    .string()
    .min(1, { message: "Password is required" })
    .min(8, { message: "Password must be at least 8 characters" }),
}) satisfies z.ZodType<LoginIn>

type FormData = z.infer<typeof formSchema>

export const Route = createFileRoute("/login")({
  component: Login,
  beforeLoad: async () => {
    if (isLoggedIn()) {
      try {
        const profile = await AuthService.getProfile()
        throw redirect({
          to: getDefaultRouteFromProfile(getFallbackRoute(profile)),
        })
      } catch (error) {
        if (error instanceof ApiError && [401, 403].includes(error.status)) {
          localStorage.removeItem("access_token")
          sessionStorage.removeItem(AUTH_REDIRECT_IN_PROGRESS_KEY)
        } else if (
          error &&
          typeof error === "object" &&
          "to" in error
        ) {
          throw error
        }
      }
    }
  },
  head: () => ({
    meta: [
      {
        title: "登录 - Project Template",
      },
    ],
  }),
})

function Login() {
  const { loginMutation } = useAuth()
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      username: "",
      password: "",
    },
  })

  useEffect(() => {
    const message = sessionStorage.getItem(AUTH_REDIRECT_MESSAGE_KEY)
    if (!message) return

    toast.error("登录状态失效", {
      description: message,
    })
    sessionStorage.removeItem(AUTH_REDIRECT_MESSAGE_KEY)
    sessionStorage.removeItem(AUTH_REDIRECT_IN_PROGRESS_KEY)
  }, [])

  const onSubmit = (data: FormData) => {
    if (loginMutation.isPending) return
    loginMutation.mutate(data)
  }

  return (
    <AuthLayout>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-6"
        >
          <div className="flex flex-col items-center gap-2 text-center">
            <h1 className="text-2xl font-bold">登录 Project Template</h1>
          </div>

          <div className="grid gap-4">
            <FormField
              control={form.control}
              name="username"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>用户名</FormLabel>
                  <FormControl>
                    <Input
                      data-testid="username-input"
                      placeholder="输入用户名"
                      type="text"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage className="text-xs" />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="password"
              render={({ field }) => (
                <FormItem>
                  <div className="flex items-center">
                    <FormLabel>密码</FormLabel>
                    <RouterLink
                      to="/recover-password"
                      className="ml-auto text-sm underline-offset-4 hover:underline"
                    >
                      忘记密码？
                    </RouterLink>
                  </div>
                  <FormControl>
                    <PasswordInput
                      data-testid="password-input"
                      placeholder="输入密码"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage className="text-xs" />
                </FormItem>
              )}
            />

            <LoadingButton type="submit" loading={loginMutation.isPending}>
              登录
            </LoadingButton>
          </div>

          <div className="text-center text-sm">
            还没有账号？{" "}
            <RouterLink to="/signup" className="underline underline-offset-4">
              创建账号
            </RouterLink>
          </div>
        </form>
      </Form>
    </AuthLayout>
  )
}

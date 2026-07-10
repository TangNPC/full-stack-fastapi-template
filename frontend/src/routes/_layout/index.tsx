import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import {
  Activity,
  KeyRound,
  Settings2,
  ShieldCheck,
  Users,
} from "lucide-react"
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts"

import { DashboardService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import { Skeleton } from "@/components/ui/skeleton"
import useAuth from "@/hooks/useAuth"
import { requirePermission } from "@/lib/route-permissions"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  beforeLoad: async () => {
    await requirePermission("dashboard")
  },
  head: () => ({
    meta: [
      {
        title: "首页 - Project Template",
      },
    ],
  }),
})

const chartConfig = {
  logins: {
    label: "登录次数",
    color: "var(--chart-2)",
  },
} satisfies ChartConfig

function Dashboard() {
  const { user: currentUser, hasPermission } = useAuth()
  const { data, isLoading } = useQuery({
    queryKey: ["dashboard"],
    queryFn: DashboardService.getDashboard,
  })

  const trendData = (data?.daily_stats ?? []).map((item) => ({
    date: formatShortDate(item.date),
    logins: item.logins ?? 0,
  }))

  const stats = [
    {
      title: "用户总数",
      value: data?.users_count ?? 0,
      description: "当前已创建用户",
      icon: Users,
    },
    {
      title: "活跃用户",
      value: data?.active_users ?? 0,
      description: "处于启用状态的用户",
      icon: ShieldCheck,
    },
    {
      title: "角色数量",
      value: data?.roles_count ?? 0,
      description: "可用于权限分配",
      icon: KeyRound,
    },
    {
      title: "今日登录",
      value: data?.today_logins ?? 0,
      description: "今天的登录记录数",
      icon: Activity,
    },
  ]

  const quickLinks = [
    hasPermission("user_management") && { title: "用户管理", to: "/admin" },
    hasPermission("role_management") && { title: "角色管理", to: "/roles" },
    hasPermission("settings") && { title: "系统设置", to: "/system-settings" },
    hasPermission("account") && { title: "账户设置", to: "/settings" },
  ].filter(Boolean) as Array<{ title: string; to: string }>

  return (
    <div className="app-page">
      <div className="app-page-header">
        <h1 className="app-page-title">首页概览</h1>
        <p className="app-page-description">
          你好，{currentUser?.username || currentUser?.email}
          。这里展示模板项目当前最基础的系统状态。
        </p>
      </div>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {stats.map((item) => (
          <Card key={item.title} className="gap-4">
            <CardHeader className="flex flex-row items-start justify-between space-y-0">
              <div className="space-y-1">
                <CardDescription>{item.title}</CardDescription>
                {isLoading ? (
                  <Skeleton className="h-9 w-20" />
                ) : (
                  <CardTitle className="text-3xl">{item.value}</CardTitle>
                )}
              </div>
              <div className="rounded-md border bg-muted p-2 text-muted-foreground">
                <item.icon className="size-4" />
              </div>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                {item.description}
              </p>
            </CardContent>
          </Card>
        ))}
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.25fr_1fr]">
        <Card className="gap-4">
          <CardHeader>
            <CardTitle>最近 7 天登录趋势</CardTitle>
            <CardDescription>用于快速确认系统是否在持续被使用。</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="min-w-0 rounded-lg border bg-card p-4">
              <ChartContainer
                config={chartConfig}
                className="aspect-auto h-72 min-h-72 w-full min-w-0"
              >
                <AreaChart
                  accessibilityLayer
                  data={trendData}
                  margin={{ left: 0, right: 12, top: 10, bottom: 0 }}
                >
                  <CartesianGrid vertical={false} strokeDasharray="4 4" />
                  <XAxis
                    dataKey="date"
                    tickLine={false}
                    axisLine={false}
                    tickMargin={10}
                  />
                  <YAxis
                    width={36}
                    tickLine={false}
                    axisLine={false}
                    tickMargin={8}
                    allowDecimals={false}
                  />
                  <ChartTooltip
                    cursor={false}
                    content={<ChartTooltipContent indicator="line" />}
                  />
                  <defs>
                    <linearGradient id="fill-logins" x1="0" y1="0" x2="0" y2="1">
                      <stop
                        offset="5%"
                        stopColor="var(--color-logins)"
                        stopOpacity={0.24}
                      />
                      <stop
                        offset="95%"
                        stopColor="var(--color-logins)"
                        stopOpacity={0.02}
                      />
                    </linearGradient>
                  </defs>
                  <Area
                    dataKey="logins"
                    type="monotone"
                    fill="url(#fill-logins)"
                    stroke="var(--color-logins)"
                    strokeWidth={2}
                    dot={false}
                    activeDot={{ r: 4 }}
                  />
                </AreaChart>
              </ChartContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="gap-4">
          <CardHeader>
            <CardTitle>模板导航</CardTitle>
            <CardDescription>
              保留认证、权限、系统设置这些最常用的基础能力。
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <CompactStat
                icon={Users}
                label="登录记录"
                value={data?.login_records_count ?? 0}
              />
              <CompactStat
                icon={Settings2}
                label="系统设置项"
                value={data?.system_settings_count ?? 0}
              />
            </div>

            {quickLinks.length > 0 && (
              <div className="grid gap-3 sm:grid-cols-2">
                {quickLinks.map((item) => (
                  <Button
                    key={item.to}
                    asChild
                    variant="outline"
                    className="justify-start"
                  >
                    <Link to={item.to}>{item.title}</Link>
                  </Button>
                ))}
              </div>
            )}

            <div className="rounded-lg border border-dashed bg-muted p-4">
              <div className="mb-2 flex items-center gap-2 font-medium">
                <ShieldCheck className="size-4 text-primary" />
                模板已去业务化
              </div>
              <p className="text-sm leading-6 text-muted-foreground">
                这个首页现在只依赖通用的用户、角色、登录记录和系统设置数据，适合继续二次开发。
              </p>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  )
}

function formatShortDate(date: string) {
  const current = new Date(date)
  if (Number.isNaN(current.getTime())) return date
  return `${current.getMonth() + 1}/${current.getDate()}`
}

function CompactStat({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof Activity
  label: string
  value: string | number
}) {
  return (
    <div className="rounded-lg border bg-card p-3">
      <div className="mb-3 inline-flex rounded-md border bg-muted p-2 text-muted-foreground">
        <Icon className="size-4" />
      </div>
      <div className="text-2xl font-semibold tracking-tight">{value}</div>
      <div className="mt-1 text-sm text-muted-foreground">{label}</div>
    </div>
  )
}

import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import {
  Activity,
  Bot,
  CheckCircle2,
  KeyRound,
  Package,
  ShieldCheck,
  XCircle,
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
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import { Skeleton } from "@/components/ui/skeleton"
import useAuth from "@/hooks/useAuth"
import { requirePermission } from "@/lib/route-permissions"
import { cn } from "@/lib/utils"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  beforeLoad: async () => {
    await requirePermission("dashboard")
  },
  head: () => ({
    meta: [
      {
        title: "首页 - XbotProject",
      },
    ],
  }),
})

function Dashboard() {
  const { user: currentUser, hasPermission } = useAuth()
  const { data, isLoading } = useQuery({
    queryKey: ["dashboard"],
    queryFn: DashboardService.getDashboard,
  })
  const todayExecutions = data?.today_executions ?? 0
  const todaySuccess = data?.today_success ?? 0
  const todayFailed = data?.today_failed ?? 0
  const successRate =
    todayExecutions > 0 ? Math.round((todaySuccess / todayExecutions) * 100) : 0
  const tokenTotal = Math.max(
    (data?.active_tokens ?? 0) + (data?.inactive_tokens ?? 0),
    1,
  )
  const dailyStats = data?.daily_stats ?? []
  const boundTokenRate =
    (data?.active_tokens ?? 0) > 0
      ? Math.round(
          ((data?.bound_tokens ?? 0) / (data?.active_tokens ?? 0)) * 100,
        )
      : 0
  const trendData = dailyStats.map((item) => ({
    date: formatShortDate(item.date),
    total: item.executions ?? 0,
    success: item.success ?? 0,
    failed: item.failed ?? 0,
  }))

  const stats = [
    {
      title: "应用",
      value: data?.apps_count ?? 0,
      description: "已接入应用数",
      icon: Package,
    },
    {
      title: "今日执行",
      value: todayExecutions,
      description: "执行总量",
      icon: Activity,
    },
    {
      title: "成功",
      value: todaySuccess,
      description: `成功率 ${successRate}%`,
      icon: CheckCircle2,
    },
    {
      title: "失败",
      value: todayFailed,
      description: todayFailed > 0 ? "建议优先排查" : "暂无失败",
      icon: XCircle,
    },
  ]
  const quickLinks = [
    hasPermission("yd_accounts") && { title: "账号管理", to: "/yd-accounts" },
    hasPermission("apps") && { title: "应用管理", to: "/apps" },
    hasPermission("remote") && { title: "终端管理", to: "/remote" },
    hasPermission("work_queue") && { title: "工作队列", to: "/work-queue" },
  ].filter(Boolean) as Array<{ title: string; to: string }>

  return (
    <div className="xbot-page">
      <div className="xbot-page-header">
        <h1 className="xbot-page-title">首页概览</h1>
        <p className="xbot-page-description">
          你好，{currentUser?.username || currentUser?.email}
          。这里汇总今日执行、终端接入和常用入口。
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
            <CardTitle>运行态势</CardTitle>
            <CardDescription>
              最近 7 天执行趋势和当前终端接入情况。
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="space-y-1">
              <div className="font-medium">最近 7 天执行趋势</div>
              <p className="text-sm text-muted-foreground">
                鼠标悬停可查看每日总执行、成功和失败数量。
              </p>
            </div>
            <ExecutionTrendChart data={trendData} />

            <div className="grid gap-4 md:grid-cols-[1.1fr_0.9fr]">
              <div className="space-y-4">
                <div className="space-y-1">
                  <div className="font-medium">终端与令牌状态</div>
                  <p className="text-sm text-muted-foreground">
                    快速看令牌可用性和接入健康度。
                  </p>
                </div>
                <ProgressStrip
                  segments={[
                    {
                      label: "启用",
                      value: data?.active_tokens ?? 0,
                      total: tokenTotal,
                      color: "bg-primary",
                    },
                    {
                      label: "停用",
                      value: data?.inactive_tokens ?? 0,
                      total: tokenTotal,
                      color: "bg-muted-foreground",
                    },
                  ]}
                />
              </div>

              <div className="rounded-lg border bg-muted p-4">
                <div className="mb-2 flex items-center justify-between">
                  <div className="text-sm font-medium">活跃 token 绑定率</div>
                  <div className="text-sm text-muted-foreground">
                    {boundTokenRate}%
                  </div>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-primary transition-all"
                    style={{ width: `${boundTokenRate}%` }}
                  />
                </div>
                <p className="mt-3 text-sm text-muted-foreground">
                  已绑定 {data?.bound_tokens ?? 0} 个，在线终端{" "}
                  {data?.online_terminals ?? 0} 台。
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="gap-4">
          <CardHeader>
            <CardTitle>终端与入口</CardTitle>
            <CardDescription>
              保留最常看的状态和常用入口，不再堆太多说明。
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <CompactStat
                icon={Bot}
                label="在线终端"
                value={data?.online_terminals ?? 0}
              />
              <CompactStat
                icon={KeyRound}
                label="启用令牌"
                value={data?.active_tokens ?? 0}
              />
              <CompactStat
                icon={XCircle}
                label="停用令牌"
                value={data?.inactive_tokens ?? 0}
              />
              <CompactStat
                icon={ShieldCheck}
                label="已绑定机器"
                value={data?.bound_tokens ?? 0}
              />
            </div>

            <div className="rounded-lg border bg-muted p-4">
              <div className="mb-2 flex items-center justify-between text-sm">
                <span className="font-medium">活跃 token 绑定率</span>
                <span className="text-muted-foreground">{boundTokenRate}%</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary transition-all"
                  style={{ width: `${boundTokenRate}%` }}
                />
              </div>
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

            {(data?.apps_count ?? 0) === 0 && (
              <div className="rounded-lg border border-dashed bg-muted p-4">
                <div className="mb-2 flex items-center gap-2 font-medium">
                  <ShieldCheck className="size-4 text-primary" />
                  系统还是空白状态
                </div>
                <p className="mb-4 text-sm leading-6 text-muted-foreground">
                  当前还没有应用数据，建议先配置影刀账号并导入首批应用，首页的统计才会逐步有意义。
                </p>
                <Button asChild size="sm">
                  <Link to="/yd-accounts">先去配置账号</Link>
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </section>
    </div>
  )
}

const executionTrendConfig = {
  total: {
    label: "总执行",
    color: "var(--chart-2)",
  },
  success: {
    label: "成功",
    color: "oklch(0.696 0.17 162.48)",
  },
  failed: {
    label: "失败",
    color: "var(--destructive)",
  },
} satisfies ChartConfig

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

function ExecutionTrendChart({
  data,
}: {
  data: Array<{
    date: string
    total: number
    success: number
    failed: number
  }>
}) {
  return (
    <div className="min-w-0 rounded-lg border bg-card p-4">
      <ChartContainer
        config={executionTrendConfig}
        className="aspect-auto h-72 min-h-72 w-full min-w-0"
      >
        <AreaChart
          accessibilityLayer
          data={data}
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
            <linearGradient id="fill-total" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="5%"
                stopColor="var(--color-total)"
                stopOpacity={0.24}
              />
              <stop
                offset="95%"
                stopColor="var(--color-total)"
                stopOpacity={0.02}
              />
            </linearGradient>
            <linearGradient id="fill-success" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="5%"
                stopColor="var(--color-success)"
                stopOpacity={0.18}
              />
              <stop
                offset="95%"
                stopColor="var(--color-success)"
                stopOpacity={0.01}
              />
            </linearGradient>
            <linearGradient id="fill-failed" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="5%"
                stopColor="var(--color-failed)"
                stopOpacity={0.14}
              />
              <stop
                offset="95%"
                stopColor="var(--color-failed)"
                stopOpacity={0.01}
              />
            </linearGradient>
          </defs>
          <Area
            dataKey="total"
            type="monotone"
            fill="url(#fill-total)"
            stroke="var(--color-total)"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <Area
            dataKey="success"
            type="monotone"
            fill="url(#fill-success)"
            stroke="var(--color-success)"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <Area
            dataKey="failed"
            type="monotone"
            fill="url(#fill-failed)"
            stroke="var(--color-failed)"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <ChartLegend content={<ChartLegendContent />} />
        </AreaChart>
      </ChartContainer>
    </div>
  )
}

function ProgressStrip({
  segments,
}: {
  segments: Array<{
    label: string
    value: number
    total: number
    color: string
  }>
}) {
  return (
    <div className="space-y-4">
      <div className="flex h-3 overflow-hidden rounded-full bg-muted">
        {segments.map((segment) => {
          const width =
            segment.total > 0 ? (segment.value / segment.total) * 100 : 0
          return (
            <div
              key={segment.label}
              className={cn("h-full transition-all", segment.color)}
              style={{ width: `${width}%` }}
            />
          )
        })}
      </div>
      <div className="grid gap-3">
        {segments.map((segment) => (
          <div
            key={segment.label}
            className="flex items-center justify-between rounded-lg border bg-card px-4 py-3"
          >
            <div className="flex items-center gap-3">
              <span className={cn("size-2.5 rounded-full", segment.color)} />
              <span className="text-sm font-medium">{segment.label}</span>
            </div>
            <div className="text-sm text-muted-foreground">
              {segment.value} / {segment.total}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

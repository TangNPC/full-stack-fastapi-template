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

import { DashboardService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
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
  const tokenTotal = Math.max(
    (data?.active_tokens ?? 0) + (data?.inactive_tokens ?? 0),
    1,
  )
  const dailyStats = data?.daily_stats ?? []
  const maxDailyExecutions = Math.max(
    ...dailyStats.map((item) => item.executions ?? 0),
    1,
  )
  const boundTokenRate =
    (data?.active_tokens ?? 0) > 0
      ? Math.round(((data?.bound_tokens ?? 0) / (data?.active_tokens ?? 0)) * 100)
      : 0

  const stats = [
    {
      title: "已接入应用",
      value: data?.apps_count ?? 0,
      description: "当前系统中的应用总数",
      icon: Package,
    },
    {
      title: "今日执行",
      value: data?.today_executions ?? 0,
      description: "今天创建的执行记录",
      icon: Activity,
    },
    {
      title: "成功执行",
      value: data?.today_success ?? 0,
      description: "今日执行成功的任务数",
      icon: CheckCircle2,
    },
    {
      title: "失败执行",
      value: data?.today_failed ?? 0,
      description: "需要优先排查的问题任务",
      icon: XCircle,
    },
  ]

  const terminalStats = [
    {
      title: "在线终端",
      value: data?.online_terminals ?? 0,
      description: "当前保持连接的终端数",
      icon: Bot,
    },
    {
      title: "启用令牌",
      value: data?.active_tokens ?? 0,
      description: "可用于终端接入的 token",
      icon: KeyRound,
    },
    {
      title: "停用令牌",
      value: data?.inactive_tokens ?? 0,
      description: "已停用或暂不可用的 token",
      icon: XCircle,
    },
    {
      title: "已绑定机器",
      value: data?.bound_tokens ?? 0,
      description: "已经绑定终端机器的 token",
      icon: ShieldCheck,
    },
  ]

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          首页概览
        </h1>
        <p className="text-muted-foreground">
          你好，{currentUser?.username || currentUser?.email}。这里汇总今日执行、终端接入和常用入口。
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
              <div className="rounded-full border bg-muted/50 p-2 text-muted-foreground">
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

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {terminalStats.map((item) => (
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
              <div className="rounded-full border bg-muted/50 p-2 text-muted-foreground">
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
          <CardContent className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-4">
              <div className="space-y-1">
                <div className="font-medium">最近 7 天执行趋势</div>
                <p className="text-sm text-muted-foreground">
                  按天查看执行总量，并叠加成功/失败的结构。
                </p>
              </div>
              <TrendBars
                data={dailyStats.map((item) => ({
                  label: formatShortDate(item.date),
                  total: item.executions ?? 0,
                  success: item.success ?? 0,
                  failed: item.failed ?? 0,
                }))}
                maxValue={maxDailyExecutions}
              />
            </div>

            <div className="space-y-4">
              <div className="space-y-1">
                <div className="font-medium">终端与令牌状态</div>
                <p className="text-sm text-muted-foreground">
                  结合 token 可用性和机器绑定情况快速判断接入状态。
                </p>
              </div>
              <ProgressStrip
                segments={[
                  {
                    label: "启用",
                    value: data?.active_tokens ?? 0,
                    total: tokenTotal,
                    color: "bg-sky-500",
                  },
                  {
                    label: "停用",
                    value: data?.inactive_tokens ?? 0,
                    total: tokenTotal,
                    color: "bg-slate-400",
                  },
                ]}
              />
              <div className="rounded-xl border bg-muted/20 p-4">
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
                  已绑定 {data?.bound_tokens ?? 0} 个，在线终端 {data?.online_terminals ?? 0} 台。
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="gap-4">
          <CardHeader>
            <CardTitle>系统状态</CardTitle>
            <CardDescription>
              首页只保留当前最值得先看的两组信息。
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <DashboardInfoRow
              title="终端接入"
              description={`在线 ${data?.online_terminals ?? 0} 台，已绑定机器 ${data?.bound_tokens ?? 0} 个。`}
            />
            <DashboardInfoRow
              title="令牌可用性"
              description={`启用 ${data?.active_tokens ?? 0} 个，停用 ${data?.inactive_tokens ?? 0} 个。`}
            />
            <DashboardInfoRow
              title="权限与入口"
              description={
                hasPermission("user_management") ||
                hasPermission("role_management")
                  ? "你当前账号有系统管理权限，可以优先处理审批、用户和角色相关事项。"
                  : "当前账号以业务操作为主，首页更适合展示任务进度和常用入口。"
              }
            />
            {(data?.apps_count ?? 0) === 0 && (
              <div className="rounded-xl border border-dashed bg-muted/20 p-4">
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

function formatShortDate(date: string) {
  const current = new Date(date)
  if (Number.isNaN(current.getTime())) return date
  return `${current.getMonth() + 1}/${current.getDate()}`
}

function DashboardInfoRow({
  title,
  description,
}: {
  title: string
  description: string
}) {
  return (
    <div className="rounded-xl border bg-muted/20 p-4">
      <div className="mb-1 font-medium">{title}</div>
      <p className="text-sm leading-6 text-muted-foreground">
        {description}
      </p>
    </div>
  )
}

function TrendBars({
  data,
  maxValue,
}: {
  data: Array<{
    label: string
    total: number
    success: number
    failed: number
  }>
  maxValue: number
}) {
  return (
    <div className="space-y-4">
      <div className="grid h-48 grid-cols-7 items-end gap-3 rounded-xl border bg-muted/15 p-4">
        {data.map((item) => {
          const height = Math.max((item.total / maxValue) * 100, item.total > 0 ? 10 : 0)
          const successHeight =
            item.total > 0 ? Math.max((item.success / item.total) * 100, 0) : 0
          const failedHeight =
            item.total > 0 ? Math.max((item.failed / item.total) * 100, 0) : 0

          return (
            <div key={item.label} className="flex h-full flex-col items-center justify-end gap-2">
              <div className="text-xs text-muted-foreground">{item.total}</div>
              <div className="flex h-full w-full items-end justify-center">
                <div
                  className="flex w-full max-w-10 flex-col overflow-hidden rounded-t-md bg-slate-200"
                  style={{ height: `${height}%` }}
                >
                  <div
                    className="bg-rose-500/85"
                    style={{ height: `${failedHeight}%` }}
                  />
                  <div
                    className="bg-emerald-500"
                    style={{ height: `${successHeight}%` }}
                  />
                  <div className="flex-1 bg-sky-500/70" />
                </div>
              </div>
              <div className="text-xs text-muted-foreground">{item.label}</div>
            </div>
          )
        })}
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <LegendItem color="bg-emerald-500" label="成功" />
        <LegendItem color="bg-rose-500" label="失败" />
        <LegendItem color="bg-sky-500/70" label="其他/运行中" />
      </div>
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
          const width = segment.total > 0 ? (segment.value / segment.total) * 100 : 0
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
            className="flex items-center justify-between rounded-xl border bg-muted/20 px-4 py-3"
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

function LegendItem({ color, label }: { color: string; label: string }) {
  return (
    <div className="flex items-center gap-2 rounded-xl border bg-muted/20 px-4 py-3 text-sm">
      <span className={cn("size-2.5 rounded-full", color)} />
      <span>{label}</span>
    </div>
  )
}

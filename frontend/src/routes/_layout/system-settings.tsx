import { createFileRoute } from "@tanstack/react-router"

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { requirePermission } from "@/lib/route-permissions"

export const Route = createFileRoute("/_layout/system-settings")({
  component: SystemSettings,
  beforeLoad: async () => {
    await requirePermission("settings")
  },
  head: () => ({ meta: [{ title: "系统设置 - Project Template" }] }),
})

function SystemSettings() {
  return (
    <div className="app-page">
      <div className="app-page-header">
        <h1 className="app-page-title">系统设置</h1>
        <p className="app-page-description">模板级配置、环境说明与后续扩展入口</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>当前状态</CardTitle>
          <CardDescription>
            这里保留为通用模板设置页，不再放与具体业务无关的伪配置项。
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Badge>基础模板</Badge>
          <Badge variant="secondary">权限系统已接入数据库</Badge>
          <Badge variant="secondary">API 令牌已启用</Badge>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>扩展建议</CardTitle>
          <CardDescription>
            后续如果有真实需求，再把设置项放回这里，而不是预留无意义字段。
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm text-muted-foreground sm:grid-cols-2">
          <div className="rounded-lg border bg-muted/20 p-4">
            可放入：站点名称、Logo、默认语言、时区等全局配置
          </div>
          <div className="rounded-lg border bg-muted/20 p-4">
            可放入：Webhook、API Key 策略、令牌有效期策略等集成配置
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

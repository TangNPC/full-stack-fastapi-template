import { useMutation, useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { requirePermission } from "@/lib/route-permissions"
import {
  getScreenshotSettings,
  updateScreenshotSettings,
} from "@/lib/system-settings"

export const Route = createFileRoute("/_layout/system-settings")({
  component: SystemSettings,
  beforeLoad: async () => {
    await requirePermission("settings")
  },
  head: () => ({ meta: [{ title: "系统设置 - Project Template" }] }),
})

function SystemSettings() {
  const toast = useCustomToast()
  const [jpegQuality, setJpegQuality] = useState("96")

  const {
    data: screenshotSettings,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["system-settings", "screenshot"],
    queryFn: getScreenshotSettings,
  })

  useEffect(() => {
    if (screenshotSettings) {
      setJpegQuality(String(screenshotSettings.jpeg_quality))
    }
  }, [screenshotSettings])

  const saveMutation = useMutation({
    mutationFn: (quality: number) => updateScreenshotSettings(quality),
    onSuccess: async (data) => {
      setJpegQuality(String(data.jpeg_quality))
      toast.showSuccessToast?.("截图质量已保存")
      await refetch()
    },
    onError: (error) => {
      toast.showErrorToast(String(error))
    },
  })

  const handleSave = () => {
    const quality = Number(jpegQuality)
    if (!Number.isInteger(quality) || quality < 1 || quality > 100) {
      toast.showErrorToast("JPEG 质量必须是 1 到 100 的整数")
      return
    }
    saveMutation.mutate(quality)
  }

  return (
    <div className="app-page">
      <div className="app-page-header">
        <h1 className="app-page-title">系统设置</h1>
        <p className="app-page-description">系统配置与全局参数管理</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>图片质量</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:max-w-md">
          <div className="grid gap-2">
            <Label htmlFor="jpegQuality">JPEG 质量</Label>
            <Input
              id="jpegQuality"
              type="number"
              min={1}
              max={100}
              step={1}
              value={jpegQuality}
              onChange={(e) => setJpegQuality(e.target.value)}
              disabled={isLoading || saveMutation.isPending}
            />
            <p className="text-sm text-muted-foreground">
              用于控制服务器生成 JPEG 图片时的默认压缩质量。
              数值越高越清晰，也越占带宽和存储空间。
            </p>
            {screenshotSettings?.updated_at ? (
              <p className="text-xs text-muted-foreground">
                最近更新：
                {new Date(screenshotSettings.updated_at).toLocaleString(
                  "zh-CN",
                  { hour12: false },
                )}
              </p>
            ) : null}
          </div>
          <div className="flex items-center gap-3">
            <Button
              onClick={handleSave}
              disabled={isLoading || saveMutation.isPending}
            >
              {saveMutation.isPending ? "保存中..." : "保存设置"}
            </Button>
            <Button
              variant="outline"
              onClick={() => void refetch()}
              disabled={isLoading || saveMutation.isPending}
            >
              刷新
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>系统信息</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 text-sm md:grid-cols-2">
            <div>
              <span className="text-muted-foreground">版本</span>
              <p className="font-medium">1.0.0</p>
            </div>
            <div>
              <span className="text-muted-foreground">前端端口</span>
              <p className="font-medium">5173</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

import { createFileRoute } from "@tanstack/react-router"
import { ShieldCheck, UserRound, KeyRound } from "lucide-react"

import ChangePassword from "@/components/UserSettings/ChangePassword"
import DeleteAccount from "@/components/UserSettings/DeleteAccount"
import UserInformation from "@/components/UserSettings/UserInformation"
import { Card, CardContent } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useAuth from "@/hooks/useAuth"

const tabsConfig = [
  { value: "my-profile", title: "个人资料", component: UserInformation },
  { value: "password", title: "密码安全", component: ChangePassword },
  { value: "danger-zone", title: "危险操作", component: DeleteAccount },
]

export const Route = createFileRoute("/_layout/settings")({
  component: UserSettings,
  head: () => ({ meta: [{ title: "账户设置 - XbotProject" }] }),
})

function UserSettings() {
  const { user: currentUser } = useAuth()

  if (!currentUser) {
    return null
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">账户设置</h1>
        <p className="text-muted-foreground">
          管理个人资料、登录凭据与敏感账户操作
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardContent className="flex items-center gap-3 p-5">
            <div className="rounded-lg bg-primary/10 p-2 text-primary">
              <UserRound className="size-4" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">当前用户</p>
              <p className="font-medium">{currentUser.email}</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-3 p-5">
            <div className="rounded-lg bg-amber-500/10 p-2 text-amber-600">
              <ShieldCheck className="size-4" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">账户状态</p>
              <p className="font-medium">正常</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-3 p-5">
            <div className="rounded-lg bg-sky-500/10 p-2 text-sky-600">
              <KeyRound className="size-4" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">安全操作</p>
              <p className="font-medium">密码修改与账户删除</p>
            </div>
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="my-profile" className="space-y-4">
        <TabsList className="w-full justify-start">
          {tabsConfig.map((tab) => (
            <TabsTrigger key={tab.value} value={tab.value}>
              {tab.title}
            </TabsTrigger>
          ))}
        </TabsList>
        {tabsConfig.map((tab) => (
          <TabsContent key={tab.value} value={tab.value}>
            <Card>
              <CardContent className="p-6">
                <tab.component />
              </CardContent>
            </Card>
          </TabsContent>
        ))}
      </Tabs>
    </div>
  )
}

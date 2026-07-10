import { createFileRoute } from "@tanstack/react-router"

import ChangePassword from "@/components/UserSettings/ChangePassword"
import DeleteAccount from "@/components/UserSettings/DeleteAccount"
import UserInformation from "@/components/UserSettings/UserInformation"
import { Card, CardContent } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useAuth from "@/hooks/useAuth"
import { requirePermission } from "@/lib/route-permissions"

const tabsConfig = [
  { value: "profile", title: "个人资料", component: UserInformation },
  { value: "password", title: "密码安全", component: ChangePassword },
  { value: "danger", title: "危险操作", component: DeleteAccount },
] as const

export const Route = createFileRoute("/_layout/settings")({
  component: UserSettings,
  beforeLoad: async () => {
    await requirePermission("account")
  },
  head: () => ({
    meta: [{ title: "账户设置 - Project Template" }],
  }),
})

function UserSettings() {
  const { user: currentUser } = useAuth()

  if (!currentUser) {
    return null
  }

  return (
    <div className="app-page">
      <div className="app-page-header">
        <h1 className="app-page-title">账户设置</h1>
        <p className="app-page-description">
          管理当前账号的资料、密码和账户操作
        </p>
      </div>

      <Tabs defaultValue="profile">
        <TabsList>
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

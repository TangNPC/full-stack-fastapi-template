import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { AuthService, type AuthUpdateProfileData } from "@/client"
import { Button } from "@/components/ui/button"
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
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { cn } from "@/lib/utils"
import { handleError } from "@/utils"

const formSchema = z.object({
  first_name: z.string().max(30).optional(),
  last_name: z.string().max(30).optional(),
  email: z.string().email({ message: "邮箱格式不正确" }),
})

type FormData = z.infer<typeof formSchema>

const UserInformation = () => {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [editMode, setEditMode] = useState(false)
  const { user: currentUser } = useAuth()

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      first_name: currentUser?.first_name ?? "",
      last_name: currentUser?.last_name ?? "",
      email: currentUser?.email ?? "",
    },
  })

  const toggleEditMode = () => {
    setEditMode(!editMode)
  }

  const mutation = useMutation({
    mutationFn: (data: AuthUpdateProfileData) =>
      AuthService.updateProfile(data),
    onSuccess: () => {
      showSuccessToast("个人资料已更新")
      toggleEditMode()
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries()
    },
  })

  const onSubmit = (data: FormData) => {
    mutation.mutate({
      email: data.email,
      firstName: data.first_name,
      lastName: data.last_name,
    })
  }

  const onCancel = () => {
    form.reset()
    toggleEditMode()
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <h3 className="text-lg font-semibold">个人资料</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          维护当前账户的基础信息，用于页面展示与身份识别。
        </p>
      </div>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="grid gap-5 sm:grid-cols-2"
        >
          <FormField
            control={form.control}
            name="first_name"
            render={({ field }) =>
              editMode ? (
                <FormItem>
                  <FormLabel>名</FormLabel>
                  <FormControl>
                    <Input type="text" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              ) : (
                <FormItem>
                  <FormLabel>名</FormLabel>
                  <p
                    className={cn(
                      "max-w-sm truncate rounded-md border bg-background px-3 py-2.5",
                      !field.value && "text-muted-foreground",
                    )}
                  >
                    {field.value || "未填写"}
                  </p>
                </FormItem>
              )
            }
          />
          <FormField
            control={form.control}
            name="last_name"
            render={({ field }) =>
              editMode ? (
                <FormItem>
                  <FormLabel>姓</FormLabel>
                  <FormControl>
                    <Input type="text" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              ) : (
                <FormItem>
                  <FormLabel>姓</FormLabel>
                  <p
                    className={cn(
                      "max-w-sm truncate rounded-md border bg-background px-3 py-2.5",
                      !field.value && "text-muted-foreground",
                    )}
                  >
                    {field.value || "未填写"}
                  </p>
                </FormItem>
              )
            }
          />
          <FormField
            control={form.control}
            name="email"
            render={({ field }) =>
              editMode ? (
                <FormItem className="sm:col-span-2">
                  <FormLabel>邮箱</FormLabel>
                  <FormControl>
                    <Input type="email" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              ) : (
                <FormItem className="sm:col-span-2">
                  <FormLabel>邮箱</FormLabel>
                  <p className="max-w-md truncate rounded-md border bg-background px-3 py-2.5">
                    {field.value}
                  </p>
                </FormItem>
              )
            }
          />
          <div className="flex gap-3 sm:col-span-2">
            {editMode ? (
              <>
                <LoadingButton
                  type="submit"
                  loading={mutation.isPending}
                  disabled={!form.formState.isDirty}
                >
                  保存修改
                </LoadingButton>
                <Button
                  type="button"
                  variant="outline"
                  onClick={onCancel}
                  disabled={mutation.isPending}
                >
                  取消
                </Button>
              </>
            ) : (
              <Button type="button" onClick={toggleEditMode}>
                编辑资料
              </Button>
            )}
          </div>
        </form>
      </Form>
    </div>
  )
}

export default UserInformation

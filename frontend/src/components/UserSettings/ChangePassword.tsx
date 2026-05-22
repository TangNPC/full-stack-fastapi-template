import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation } from "@tanstack/react-query"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { type ChangePasswordIn, AuthService } from "@/client"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { LoadingButton } from "@/components/ui/loading-button"
import { PasswordInput } from "@/components/ui/password-input"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

const formSchema = z
  .object({
    old_password: z
      .string()
      .min(1, { message: "请输入当前密码" })
      .min(8, { message: "密码至少需要 8 位" }),
    new_password: z
      .string()
      .min(1, { message: "请输入新密码" })
      .min(8, { message: "密码至少需要 8 位" }),
    new_password2: z
      .string()
      .min(1, { message: "请再次输入新密码" }),
  })
  .refine((data) => data.new_password === data.new_password2, {
    message: "两次输入的新密码不一致",
    path: ["new_password2"],
  })

type FormData = z.infer<typeof formSchema>

const ChangePassword = () => {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onSubmit",
    criteriaMode: "all",
    defaultValues: {
      old_password: "",
      new_password: "",
      new_password2: "",
    },
  })

  const mutation = useMutation({
    mutationFn: (data: ChangePasswordIn) =>
      AuthService.changePassword({ requestBody: data }),
    onSuccess: () => {
      showSuccessToast("密码已更新")
      form.reset()
    },
    onError: handleError.bind(showErrorToast),
  })

  const onSubmit = async (data: FormData) => {
    mutation.mutate(data)
  }

  return (
    <div className="max-w-xl">
      <div className="mb-6">
        <h3 className="text-lg font-semibold">密码安全</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          修改登录密码后，请使用新密码重新登录其它设备。
        </p>
      </div>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-4"
        >
          <FormField
            control={form.control}
            name="old_password"
            render={({ field, fieldState }) => (
              <FormItem>
                <FormLabel>当前密码</FormLabel>
                <FormControl>
                  <PasswordInput
                    data-testid="current-password-input"
                    placeholder="输入当前密码"
                    aria-invalid={fieldState.invalid}
                    {...field}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <FormField
            control={form.control}
            name="new_password"
            render={({ field, fieldState }) => (
              <FormItem>
                <FormLabel>新密码</FormLabel>
                <FormControl>
                  <PasswordInput
                    data-testid="new-password-input"
                    placeholder="输入新密码"
                    aria-invalid={fieldState.invalid}
                    {...field}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <FormField
            control={form.control}
            name="new_password2"
            render={({ field, fieldState }) => (
              <FormItem>
                <FormLabel>确认新密码</FormLabel>
                <FormControl>
                  <PasswordInput
                    data-testid="confirm-password-input"
                    placeholder="再次输入新密码"
                    aria-invalid={fieldState.invalid}
                    {...field}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <LoadingButton
            type="submit"
            loading={mutation.isPending}
            className="self-start"
          >
            更新密码
          </LoadingButton>
        </form>
      </Form>
    </div>
  )
}

export default ChangePassword

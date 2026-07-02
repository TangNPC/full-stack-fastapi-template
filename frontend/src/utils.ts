import { AxiosError } from "axios"
import type { ApiError } from "./client"

export function extractErrorMessage(err: unknown): string {
  if (err instanceof AxiosError) {
    return err.message
  }

  const errDetail = ((err as ApiError)?.body as any)?.detail
  if (Array.isArray(errDetail) && errDetail.length > 0) {
    return errDetail[0].msg
  }
  if (errDetail) return String(errDetail)
  if (err instanceof Error) return err.message
  return "操作失败"
}

export const handleError = function (
  this: (msg: string) => void,
  err: ApiError,
) {
  const errorMessage = extractErrorMessage(err)
  this(errorMessage)
}

export const getInitials = (name: string): string => {
  return name
    .split(" ")
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase()
}

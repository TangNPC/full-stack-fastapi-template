import { Link } from "@tanstack/react-router"

import { cn } from "@/lib/utils"

interface LogoProps {
  variant?: "full" | "icon" | "responsive"
  className?: string
  asLink?: boolean
}

export function Logo({
  variant = "full",
  className,
  asLink = true,
}: LogoProps) {
  const mark = (
    <span
      className={cn(
        "flex size-6 shrink-0 items-center justify-center rounded-md border bg-background text-sm font-semibold text-foreground",
        variant === "icon" && "size-7",
      )}
      aria-hidden="true"
    >
      PT
    </span>
  )

  const wordmark =
    variant === "icon" ? null : (
      <span
        className={cn(
          "text-sm font-semibold tracking-normal text-foreground",
          variant === "responsive" && "group-data-[collapsible=icon]:hidden",
        )}
      >
        Project Template
      </span>
    )

  const content = (
    <span className={cn("inline-flex items-center gap-2", className)}>
      {mark}
      {wordmark}
    </span>
  )

  if (!asLink) {
    return content
  }

  return <Link to="/">{content}</Link>
}

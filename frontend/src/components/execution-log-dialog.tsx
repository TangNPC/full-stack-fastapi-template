import * as DialogPrimitive from "@radix-ui/react-dialog"
import {
  ChevronDown,
  ChevronUp,
  Maximize,
  Minimize,
  Search,
  Terminal,
  X,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

type LogLevelFilter = "all" | "debug" | "info" | "warn" | "error"

export function getLogLevel(log: string): Exclude<LogLevelFilter, "all"> {
  const normalized = log.toLowerCase()
  const explicitLevel = normalized.match(
    /\[(debug|info|warn|warning|error|result)\]/,
  )
  if (explicitLevel) {
    const level = explicitLevel[1]
    if (level === "warning") return "warn"
    if (level === "result") return "info"
    return level as Exclude<LogLevelFilter, "all">
  }

  if (
    [
      "exception",
      "traceback",
      "fatal",
      "failed",
      "失败",
      "异常",
      "报错",
      "错误",
      "raise",
    ].some((keyword) => normalized.includes(keyword))
  ) {
    return "error"
  }

  return "info"
}

function renderLogLine(log: string) {
  const level = getLogLevel(log)
  const prefixClassName =
    level === "error"
      ? "text-destructive"
      : level === "warn"
        ? "text-foreground"
        : level === "debug"
          ? "text-muted-foreground"
          : "text-muted-foreground"
  const bodyClassName =
    level === "error"
      ? "text-destructive"
      : level === "warn"
        ? "text-foreground"
        : level === "debug"
          ? "text-muted-foreground"
          : "text-foreground"
  const match = log.match(/^(\[[^\]]+\])(.*)$/)
  if (match) {
    return (
      <>
        <span className={prefixClassName}>{match[1]}</span>
        <span className={bodyClassName}>{match[2]}</span>
      </>
    )
  }
  return <span className={bodyClassName}>{log}</span>
}

interface ExecutionLogDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  subtitle: string
  logs: string[]
  isLoading: boolean
  searchQuery?: string
  searchPlaceholder?: string
  searchResultText?: string
  searchCanNavigate?: boolean
  isSearching?: boolean
  highlightedIndex?: number | null
  onSearchChange?: (value: string) => void
  onSearchPrev?: () => void
  onSearchNext?: () => void
  hasMoreBefore?: boolean
  hasMoreAfter?: boolean
  isLoadingMoreBefore?: boolean
  isLoadingMoreAfter?: boolean
  onLoadMoreBefore?: () => void
  onLoadMoreAfter?: () => void
  showLevelFilter?: boolean
  levelFilter?: LogLevelFilter
  onLevelFilterChange?: (value: LogLevelFilter) => void
}

export function ExecutionLogDialog({
  open,
  onOpenChange,
  title,
  subtitle,
  logs,
  isLoading,
  searchQuery = "",
  searchPlaceholder = "搜索日志...",
  searchResultText,
  searchCanNavigate = false,
  isSearching = false,
  highlightedIndex = null,
  onSearchChange,
  onSearchPrev,
  onSearchNext,
  hasMoreBefore = false,
  hasMoreAfter = false,
  isLoadingMoreBefore = false,
  isLoadingMoreAfter = false,
  onLoadMoreBefore,
  onLoadMoreAfter,
  showLevelFilter = false,
  levelFilter = "all",
  onLevelFilterChange,
}: ExecutionLogDialogProps) {
  const [isFullscreen, setIsFullscreen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const lineRefs = useRef<Array<HTMLDivElement | null>>([])
  const stickyRef = useRef(true)
  const autoLoadBeforeLockRef = useRef(false)
  const autoLoadAfterLockRef = useRef(false)
  const nearTopRef = useRef(false)
  const nearBottomRef = useRef(false)
  const logCount = logs.length
  const filteredLogs = showLevelFilter
    ? logs
        .map((log, index) => ({ log, index, level: getLogLevel(log) }))
        .filter((entry) => levelFilter === "all" || entry.level === levelFilter)
    : logs.map((log, index) => ({ log, index, level: getLogLevel(log) }))

  const tryLoadMoreBefore = () => {
    if (
      !open ||
      !hasMoreBefore ||
      !onLoadMoreBefore ||
      isLoading ||
      isLoadingMoreBefore ||
      autoLoadBeforeLockRef.current
    ) {
      return
    }
    autoLoadBeforeLockRef.current = true
    onLoadMoreBefore()
  }

  const tryLoadMoreAfter = () => {
    if (
      !open ||
      !hasMoreAfter ||
      !onLoadMoreAfter ||
      isLoading ||
      isLoadingMoreAfter ||
      autoLoadAfterLockRef.current
    ) {
      return
    }
    autoLoadAfterLockRef.current = true
    onLoadMoreAfter()
  }

  useEffect(() => {
    if (!open) return
    const el = containerRef.current
    if (!el) return
    nearTopRef.current = false
    nearBottomRef.current = false
    autoLoadBeforeLockRef.current = false
    autoLoadAfterLockRef.current = false
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        el.scrollTop = el.scrollHeight
        stickyRef.current = true
        nearBottomRef.current = true
      })
    })
  }, [open])

  useEffect(() => {
    if (logCount === 0) return
    const el = containerRef.current
    if (!el || !stickyRef.current) return
    requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight
    })
  }, [logCount])

  useEffect(() => {
    if (!isLoadingMoreBefore) {
      autoLoadBeforeLockRef.current = false
    }
  }, [isLoadingMoreBefore])

  useEffect(() => {
    if (!isLoadingMoreAfter) {
      autoLoadAfterLockRef.current = false
    }
  }, [isLoadingMoreAfter])

  useEffect(() => {
    if (open) return
    lineRefs.current = []
  }, [open])

  useEffect(() => {
    if (!open || highlightedIndex == null) return
    const lineIndex = filteredLogs.findIndex(
      (entry) => entry.index === highlightedIndex,
    )
    if (lineIndex === -1) return
    const element = lineRefs.current[lineIndex]
    if (!element) return
    requestAnimationFrame(() => {
      element.scrollIntoView({ block: "center" })
    })
  }, [filteredLogs, highlightedIndex, open])

  useEffect(() => {
    if (!showLevelFilter && levelFilter !== "all") {
      onLevelFilterChange?.("all")
    }
  }, [levelFilter, onLevelFilterChange, showLevelFilter])

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className={
          isFullscreen
            ? "!fixed !top-1/2 !left-1/2 !right-auto !bottom-auto !w-screen !max-w-screen !h-[100dvh] !max-h-[100dvh] !translate-x-[-50%] !translate-y-[-50%] flex flex-col !rounded-none transition-[width,height,max-width,max-height,border-radius,transform] duration-300"
            : "!fixed !top-1/2 !left-1/2 !right-auto !bottom-auto !w-[calc(100vw-2rem)] sm:!w-[min(56rem,calc(100vw-2rem))] !max-w-[calc(100vw-2rem)] sm:!max-w-[min(56rem,calc(100vw-2rem))] !h-[80vh] !max-h-[80vh] !translate-x-[-50%] !translate-y-[-50%] flex flex-col transition-[width,height,max-width,max-height,border-radius,transform] duration-300"
        }
      >
        <DialogHeader className="gap-1">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <DialogTitle className="flex items-center gap-2">
                <Terminal className="size-4" />
                {title}
              </DialogTitle>
              <DialogDescription className="mt-1">{subtitle}</DialogDescription>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <button
                type="button"
                onClick={() => setIsFullscreen((f) => !f)}
                className="rounded p-1 opacity-70 transition-all hover:bg-accent hover:opacity-100"
                title={isFullscreen ? "退出全屏" : "全屏"}
              >
                {isFullscreen ? (
                  <Minimize className="size-4" />
                ) : (
                  <Maximize className="size-4" />
                )}
              </button>
              <DialogPrimitive.Close className="ring-offset-background focus:ring-ring data-[state=open]:bg-accent data-[state=open]:text-muted-foreground rounded-xs opacity-70 transition-opacity hover:opacity-100 focus:ring-2 focus:ring-offset-2 focus:outline-hidden disabled:pointer-events-none [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4">
                <X />
                <span className="sr-only">Close</span>
              </DialogPrimitive.Close>
            </div>
          </div>
        </DialogHeader>

        <div className="flex w-full flex-col gap-2 sm:flex-row sm:items-center">
          {showLevelFilter && (
            <Select
              value={levelFilter}
              onValueChange={(value) =>
                onLevelFilterChange?.(value as LogLevelFilter)
              }
            >
              <SelectTrigger
                className="h-8 w-full text-xs sm:w-32 sm:shrink-0"
                size="sm"
              >
                <SelectValue placeholder="筛选等级" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">全部等级</SelectItem>
                <SelectItem value="debug">DEBUG</SelectItem>
                <SelectItem value="info">INFO</SelectItem>
                <SelectItem value="warn">WARN</SelectItem>
                <SelectItem value="error">ERROR</SelectItem>
              </SelectContent>
            </Select>
          )}
          <div className="relative min-w-0 w-full sm:basis-0 sm:flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={searchQuery}
              onChange={(event) => onSearchChange?.(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault()
                  if (event.shiftKey) {
                    onSearchPrev?.()
                  } else {
                    onSearchNext?.()
                  }
                }
              }}
              placeholder={searchPlaceholder}
              className="h-8 w-full pl-8 text-xs"
            />
          </div>
          <div className="flex items-center justify-end gap-1 sm:shrink-0">
            {searchResultText ? (
              <div className="text-right text-xs text-muted-foreground">
                {searchResultText}
              </div>
            ) : null}
            <button
              type="button"
              onClick={onSearchPrev}
              disabled={!searchCanNavigate || isSearching}
              className="inline-flex size-6 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-40"
              title="上一个结果"
            >
              <ChevronUp className="size-3.5" />
            </button>
            <button
              type="button"
              onClick={onSearchNext}
              disabled={!searchCanNavigate || isSearching}
              className="inline-flex size-6 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-40"
              title="下一个结果"
            >
              <ChevronDown className="size-3.5" />
            </button>
          </div>
        </div>
        <div
          ref={containerRef}
          onScroll={(e) => {
            const el = e.currentTarget
            const nearTop = el.scrollTop < 40
            const nearBottom =
              el.scrollHeight - el.scrollTop - el.clientHeight < 40
            stickyRef.current = nearBottom

            if (!nearTop) {
              nearTopRef.current = false
            }
            if (!nearBottom) {
              nearBottomRef.current = false
            }

            if (nearTop && !nearTopRef.current) {
              nearTopRef.current = true
              tryLoadMoreBefore()
            } else if (nearBottom && !nearBottomRef.current) {
              nearBottomRef.current = true
              tryLoadMoreAfter()
            }
          }}
          className={
            isFullscreen
              ? "flex-1 overflow-y-auto rounded-none bg-muted p-4 font-mono text-xs text-foreground min-h-0 transition-[border-radius,padding] duration-300 [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
              : "flex-1 overflow-y-auto rounded-md border bg-muted p-4 font-mono text-xs text-foreground min-h-0 transition-[border-radius,padding] duration-300 [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
          }
        >
          {filteredLogs.length === 0 && !isLoading ? (
            <div className="text-muted-foreground text-center py-8">
              {logs.length === 0
                ? "暂无日志，等待任务输出..."
                : "当前等级筛选下暂无日志"}
            </div>
          ) : (
            filteredLogs.map(({ log, index }, i) => {
              return (
                <div
                  key={`${index}-${log}`}
                  ref={(element) => {
                    lineRefs.current[i] = element
                  }}
                  className={`leading-relaxed whitespace-pre-wrap break-all rounded-sm px-1 ${
                    highlightedIndex === index
                      ? "bg-background ring-1 ring-border"
                      : ""
                  }`}
                >
                  {renderLogLine(log)}
                </div>
              )
            })
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

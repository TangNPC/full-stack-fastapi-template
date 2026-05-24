import { useEffect, useRef, useState } from "react"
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"

function renderLogLine(log: string) {
  const match = log.match(/^(\[[^\]]+\])(.*)$/)
  if (match) {
    return (
      <>
        <span className="text-cyan-400">{match[1]}</span>
        <span className="text-green-400">{match[2]}</span>
      </>
    )
  }
  return <span className="text-green-400">{log}</span>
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
}: ExecutionLogDialogProps) {
  const [isFullscreen, setIsFullscreen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const lineRefs = useRef<Array<HTMLDivElement | null>>([])
  const stickyRef = useRef(true)
  const autoLoadBeforeLockRef = useRef(false)
  const autoLoadAfterLockRef = useRef(false)
  const nearTopRef = useRef(false)
  const nearBottomRef = useRef(false)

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
    const el = containerRef.current
    if (!el || !stickyRef.current) return
    requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight
    })
  }, [logs])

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
    const lineIndex = highlightedIndex
    const element = lineRefs.current[lineIndex]
    if (!element) return
    requestAnimationFrame(() => {
      element.scrollIntoView({ block: "center" })
    })
  }, [highlightedIndex, open])

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className={
          isFullscreen
            ? "!fixed !inset-0 !translate-x-0 !translate-y-0 !max-w-none !max-h-none flex flex-col !rounded-none"
            : "sm:max-w-4xl max-h-[80vh] flex flex-col"
        }
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 pr-16">
            <Terminal className="size-4" />
            {title}
          </DialogTitle>
          <DialogDescription>{subtitle}</DialogDescription>
        </DialogHeader>

        <div className="relative w-full">
          <div className="relative w-full">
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
              className="h-8 w-full pl-8 pr-32 text-xs"
            />
          </div>
          <div className="pointer-events-none absolute inset-y-0 right-2 flex items-center gap-1">
            <div className="min-w-12 text-right text-xs text-muted-foreground">
              {searchResultText || ""}
            </div>
            <button
              type="button"
              onClick={onSearchPrev}
              disabled={!searchCanNavigate || isSearching}
              className="pointer-events-auto inline-flex size-6 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-40"
              title="上一个结果"
            >
              <ChevronUp className="size-3.5" />
            </button>
            <button
              type="button"
              onClick={onSearchNext}
              disabled={!searchCanNavigate || isSearching}
              className="pointer-events-auto inline-flex size-6 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-40"
              title="下一个结果"
            >
              <ChevronDown className="size-3.5" />
            </button>
          </div>
        </div>

        <div className="absolute top-4 right-4 flex items-center gap-1">
          <button
            onClick={() => setIsFullscreen((f) => !f)}
            className="p-1 rounded opacity-70 hover:opacity-100 hover:bg-accent transition-all"
            title={isFullscreen ? "退出全屏" : "全屏"}
          >
            {isFullscreen ? <Minimize className="size-4" /> : <Maximize className="size-4" />}
          </button>
          <DialogPrimitive.Close className="ring-offset-background focus:ring-ring data-[state=open]:bg-accent data-[state=open]:text-muted-foreground rounded-xs opacity-70 transition-opacity hover:opacity-100 focus:ring-2 focus:ring-offset-2 focus:outline-hidden disabled:pointer-events-none [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4">
            <X />
            <span className="sr-only">Close</span>
          </DialogPrimitive.Close>
        </div>

        <div
          ref={containerRef}
          onScroll={(e) => {
            const el = e.currentTarget
            const nearTop = el.scrollTop < 40
            const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40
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
              ? "flex-1 overflow-y-auto bg-black/90 rounded-md p-4 font-mono text-xs text-green-400 min-h-0 [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
              : "flex-1 overflow-y-auto bg-black/90 rounded-md p-4 font-mono text-xs text-green-400 min-h-[200px] max-h-[60vh] [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
          }
        >
          {logs.length === 0 && !isLoading ? (
            <div className="text-muted-foreground text-center py-8">
              暂无日志，等待任务输出...
            </div>
          ) : (
            <>
              {logs.map((log, i) => (
                <div
                  key={i}
                  ref={(element) => {
                    lineRefs.current[i] = element
                  }}
                  className={`leading-relaxed whitespace-pre-wrap break-all rounded-sm px-1 ${
                    highlightedIndex === i
                      ? "bg-amber-300/20 ring-1 ring-amber-300/50"
                      : ""
                  }`}
                >
                  {renderLogLine(log)}
                </div>
              ))}
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

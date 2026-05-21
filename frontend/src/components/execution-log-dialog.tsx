import { useEffect, useRef, useState } from "react"
import * as DialogPrimitive from "@radix-ui/react-dialog"
import { Loader2, Maximize, Minimize, Terminal, X } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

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
}

export function ExecutionLogDialog({
  open,
  onOpenChange,
  title,
  subtitle,
  logs,
  isLoading,
}: ExecutionLogDialogProps) {
  const [isFullscreen, setIsFullscreen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const stickyRef = useRef(true)

  useEffect(() => {
    if (!open) return
    const el = containerRef.current
    if (!el) return
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        el.scrollTop = el.scrollHeight
        stickyRef.current = true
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
            stickyRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40
          }}
          className={
            isFullscreen
              ? "flex-1 overflow-y-auto bg-black/90 rounded-md p-4 font-mono text-xs text-green-400 min-h-0 [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
              : "flex-1 overflow-y-auto bg-black/90 rounded-md p-4 font-mono text-xs text-green-400 min-h-[200px] max-h-[60vh] [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-muted-foreground/30 [&::-webkit-scrollbar-track]:bg-transparent"
          }
        >
          {isLoading ? (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              <Loader2 className="size-4 animate-spin mr-2" />
              加载日志...
            </div>
          ) : logs.length === 0 ? (
            <div className="text-muted-foreground text-center py-8">
              暂无日志，等待任务输出...
            </div>
          ) : (
            logs.map((log, i) => (
              <div key={i} className="leading-relaxed whitespace-pre-wrap break-all">
                {renderLogLine(log)}
              </div>
            ))
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

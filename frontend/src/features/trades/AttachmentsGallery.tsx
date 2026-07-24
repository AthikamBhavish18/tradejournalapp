import * as React from 'react'
import { ImagePlus, Trash2, X } from 'lucide-react'
import { useAttachments, useDeleteAttachment, useUploadAttachment } from '@/features/trades/attachments-api'
import type { AttachmentKind } from '@/features/trades/attachments-api'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/cn'

const KIND_LABELS: Record<AttachmentKind, string> = { entry: 'Entry', exit: 'Exit', context: 'Context' }

// PRD §5.1: "Screenshot attachment — clipboard paste as the primary path,
// file picker secondary. Traders screenshot charts constantly; making them
// save-then-upload is what kills journaling habits." Paste anywhere in this
// section; the file picker button is the fallback for anyone who copied a
// file instead of an in-memory image.
export function AttachmentsGallery({ tradeId }: { tradeId: number }) {
  const { data: attachments, isLoading } = useAttachments(tradeId)
  const upload = useUploadAttachment(tradeId)
  const remove = useDeleteAttachment(tradeId)
  const [kind, setKind] = React.useState<AttachmentKind>('context')
  const [error, setError] = React.useState<string | null>(null)
  const [lightbox, setLightbox] = React.useState<string | null>(null)
  const fileInputRef = React.useRef<HTMLInputElement>(null)
  const sectionRef = React.useRef<HTMLDivElement>(null)

  function uploadFile(file: File) {
    setError(null)
    upload.mutate({ file, kind }, { onError: () => setError('Upload failed — try again.') })
  }

  function handlePaste(e: React.ClipboardEvent) {
    const item = Array.from(e.clipboardData.items).find((i) => i.type.startsWith('image/'))
    if (!item) return
    const file = item.getAsFile()
    if (file) uploadFile(file)
  }

  function handleFilePicked(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (file) uploadFile(file)
    e.target.value = ''
  }

  return (
    <section
      ref={sectionRef}
      onPaste={handlePaste}
      tabIndex={0}
      className="flex flex-col gap-3 rounded-lg border border-hairline bg-surface p-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium text-ink">Screenshots</h2>
        <div className="flex items-center gap-2">
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value as AttachmentKind)}
            className="h-8 rounded-md border border-hairline-strong bg-elevated px-2 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {(Object.keys(KIND_LABELS) as AttachmentKind[]).map((k) => (
              <option key={k} value={k}>
                {KIND_LABELS[k]}
              </option>
            ))}
          </select>
          <Button variant="outline" size="sm" onClick={() => fileInputRef.current?.click()} disabled={upload.isPending}>
            <ImagePlus className="h-3.5 w-3.5" />
            {upload.isPending ? 'Uploading…' : 'Add'}
          </Button>
          <input ref={fileInputRef} type="file" accept="image/*" className="hidden" onChange={handleFilePicked} />
        </div>
      </div>

      {error && <p className="text-xs text-loss">{error}</p>}

      {isLoading ? (
        <div className="grid grid-cols-4 gap-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="aspect-video w-full" />
          ))}
        </div>
      ) : !attachments || attachments.length === 0 ? (
        <button
          onClick={() => sectionRef.current?.focus()}
          className="rounded-lg border border-dashed border-hairline-strong p-6 text-center text-sm text-ink-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          Click here, then paste a screenshot — or use Add.
        </button>
      ) : (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {attachments.map((a) => (
            <div key={a.id} className="group relative aspect-video overflow-hidden rounded-md border border-hairline">
              <img
                src={a.view_url}
                alt={a.caption ?? KIND_LABELS[a.kind]}
                className="h-full w-full cursor-pointer object-cover"
                onClick={() => setLightbox(a.view_url)}
              />
              <span className="absolute left-1 top-1 rounded bg-canvas/80 px-1.5 py-0.5 text-[10px] text-ink-secondary">
                {KIND_LABELS[a.kind]}
              </span>
              <button
                onClick={() => remove.mutate(a.id)}
                aria-label="Delete screenshot"
                className={cn(
                  'absolute right-1 top-1 rounded-md bg-canvas/80 p-1 text-ink-secondary opacity-0 transition-opacity',
                  'hover:text-loss group-hover:opacity-100 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                )}
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      )}

      {lightbox && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-8"
          onClick={() => setLightbox(null)}
        >
          <img src={lightbox} alt="" className="max-h-full max-w-full rounded-lg" />
          <button
            onClick={() => setLightbox(null)}
            aria-label="Close"
            className="absolute right-6 top-6 text-ink-secondary hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="h-6 w-6" />
          </button>
        </div>
      )}
    </section>
  )
}

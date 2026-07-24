import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

export type Attachment = components['schemas']['AttachmentRead']
export type AttachmentKind = components['schemas']['AttachmentKind']

export function useAttachments(tradeId: number | null) {
  return useQuery({
    queryKey: ['attachments', tradeId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/trades/{trade_id}/attachments', {
        params: { path: { trade_id: tradeId! } },
      })
      if (error) throw error
      return data
    },
    enabled: tradeId !== null,
  })
}

// PRD §5.1 — "clipboard paste as the primary path... upload direct to S3
// via presigned URL." Three calls: presign (get a short-lived PUT URL),
// PUT the raw bytes straight to S3 (never through our own API — sidesteps
// any Lambda payload limit entirely), then confirm so the DB row exists.
export function useUploadAttachment(tradeId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ file, kind, caption }: { file: File; kind: AttachmentKind; caption?: string }) => {
      const presign = await api.POST('/api/v1/trades/{trade_id}/attachments/presign', {
        params: { path: { trade_id: tradeId } },
        body: { filename: file.name || 'clipboard-image.png', content_type: file.type, kind },
      })
      if (presign.error) throw presign.error

      const putResponse = await fetch(presign.data.upload_url, {
        method: 'PUT',
        headers: { 'Content-Type': file.type },
        body: file,
      })
      if (!putResponse.ok) throw new Error(`upload failed: ${putResponse.status}`)

      const created = await api.POST('/api/v1/trades/{trade_id}/attachments', {
        params: { path: { trade_id: tradeId } },
        body: { s3_key: presign.data.s3_key, kind, caption, sort_order: 0 },
      })
      if (created.error) throw created.error
      return created.data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['attachments', tradeId] })
    },
  })
}

export function useDeleteAttachment(tradeId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (attachmentId: number) => {
      const { error } = await api.DELETE('/api/v1/attachments/{attachment_id}', {
        params: { path: { attachment_id: attachmentId } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['attachments', tradeId] })
    },
  })
}

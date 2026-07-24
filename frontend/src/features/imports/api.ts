import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

// openapi-fetch's response-type plumbing widens the schema's `date_range`
// tuple to a plain string[] (a mapped-type quirk over tuple properties, not
// a real shape difference — the API always returns exactly 2 elements).
// Matching that here keeps the mutation's inferred TData assignable instead
// of fighting the widening at every call site.
export type ImportPreview = Omit<components['schemas']['ImportPreviewResponse'], 'date_range'> & {
  date_range: string[] | null
}
export type ImportResult = components['schemas']['ImportResultResponse']
export type PreviewRow = components['schemas']['PreviewRowRead']

export function usePreviewImport() {
  return useMutation({
    mutationFn: async (input: {
      accountId: number
      source: string | null
      sourceTimezone: string
      file: File
    }): Promise<ImportPreview> => {
      const { data, error } = await api.POST('/api/v1/imports/preview', {
        // openapi-fetch types the multipart body against the OpenAPI schema
        // (file: string, from FastAPI's UploadFile -> `format: binary`), so
        // the real File is smuggled in via bodySerializer's closure instead
        // of the typed `body` argument, which exists to keep the other
        // fields type-checked.
        body: {
          account_id: input.accountId,
          source: input.source ?? undefined,
          source_timezone: input.sourceTimezone,
          file: undefined as unknown as string,
        },
        bodySerializer() {
          const form = new FormData()
          form.append('account_id', String(input.accountId))
          if (input.source) form.append('source', input.source)
          form.append('source_timezone', input.sourceTimezone)
          form.append('file', input.file)
          return form
        },
      })
      if (error) throw error
      return data
    },
  })
}

export function useCommitImport() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (input: { accountId: number; source: string; filename: string; rows: PreviewRow[] }) => {
      const { data, error } = await api.POST('/api/v1/imports/commit', {
        body: { account_id: input.accountId, source: input.source, filename: input.filename, rows: input.rows },
      })
      if (error) throw error
      return data
    },
    onSuccess: (_result, input) => {
      queryClient.invalidateQueries({ queryKey: ['trades', input.accountId] })
      queryClient.invalidateQueries({ queryKey: ['account-stats', input.accountId] })
      queryClient.invalidateQueries({ queryKey: ['calendar', input.accountId] })
      queryClient.invalidateQueries({ queryKey: ['equity-curve', input.accountId] })
    },
  })
}

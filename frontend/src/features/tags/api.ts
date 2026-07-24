import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

export type Tag = components['schemas']['TagRead']

export function useTags() {
  return useQuery({
    queryKey: ['tags'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/tags')
      if (error) throw error
      return data
    },
    staleTime: 5 * 60_000, // reference-ish data, rarely changes
  })
}

export function useTradeTags(tradeId: number | null) {
  return useQuery({
    queryKey: ['trade-tags', tradeId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/trades/{trade_id}/tags', {
        params: { path: { trade_id: tradeId! } },
      })
      if (error) throw error
      return data
    },
    enabled: tradeId !== null,
  })
}

export function useSetTradeTags(tradeId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (tagIds: number[]) => {
      const { data, error } = await api.PUT('/api/v1/trades/{trade_id}/tags', {
        params: { path: { trade_id: tradeId } },
        body: tagIds,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['trade-tags', tradeId] })
      queryClient.invalidateQueries({ queryKey: ['mistake-cost'] })
    },
  })
}

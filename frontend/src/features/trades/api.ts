import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

export type Trade = components['schemas']['TradeRead']
export type TradeUpdate = components['schemas']['TradeUpdate']
export type ManualEntryCreate = components['schemas']['ManualEntryCreate']
export type Instrument = components['schemas']['InstrumentRead']
export type Execution = components['schemas']['ExecutionRead']
export type AccountStats = components['schemas']['AccountStats']

export function useTrades(accountId: number | null, sessionDateFrom?: string, sessionDateTo?: string) {
  return useQuery({
    queryKey: ['trades', accountId, sessionDateFrom, sessionDateTo],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/trades', {
        params: {
          query: {
            account_id: accountId!,
            session_date_from: sessionDateFrom,
            session_date_to: sessionDateTo,
          },
        },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useTrade(tradeId: number | null) {
  return useQuery({
    queryKey: ['trade', tradeId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/trades/{trade_id}', { params: { path: { trade_id: tradeId! } } })
      if (error) throw error
      return data
    },
    enabled: tradeId !== null,
  })
}

export function useExecutions(tradeId: number | null) {
  return useQuery({
    queryKey: ['executions', tradeId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/executions', {
        params: { query: { trade_id: tradeId! } },
      })
      if (error) throw error
      return data
    },
    enabled: tradeId !== null,
  })
}

export function useInstruments() {
  return useQuery({
    queryKey: ['instruments'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/instruments')
      if (error) throw error
      return data
    },
    staleTime: 5 * 60_000, // reference data, rarely changes
  })
}

export function useAccountStats(accountId: number | null) {
  return useQuery({
    queryKey: ['account-stats', accountId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/stats', {
        params: { path: { account_id: accountId! } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

function useInvalidateTradeQueries() {
  const queryClient = useQueryClient()
  return (accountId: number) => {
    queryClient.invalidateQueries({ queryKey: ['trades', accountId] })
    queryClient.invalidateQueries({ queryKey: ['account-stats', accountId] })
  }
}

export function useCreateManualEntry() {
  const invalidate = useInvalidateTradeQueries()
  return useMutation({
    mutationFn: async (payload: ManualEntryCreate) => {
      const { data, error } = await api.POST('/api/v1/executions/manual-entry', { body: payload })
      if (error) throw error
      return data
    },
    onSuccess: (trade) => invalidate(trade.account_id),
  })
}

export function useUpdateTrade(tradeId: number, accountId: number) {
  const invalidate = useInvalidateTradeQueries()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (payload: TradeUpdate) => {
      const { data, error } = await api.PATCH('/api/v1/trades/{trade_id}', {
        params: { path: { trade_id: tradeId } },
        body: payload,
      })
      if (error) throw error
      return data
    },
    onSuccess: (trade) => {
      queryClient.setQueryData(['trade', tradeId], trade)
      invalidate(accountId)
    },
  })
}

export function useVoidTrade(tradeId: number, accountId: number) {
  const invalidate = useInvalidateTradeQueries()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (voidReason: string) => {
      const { data, error } = await api.POST('/api/v1/trades/{trade_id}/void', {
        params: { path: { trade_id: tradeId } },
        body: { void_reason: voidReason },
      })
      if (error) throw error
      return data
    },
    onSuccess: (trade) => {
      queryClient.setQueryData(['trade', tradeId], trade)
      invalidate(accountId)
    },
  })
}

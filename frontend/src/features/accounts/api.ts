import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

export type AccountHealth = components['schemas']['AccountHealthResponse']
export type PropRulesetCreate = components['schemas']['PropRulesetCreate']
export type Account = components['schemas']['AccountRead']

export function usePropRuleset(rulesetId: number | null) {
  return useQuery({
    queryKey: ['prop-ruleset', rulesetId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/prop-rulesets/{ruleset_id}', {
        params: { path: { ruleset_id: rulesetId! } },
      })
      if (error) throw error
      return data
    },
    enabled: rulesetId !== null,
  })
}

export function useCreatePropRulesetForAccount(accountId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (payload: PropRulesetCreate) => {
      const created = await api.POST('/api/v1/prop-rulesets', { body: payload })
      if (created.error) throw created.error
      const linked = await api.PATCH('/api/v1/accounts/{account_id}', {
        params: { path: { account_id: accountId } },
        body: { prop_ruleset_id: created.data.id },
      })
      if (linked.error) throw linked.error
      return linked.data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['accounts'] })
      queryClient.invalidateQueries({ queryKey: ['account-health', accountId] })
    },
  })
}

export function useUpdatePropRuleset(rulesetId: number, accountId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (payload: PropRulesetCreate) => {
      const { data, error } = await api.PATCH('/api/v1/prop-rulesets/{ruleset_id}', {
        params: { path: { ruleset_id: rulesetId } },
        body: payload,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prop-ruleset', rulesetId] })
      queryClient.invalidateQueries({ queryKey: ['account-health', accountId] })
    },
  })
}

export function useAccountHealth(accountId: number | null) {
  return useQuery({
    queryKey: ['account-health', accountId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/health', {
        params: { path: { account_id: accountId! } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
    // prop-rule state should feel live — the compact header strip reads
    // from this too, and a trader watching daily-loss consumption in real
    // time cares more about freshness than avoiding a refetch.
    staleTime: 15_000,
  })
}

export function useSetDrawdownOverride(accountId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (manualDrawdownRemaining: number | null) => {
      const { data, error } = await api.POST('/api/v1/accounts/{account_id}/drawdown-override', {
        params: { path: { account_id: accountId } },
        body: { manual_drawdown_remaining: manualDrawdownRemaining },
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['account-health', accountId] })
      queryClient.invalidateQueries({ queryKey: ['accounts'] })
    },
  })
}

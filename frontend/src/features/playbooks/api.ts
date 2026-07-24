import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

export type Playbook = components['schemas']['PlaybookRead']
export type PlaybookRule = components['schemas']['PlaybookRuleRead']
export type PlaybookCreate = components['schemas']['PlaybookCreate']
export type PlaybookUpdate = components['schemas']['PlaybookUpdate']
export type TradeRuleCheck = components['schemas']['TradeRuleCheckRead']

export function usePlaybooks(isActive?: boolean) {
  return useQuery({
    queryKey: ['playbooks', isActive],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/playbooks', { params: { query: { is_active: isActive } } })
      if (error) throw error
      return data
    },
  })
}

export function usePlaybook(playbookId: number | null) {
  return useQuery({
    queryKey: ['playbook', playbookId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/playbooks/{playbook_id}', {
        params: { path: { playbook_id: playbookId! } },
      })
      if (error) throw error
      return data
    },
    enabled: playbookId !== null,
  })
}

function useInvalidatePlaybooks() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['playbooks'] })
}

export function useCreatePlaybook() {
  const invalidate = useInvalidatePlaybooks()
  return useMutation({
    mutationFn: async (payload: PlaybookCreate) => {
      const { data, error } = await api.POST('/api/v1/playbooks', { body: payload })
      if (error) throw error
      return data
    },
    onSuccess: invalidate,
  })
}

export function useUpdatePlaybook(playbookId: number) {
  const invalidate = useInvalidatePlaybooks()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (payload: PlaybookUpdate) => {
      const { data, error } = await api.PATCH('/api/v1/playbooks/{playbook_id}', {
        params: { path: { playbook_id: playbookId } },
        body: payload,
      })
      if (error) throw error
      return data
    },
    onSuccess: (playbook) => {
      queryClient.setQueryData(['playbook', playbookId], playbook)
      invalidate()
    },
  })
}

export function useDeletePlaybook() {
  const invalidate = useInvalidatePlaybooks()
  return useMutation({
    mutationFn: async (playbookId: number) => {
      const { error } = await api.DELETE('/api/v1/playbooks/{playbook_id}', { params: { path: { playbook_id: playbookId } } })
      if (error) throw error
    },
    onSuccess: invalidate,
  })
}

export function useAddPlaybookRule(playbookId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (payload: { text: string; sort_order: number }) => {
      const { data, error } = await api.POST('/api/v1/playbooks/{playbook_id}/rules', {
        params: { path: { playbook_id: playbookId } },
        body: payload,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['playbook', playbookId] })
      queryClient.invalidateQueries({ queryKey: ['playbooks'] })
    },
  })
}

export function useUpdatePlaybookRule(playbookId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ ruleId, ...payload }: { ruleId: number; text?: string; sort_order?: number; is_active?: boolean }) => {
      const { data, error } = await api.PATCH('/api/v1/playbook-rules/{rule_id}', {
        params: { path: { rule_id: ruleId } },
        body: payload,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['playbook', playbookId] })
      queryClient.invalidateQueries({ queryKey: ['playbooks'] })
    },
  })
}

export function useDeletePlaybookRule(playbookId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (ruleId: number) => {
      const { error } = await api.DELETE('/api/v1/playbook-rules/{rule_id}', { params: { path: { rule_id: ruleId } } })
      if (error) throw error
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['playbook', playbookId] })
      queryClient.invalidateQueries({ queryKey: ['playbooks'] })
    },
  })
}

export function useTradeRuleChecks(tradeId: number | null) {
  return useQuery({
    queryKey: ['trade-rule-checks', tradeId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/trades/{trade_id}/rule-checks', {
        params: { path: { trade_id: tradeId! } },
      })
      if (error) throw error
      return data
    },
    enabled: tradeId !== null,
  })
}

export function useSetTradeRuleChecks(tradeId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (checks: { rule_id: number; followed: boolean }[]) => {
      const { data, error } = await api.PUT('/api/v1/trades/{trade_id}/rule-checks', {
        params: { path: { trade_id: tradeId } },
        body: checks,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['trade', tradeId] })
      queryClient.invalidateQueries({ queryKey: ['trade-rule-checks', tradeId] })
      queryClient.invalidateQueries({ queryKey: ['rule-adherence'] })
    },
  })
}

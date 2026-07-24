import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

export type EquityPoint = components['schemas']['EquityPointRead']
export type DailyStat = components['schemas']['DailyStatRead']
export type SliceStat = components['schemas']['SliceStatRead']
export type EdgeReportDimension = 'root_symbol' | 'session' | 'day_of_week' | 'hold_time_bucket' | 'direction_label'
export type RuleAdherence = components['schemas']['RuleAdherenceResponse']
export type TiltFlag = components['schemas']['TiltFlagRead']
export type MistakeCost = components['schemas']['MistakeCostRead']
export type WhatIfResponse = components['schemas']['WhatIfResponse']

export function useEquityCurve(accountId: number | null) {
  return useQuery({
    queryKey: ['equity-curve', accountId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/equity-curve', {
        params: { path: { account_id: accountId! } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useCalendar(accountId: number | null, year: number, month: number) {
  return useQuery({
    queryKey: ['calendar', accountId, year, month],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/calendar', {
        params: { path: { account_id: accountId! }, query: { year, month } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useRuleAdherence(accountId: number | null) {
  return useQuery({
    queryKey: ['rule-adherence', accountId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/rule-adherence', {
        params: { path: { account_id: accountId! } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useEdgeReport(accountId: number | null, dimensions?: EdgeReportDimension[]) {
  return useQuery({
    queryKey: ['edge-report', accountId, dimensions],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/edge-report', {
        params: { path: { account_id: accountId! }, query: dimensions ? { dimensions } : undefined },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useTilt(accountId: number | null) {
  return useQuery({
    queryKey: ['tilt', accountId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/tilt', {
        params: { path: { account_id: accountId! } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useMistakeCost(accountId: number | null) {
  return useQuery({
    queryKey: ['mistake-cost', accountId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/mistake-cost', {
        params: { path: { account_id: accountId! } },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null,
  })
}

export function useWhatIf(
  accountId: number | null,
  options: { excludeSessions?: string[]; excludeRuleBreaking?: boolean },
) {
  const { excludeSessions, excludeRuleBreaking } = options
  return useQuery({
    queryKey: ['what-if', accountId, excludeSessions, excludeRuleBreaking],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts/{account_id}/analytics/what-if', {
        params: {
          path: { account_id: accountId! },
          query: {
            exclude_sessions: excludeSessions?.length ? excludeSessions : undefined,
            exclude_rule_breaking: excludeRuleBreaking ?? false,
          },
        },
      })
      if (error) throw error
      return data
    },
    enabled: accountId !== null && ((excludeSessions?.length ?? 0) > 0 || !!excludeRuleBreaking),
  })
}

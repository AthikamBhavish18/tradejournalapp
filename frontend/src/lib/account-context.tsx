import * as React from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { components } from '@/lib/api-types'

type Account = components['schemas']['AccountRead']

const STORAGE_KEY = 'trade-journal:selected-account-id'

interface AccountContextValue {
  accounts: Account[]
  isLoading: boolean
  selectedAccountId: number | null
  selectedAccount: Account | null
  setSelectedAccountId: (id: number) => void
}

const AccountContext = React.createContext<AccountContextValue | null>(null)

export function AccountProvider({ children }: { children: React.ReactNode }) {
  const { data, isLoading } = useQuery({
    queryKey: ['accounts'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/accounts')
      if (error) throw error
      return data
    },
  })
  const accounts = React.useMemo(() => data ?? [], [data])

  const [selectedAccountId, setSelectedAccountIdState] = React.useState<number | null>(() => {
    const stored = localStorage.getItem(STORAGE_KEY)
    return stored ? Number(stored) : null
  })

  // every number on screen is account-scoped (PRD §6) — once accounts load,
  // fall back to the first active account if nothing valid is selected yet
  React.useEffect(() => {
    if (accounts.length === 0) return
    const stillValid = accounts.some((a) => a.id === selectedAccountId)
    if (!stillValid) {
      const fallback = accounts.find((a) => a.is_active) ?? accounts[0]
      setSelectedAccountIdState(fallback.id)
    }
  }, [accounts, selectedAccountId])

  const setSelectedAccountId = React.useCallback((id: number) => {
    setSelectedAccountIdState(id)
    localStorage.setItem(STORAGE_KEY, String(id))
  }, [])

  const selectedAccount = accounts.find((a) => a.id === selectedAccountId) ?? null

  return (
    <AccountContext.Provider value={{ accounts, isLoading, selectedAccountId, selectedAccount, setSelectedAccountId }}>
      {children}
    </AccountContext.Provider>
  )
}

export function useAccounts(): AccountContextValue {
  const ctx = React.useContext(AccountContext)
  if (!ctx) throw new Error('useAccounts must be used within an AccountProvider')
  return ctx
}

import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { queryClient } from '@/lib/query-client'
import { AccountProvider } from '@/lib/account-context'
import { AppShell } from '@/components/layout/AppShell'
import { DashboardPage } from '@/features/dashboard/DashboardPage'
import { TradesPage } from '@/features/trades/TradesPage'
import { TradeDetailPage } from '@/features/trades/TradeDetailPage'
import { EdgeReportPage } from '@/features/analytics/EdgeReportPage'
import { PlaybooksPage } from '@/features/playbooks/PlaybooksPage'
import { AccountHealthPage } from '@/features/accounts/AccountHealthPage'
import { ImportPage } from '@/features/imports/ImportPage'
import { PositionSizeCalculatorPage } from '@/features/calculator/PositionSizeCalculatorPage'

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AccountProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<AppShell />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/trades" element={<TradesPage />} />
              <Route path="/trades/:tradeId" element={<TradeDetailPage />} />
              <Route path="/import" element={<ImportPage />} />
              <Route path="/calculator" element={<PositionSizeCalculatorPage />} />
              <Route path="/analytics" element={<EdgeReportPage />} />
              <Route path="/playbooks" element={<PlaybooksPage />} />
              <Route path="/account-health" element={<AccountHealthPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AccountProvider>
    </QueryClientProvider>
  )
}

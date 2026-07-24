import * as React from 'react'
import { useTags, useTradeTags, useSetTradeTags } from '@/features/tags/api'
import { cn } from '@/lib/cn'

// PRD §5.2 mistake costing: tag a trade with what went wrong (moved stop,
// oversized, chased, revenge, no setup, ...) so the cumulative R/$ cost of
// each pattern shows up on the dashboard. Multi-select, replace-all on every
// toggle — same pattern as PlaybookChecklist's rule ticks.
export function MistakeTags({ tradeId }: { tradeId: number }) {
  const { data: allTags } = useTags()
  const { data: assigned } = useTradeTags(tradeId)
  const setTags = useSetTradeTags(tradeId)

  const [pending, setPending] = React.useState<Set<number>>(new Set())
  React.useEffect(() => {
    setPending(new Set((assigned ?? []).map((t) => t.id)))
  }, [assigned, tradeId])

  const mistakeTags = allTags?.filter((t) => t.kind === 'mistake') ?? []
  if (mistakeTags.length === 0) return null

  function toggle(tagId: number) {
    const next = new Set(pending)
    if (next.has(tagId)) next.delete(tagId)
    else next.add(tagId)
    setPending(next)
    setTags.mutate([...next])
  }

  return (
    <section className="flex flex-col gap-3 rounded-lg border border-hairline bg-surface p-4">
      <h2 className="text-sm font-medium text-ink">Mistakes</h2>
      <div className="flex flex-wrap gap-1.5">
        {mistakeTags.map((tag) => {
          const active = pending.has(tag.id)
          return (
            <button
              key={tag.id}
              onClick={() => toggle(tag.id)}
              aria-pressed={active}
              className={cn(
                'rounded-md border px-2 py-1 text-xs capitalize transition-colors',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                active ? 'border-loss/30 bg-loss/10 text-loss' : 'border-hairline-strong text-ink-secondary hover:text-ink',
              )}
            >
              {tag.name}
            </button>
          )
        })}
      </div>
    </section>
  )
}

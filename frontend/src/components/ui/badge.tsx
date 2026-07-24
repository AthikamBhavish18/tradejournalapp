import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/cn'

const badgeVariants = cva('inline-flex items-center rounded-md px-1.5 py-0.5 text-xs font-medium', {
  variants: {
    variant: {
      neutral: 'bg-surface text-ink-secondary border border-hairline',
      win: 'bg-win/10 text-win',
      loss: 'bg-loss/10 text-loss',
      accent: 'bg-accent/10 text-accent',
      muted: 'text-ink-muted',
    },
  },
  defaultVariants: { variant: 'neutral' },
})

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}

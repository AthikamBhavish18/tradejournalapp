import * as React from 'react'
import { cn } from '@/lib/cn'

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  /** Right-aligns and uses the mono/tabular figure style for price/qty fields. */
  numeric?: boolean
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, numeric, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'h-9 w-full rounded-md border border-hairline-strong bg-elevated px-3 text-sm text-ink',
        'placeholder:text-ink-muted',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
        'disabled:cursor-not-allowed disabled:opacity-50',
        numeric && 'font-price tabular-nums text-right',
        className,
      )}
      {...props}
    />
  ),
)
Input.displayName = 'Input'

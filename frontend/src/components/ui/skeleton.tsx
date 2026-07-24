import { cn } from '@/lib/cn'

// PRD §6: skeleton loaders, never spinners, on data views.
export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('animate-pulse rounded-md bg-surface', className)} {...props} />
}

import { cn } from '@/shared/utilities/cn'

export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'relative overflow-hidden rounded-md bg-muted',
        'before:absolute before:inset-0 before:-translate-x-full',
        // theme-adaptive shimmer: ink tint on light, light tint on dark (white/5 was invisible on light)
        'before:bg-gradient-to-r before:from-transparent before:via-foreground/[0.06] before:to-transparent',
        'before:animate-shimmer motion-reduce:before:hidden',
        className
      )}
      {...props}
    />
  )
}

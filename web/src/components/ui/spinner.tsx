import { cn } from "@/lib/utils";

const SIZES = { sm: "size-5", md: "size-9", lg: "size-14" } as const;

/** Brand spinner: a teal conic ring with a soft glow and a breathing core. */
export function Spinner({ size = "md", label = "Loading", className }: { size?: keyof typeof SIZES; label?: string; className?: string }) {
  return (
    <span role="status" aria-live="polite" className={cn("relative inline-grid shrink-0 place-items-center", SIZES[size], className)}>
      <span
        aria-hidden
        className="absolute inset-0 animate-spin rounded-full bg-[conic-gradient(from_0deg,transparent_0deg,var(--color-brand)_220deg,var(--color-accent-deep)_340deg,transparent_360deg)] [-webkit-mask:radial-gradient(farthest-side,transparent_calc(100%-3px),black_calc(100%-3px))] [mask:radial-gradient(farthest-side,transparent_calc(100%-3px),black_calc(100%-3px))] [animation-duration:900ms]"
      />
      <span aria-hidden className="absolute inset-0 rounded-full ring-[3px] ring-inset ring-brand/15" />
      <span aria-hidden className="size-[28%] animate-pulse rounded-full bg-brand" />
      <span className="sr-only">{label}</span>
    </span>
  );
}

/** Centered spinner with a caption, for whole-section loading. */
export function LoadingBlock({ label = "Loading", className }: { label?: string; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-3 py-16 text-sm text-muted-foreground", className)}>
      <Spinner size="lg" label={label} />
      <span aria-hidden>{label}…</span>
    </div>
  );
}

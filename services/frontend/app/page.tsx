import Link from 'next/link'
import { ArrowRight, ArrowUpRight, Database, MessagesSquare, Upload } from 'lucide-react'

// ── Landing · the entry identity (Aurora · light APP register) ───────────────────
// The front door. Establishes who the product is, then routes into the EXISTING
// flows — it adds no features and owns no data; every action lands on a page that
// already exists. Chromeless (no app sidebar): the shell appears once you step in.

// Flat geometric monogram (ascending bars) — the shared brand mark, no gradient/sparkle.
function BrandMark() {
  return (
    <div className="w-8 h-8 rounded-md bg-primary flex items-center justify-center shrink-0">
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
        <rect x="1.5" y="9" width="3" height="5.5" rx="1" fill="white" />
        <rect x="6.5" y="5.5" width="3" height="9" rx="1" fill="white" />
        <rect x="11.5" y="2" width="3" height="12.5" rx="1" fill="white" fillOpacity="0.8" />
      </svg>
    </div>
  )
}

export default function Home() {
  return (
    <main className="min-h-screen flex flex-col bg-background">
      {/* Masthead */}
      <header className="flex items-center justify-between px-6 sm:px-10 py-5 border-b border-border/50">
        <div className="flex items-center gap-2.5">
          <BrandMark />
          <span className="text-[15px] font-semibold text-foreground tracking-[-0.01em]">Analytics</span>
        </div>
        <Link
          href="/workspace"
          className="text-[12.5px] text-muted-foreground hover:text-foreground transition-colors"
        >
          Recent work
        </Link>
      </header>

      {/* Entry hall */}
      <div className="flex-1 flex flex-col justify-center">
        <div className="w-full max-w-[920px] mx-auto px-6 sm:px-10 py-16 sm:py-20">
          <p className="aurora-rise text-[12.5px] font-medium text-primary tracking-[-0.005em] mb-5">
            Executive intelligence platform
          </p>
          <h1 className="aurora-rise font-display text-foreground tracking-display leading-[1.04] text-balance
                         text-[clamp(2.4rem,5.5vw,4rem)] font-semibold max-w-[16ch]"
              style={{ transitionDelay: '60ms' }}>
            From your data to the decision.
          </h1>
          <p className="aurora-rise mt-5 text-[15px] sm:text-[16px] leading-relaxed text-muted-foreground max-w-[58ch]"
             style={{ transitionDelay: '120ms' }}>
            Connect a source and generate boardroom-ready dashboards, briefings, and decks —
            every number traced back to your data, with forecasting built in.
          </p>

          {/* Primary path — the AI Workspace leads; data entry is the supporting pair. */}
          <div className="aurora-rise mt-11 grid gap-3.5" style={{ transitionDelay: '180ms' }}>
            <Link
              href="/studio"
              className="group rounded-xl border border-border bg-card hover:border-primary/40 hover:bg-secondary/40
                         transition-colors p-6 sm:p-7 flex items-center gap-5"
            >
              <div className="w-12 h-12 rounded-xl bg-primary/10 border border-primary/15 grid place-items-center shrink-0">
                <MessagesSquare size={22} className="text-primary" />
              </div>
              <div className="min-w-0 flex-1">
                <h2 className="text-[16px] font-semibold text-foreground">Open the AI Workspace</h2>
                <p className="text-[13px] text-muted-foreground mt-1 leading-relaxed max-w-[52ch]">
                  Describe a goal in plain language — it builds a dashboard, deck, or memo you can
                  refine by talking.
                </p>
              </div>
              <span className="shrink-0 inline-flex items-center gap-1.5 text-[13px] font-medium text-primary">
                Start
                <ArrowRight size={16} className="transition-transform group-hover:translate-x-0.5" />
              </span>
            </Link>

            <div className="grid sm:grid-cols-2 gap-3.5">
              <EntryCard
                href="/data"
                icon={Database}
                title="Connect a data source"
                desc="Link a warehouse or database and model it into business entities."
              />
              <EntryCard
                href="/datasets"
                icon={Upload}
                title="Upload a dataset"
                desc="Drop a CSV, Excel, or JSON file to start in seconds."
              />
            </div>
          </div>
        </div>
      </div>

      <footer className="px-6 sm:px-10 py-5 border-t border-border/50">
        <p className="text-[11.5px] text-muted-foreground/60 max-w-[920px] mx-auto">
          AI-native business intelligence · grounded reasoning · Mamba SSM forecasting
        </p>
      </footer>
    </main>
  )
}

function EntryCard({
  href, icon: Icon, title, desc,
}: {
  href: string
  icon: React.ElementType
  title: string
  desc: string
}) {
  return (
    <Link
      href={href}
      className="group rounded-xl border border-border bg-card hover:border-primary/30 hover:bg-secondary/40
                 transition-colors p-5 flex flex-col gap-3"
    >
      <div className="flex items-start justify-between">
        <div className="w-9 h-9 rounded-lg bg-muted/50 grid place-items-center">
          <Icon size={16} className="text-foreground/70" />
        </div>
        <ArrowUpRight size={15} className="text-muted-foreground/30 group-hover:text-primary transition-colors" />
      </div>
      <div>
        <h3 className="text-[13.5px] font-semibold text-foreground">{title}</h3>
        <p className="text-[12px] text-muted-foreground mt-1 leading-relaxed">{desc}</p>
      </div>
    </Link>
  )
}

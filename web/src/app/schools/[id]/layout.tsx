"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { ArrowLeft, BarChart3, BookOpen, CircleHelp, Inbox, type LucideIcon, Settings, Settings2, Smartphone } from "lucide-react";
import { SchoolProvider, useSchool } from "@/components/school-context";
import { Badge } from "@/components/ui";
import { cn } from "@/lib/utils";

const NAV: { href: string; label: string; icon: LucideIcon; hint?: string }[] = [
  { href: "simulator", label: "Parent simulator", icon: Smartphone, hint: "Test as a parent" },
  { href: "inbox", label: "WhatsApp inbox", icon: Inbox },
  { href: "unanswered", label: "Unanswered", icon: CircleHelp },
  { href: "faqs", label: "FAQs", icon: BookOpen },
  { href: "settings", label: "Settings", icon: Settings2 },
  { href: "reports", label: "Reports", icon: BarChart3 },
];

function Shell({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>();
  const pathname = usePathname();
  const { school, staff, acting, setActing, error } = useSchool();

  return (
    <div className="min-h-screen lg:flex">
      <aside className="border-b border-border bg-white/70 backdrop-blur lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-72 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="p-5">
          <Link href="/" className="inline-flex items-center gap-1.5 rounded-md text-sm text-muted-foreground hover:text-ink">
            <ArrowLeft className="size-4" aria-hidden />
            All schools
          </Link>
          <div className="mt-4 font-display text-xl font-bold leading-tight tracking-tight">{school?.name ?? "…"}</div>
          {school && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              <Badge color={school.assistant_enabled ? "green" : "slate"}>{school.assistant_enabled ? "Assistant on" : "Assistant off"}</Badge>
              <Badge color={school.office_open_now ? "blue" : "slate"}>{school.office_open_now ? "Office open" : "Office closed"}</Badge>
            </div>
          )}
        </div>
        <nav aria-label="School" className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible">
          {NAV.map((n) => {
            const active = pathname.endsWith(`/${n.href}`);
            return (
              <Link
                key={n.href}
                href={`/schools/${id}/${n.href}`}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex shrink-0 items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-colors duration-150",
                  active ? "plastic font-medium text-ink [--t:var(--p-thu)]" : "text-ink-2 hover:bg-paper-2 hover:text-ink",
                )}
              >
                <n.icon className={cn("size-[18px]", active ? "text-emerald-800" : "text-muted-foreground")} aria-hidden />
                {n.label}
                {n.href === "unanswered" && school && school.counts.open_handoffs > 0 && (
                  <span className="ml-auto rounded-full bg-amber-500 px-2 text-xs font-semibold tabular-nums text-ink">{school.counts.open_handoffs}</span>
                )}
              </Link>
            );
          })}
        </nav>
        <div className="hidden border-t border-border p-5 lg:mt-auto lg:block">
          <label className="label" htmlFor="acting-as">
            Acting as (KidzCorner login)
          </label>
          <select id="acting-as" className="input" value={acting?.id ?? ""} onChange={(e) => setActing(e.target.value)}>
            {staff.length === 0 && <option value="">No staff yet</option>}
            {staff.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} · {s.role}
                {s.can_reply ? "" : " (no inbox access)"}
              </option>
            ))}
          </select>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">Used to test inbox permissions. Only the principal can turn questions into FAQs.</p>
          <Link href="/platform" className="mt-4 inline-flex items-center gap-2 rounded-md text-sm text-ink-2 hover:text-ink">
            <Settings className="size-4" aria-hidden />
            Platform settings
          </Link>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-4 py-8 sm:px-6 lg:px-10">
        <div className="mb-4 lg:hidden">
          <label className="label" htmlFor="acting-as-m">
            Acting as
          </label>
          <select id="acting-as-m" className="input" value={acting?.id ?? ""} onChange={(e) => setActing(e.target.value)}>
            {staff.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} · {s.role}
              </option>
            ))}
          </select>
        </div>
        <div className="mx-auto max-w-6xl">
          {error ? <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : children}
        </div>
      </main>
    </div>
  );
}

export default function SchoolLayout({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>();
  return (
    <SchoolProvider schoolId={id}>
      <Shell>{children}</Shell>
    </SchoolProvider>
  );
}

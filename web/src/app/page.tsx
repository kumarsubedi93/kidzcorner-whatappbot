"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  BellRing,
  BookOpenCheck,
  Bot,
  ChevronDown,
  ChevronRight,
  Clock,
  MessageCircleQuestion,
  Phone,
  Settings,
  ShieldCheck,
  Smartphone,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import { api, School } from "@/lib/api";
import { Empty } from "@/components/ui";
import { Button } from "@/components/ui/button";
import { LoadingBlock } from "@/components/ui/spinner";
import { ChatBubble } from "@/components/chat";
import { cn } from "@/lib/utils";

const PRODUCT = "KidzCorner WhatsApp AI Assistant";

export default function Home() {
  const [schools, setSchools] = useState<School[] | null>(null);
  const [error, setError] = useState("");

  const load = () =>
    api<School[]>("schools")
      .then((s) => {
        setSchools(s);
        setError("");
      })
      .catch((e) => setError(e.message));

  useEffect(() => {
    load();
  }, []);

  const first = schools?.[0];

  return (
    <div className="flex min-h-screen flex-col">
      {/* ---------------- Hero: the KidzCorner banner ---------------- */}
      <section className="on-brand relative isolate overflow-hidden bg-brand text-white">
        <Waves />
        <header className="relative mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-5 sm:px-6 lg:px-8">
          <Link href="/" className="flex min-w-0 items-center gap-3 rounded-md">
            <Image src="/brand/kidzcorner-logo-white.png" alt="KidzCorner" width={102} height={91} priority className="h-12 w-auto" />
            <span className="hidden border-l border-white/50 pl-3 font-display text-xl font-bold leading-tight sm:block">
              WhatsApp AI Assistant
            </span>
          </Link>
          <Button asChild variant="secondary" className="text-emerald-800">
            <Link href="/platform">
              <Settings aria-hidden />
              <span className="hidden sm:inline">Platform settings</span>
              <span className="sr-only sm:hidden">Platform settings</span>
            </Link>
          </Button>
        </header>

        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 pb-20 pt-6 sm:px-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:px-8 lg:pb-24 lg:pt-10">
          <div className="min-w-0">
            <h1 className="max-w-[14ch] font-display text-[clamp(2.4rem,4.8vw,3.75rem)] font-bold leading-[1.08] tracking-tight text-white">
              {PRODUCT}
            </h1>
            <p className="mt-5 max-w-[34ch] text-xl font-bold leading-snug text-white">
              Every parent question, answered from your school&apos;s approved FAQs.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              {first ? (
                <Button asChild size="lg" variant="secondary" className="text-emerald-800">
                  <Link href={`/schools/${first.id}/simulator`}>Try the parent simulator</Link>
                </Button>
              ) : (
                <Button size="lg" variant="secondary" className="text-emerald-800" disabled aria-busy={schools === null && !error}>
                  Try the parent simulator
                </Button>
              )}
              <Button asChild size="lg" className="bg-emerald-800 shadow-none hover:bg-emerald-900">
                <a href="#architecture">See how it works</a>
              </Button>
            </div>
          </div>

          <BannerCard />
        </div>
      </section>

      <main className="flex-1">
        {/* ---------------- Architecture ---------------- */}
        <section id="architecture" className="mx-auto max-w-6xl scroll-mt-6 px-4 py-20 sm:px-6 lg:px-8">
          <h2 className="font-display text-3xl font-bold tracking-tight">How it works for each school</h2>
          <p className="mt-3 max-w-[60ch] text-ink-2">
            Every school has its own WhatsApp number, FAQs and staff. The assistant only ever answers from that school&apos;s approved
            information.
          </p>
          <Architecture schools={schools} />
        </section>

        {/* ---------------- Live demo ---------------- */}
        <section id="schools" className="bg-paper-2/70 py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <h2 className="font-display text-3xl font-bold tracking-tight">Try a live demo</h2>
              <p className="text-sm text-muted-foreground">Pick a school, then chat as a parent or reply as staff.</p>
            </div>

            {error && (
              <div role="alert" className="mt-6 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
              </div>
            )}
            {schools === null && !error && <LoadingBlock label="Loading schools" />}
            {schools?.length === 0 && (
              <div className="mt-6">
                <Empty title="No schools yet" hint="Run  flask --app wsgi seed-demo  for demo data." />
              </div>
            )}

            {!!schools?.length && (
              <ul className="mt-6 grid gap-4 sm:grid-cols-2">
                {schools.map((s) => (
                  <li key={s.id} className="min-w-0">
                    <Link
                      href={`/schools/${s.id}/simulator`}
                      className="group flex h-full flex-col rounded-lg border border-border bg-card p-6 shadow-card transition-[transform,box-shadow] duration-200 ease-out hover:-translate-y-0.5 hover:shadow-lift"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <h3 className="font-display text-xl font-semibold group-hover:text-emerald-800">{s.name}</h3>
                        <ChevronRight className="mt-1 size-5 shrink-0 text-muted-foreground transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden />
                      </div>
                      <p className="mt-1 flex items-center gap-1.5 font-mono text-sm text-ink-2">
                        <Phone className="size-3.5" aria-hidden />
                        {s.whatsapp.display_number || "No WhatsApp number yet"}
                      </p>

                      <dl className="mt-6 grid grid-cols-3 gap-3 border-t border-border pt-4 text-sm">
                        <div>
                          <dt className="text-muted-foreground">FAQs</dt>
                          <dd className="mt-0.5 font-medium tabular-nums">{s.counts.faqs}</dd>
                        </div>
                        <div>
                          <dt className="text-muted-foreground">Waiting</dt>
                          <dd className={cn("mt-0.5 flex items-center gap-1 font-medium tabular-nums", s.counts.open_handoffs > 0 && "text-amber-700")}>
                            {s.counts.open_handoffs > 0 && <MessageCircleQuestion className="size-3.5" aria-hidden />}
                            {s.counts.open_handoffs > 0 ? `${s.counts.open_handoffs} for staff` : "None"}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-muted-foreground">Office</dt>
                          <dd className="mt-0.5 flex items-center gap-1 font-medium">
                            <Clock className="size-3.5" aria-hidden />
                            {s.office_open_now ? "Open" : "Closed"}
                          </dd>
                        </div>
                      </dl>
                      <p className={cn("mt-4 text-sm", s.assistant_enabled ? "text-emerald-700" : "text-muted-foreground")}>
                        {s.assistant_enabled ? "Assistant on" : "Assistant off"}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-6 sm:px-6 lg:px-8">
          <Image src="/brand/kidzcorner-logo-teal.png" alt="KidzCorner" width={102} height={91} className="h-9 w-auto" />
          <span className="font-display text-sm font-semibold text-ink">{PRODUCT}</span>
        </div>
      </footer>
    </div>
  );
}

/* ------------------------------------------------------------------ */

/** The flowing lines from the KidzCorner banner, drawn as SVG. */
function Waves() {
  const paths = Array.from({ length: 9 }, (_, i) => {
    const y = -120 + i * 110;
    return `M-100 ${y} C 150 ${y + 160}, 300 ${y - 60}, 520 ${y + 120} S 900 ${y + 40}, 1100 ${y + 260} S 1500 ${y + 120}, 1700 ${y + 300}`;
  });
  return (
    <svg aria-hidden className="pointer-events-none absolute inset-0 -z-10 h-full w-full" viewBox="0 0 1600 800" preserveAspectRatio="xMidYMid slice" fill="none">
      {paths.map((d, i) => (
        <path key={i} d={d} stroke="var(--color-brand-wave)" strokeWidth="26" strokeLinecap="round" />
      ))}
    </svg>
  );
}

/** Glass card with the children, plus a parent chat answered by the assistant. */
function BannerCard() {
  return (
    <div className="relative mx-auto w-full max-w-[480px] lg:mr-0">
      <div className="relative h-[400px] overflow-hidden rounded-[28px] bg-white/20 ring-1 ring-white/30 backdrop-blur-[2px] sm:h-[440px]">
        <span className="absolute left-8 top-10 h-px w-24 bg-white/60" aria-hidden />
        <span className="absolute left-8 top-10 h-24 w-px bg-white/60" aria-hidden />
        <Image
          src="/brand/kids.png"
          alt="Four smiling children"
          width={311}
          height={305}
          priority
          className="absolute bottom-0 right-4 h-[78%] w-auto max-w-none object-contain sm:right-8"
        />
      </div>

      <span className="absolute -right-3 top-8 grid size-16 place-items-center rounded-full bg-white shadow-lift sm:-right-6 sm:size-20" aria-hidden>
        <ShieldCheck className="size-7 text-emerald-700 sm:size-8" />
      </span>
      <span className="absolute -left-3 top-16 grid size-14 place-items-center rounded-full bg-white shadow-lift sm:-left-6 sm:size-16" aria-hidden>
        <Bot className="size-6 text-emerald-700 sm:size-7" />
      </span>

      <div className="absolute -bottom-8 left-2 w-[min(300px,86%)] space-y-2 rounded-[22px] bg-white p-3 text-ink shadow-lift sm:-left-10">
        <ChatBubble side="out" who="parent" name="Asha Gurung" showAvatar={false}>
          What are the school timings?
        </ChatBubble>
        <ChatBubble side="in" who="assistant" status={<span>Answered from FAQs</span>}>
          Classes are held from 9:00 AM to 3:30 PM, Sunday to Friday.
        </ChatBubble>
      </div>
    </div>
  );
}

/* ---------------- Architecture diagram ---------------- */

function Node({ icon: Icon, title, text, tone = "plain" }: { icon: LucideIcon; title: string; text: string; tone?: "plain" | "brand" }) {
  return (
    <div
      className={cn(
        "relative flex min-w-0 flex-col gap-2 rounded-lg p-5 lg:self-center",
        tone === "brand" ? "bg-emerald-800 text-white shadow-lift" : "border border-border bg-card shadow-card",
      )}
    >
      <span className={cn("grid size-10 place-items-center rounded-full", tone === "brand" ? "bg-white/15" : "bg-paper-3")}>
        <Icon className={cn("size-5", tone === "brand" ? "text-white" : "text-emerald-800")} aria-hidden />
      </span>
      <h3 className="font-display text-base font-semibold">{title}</h3>
      <p className={cn("text-sm leading-relaxed", tone === "brand" ? "text-white/90" : "text-ink-2")}>{text}</p>
    </div>
  );
}

function Arrow() {
  return (
    <div className="flex items-center justify-center text-emerald-600" aria-hidden>
      <ChevronDown className="size-6 lg:hidden" />
      <svg className="hidden h-6 w-10 lg:block" viewBox="0 0 40 24" fill="none">
        <path d="M2 12h32m-7-7 7 7-7 7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  );
}

const OUTCOMES = [
  { icon: BookOpenCheck, title: "Approved answer found", text: "Replies to the parent on WhatsApp right away.", dot: "bg-emerald-600" },
  { icon: UserRound, title: "No approved answer", text: "Goes to the staff inbox in KidzCorner. The staff reply is sent back on WhatsApp.", dot: "bg-amber-500" },
  { icon: BellRing, title: "Urgent message", text: "Sent to staff immediately and never answered by AI.", dot: "bg-red-500" },
];

function Architecture({ schools }: { schools: School[] | null }) {
  return (
    <div className="mt-10" role="figure" aria-label="How a parent's WhatsApp message is handled for one school">
      <div className="grid items-stretch gap-3 lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1.15fr)_auto_minmax(0,1.3fr)]">
        <Node icon={Smartphone} title="Parent" text="Sends a text or voice note to the school on WhatsApp." />
        <Arrow />
        <Node icon={Phone} title="School's WhatsApp number" text="Each school has its own number. Meta's WhatsApp Cloud API delivers the message." />
        <Arrow />
        <Node
          icon={Bot}
          title="AI Assistant"
          text="Identifies the school from the number, then checks only that school's approved FAQs."
          tone="brand"
        />

        {/* branch */}
        <div className="flex items-center justify-center text-emerald-600" aria-hidden>
          <ChevronDown className="size-6 lg:hidden" />
          <svg className="hidden h-full min-h-[220px] w-12 lg:block" viewBox="0 0 48 220" preserveAspectRatio="none" fill="none">
            <path d="M0 110 C 24 110, 20 36, 46 36" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
            <path d="M0 110 H 46" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
            <path d="M0 110 C 24 110, 20 184, 46 184" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
        </div>

        <ul className="flex flex-col justify-between gap-3">
          {OUTCOMES.map((o) => (
            <li key={o.title} className="flex items-start gap-3 rounded-lg border border-border bg-card p-4 shadow-card">
              <span className="relative mt-0.5 grid size-9 shrink-0 place-items-center rounded-full bg-paper-3">
                <o.icon className="size-[18px] text-emerald-800" aria-hidden />
                <span className={cn("absolute -right-0.5 -top-0.5 size-2.5 rounded-full ring-2 ring-white", o.dot)} aria-hidden />
              </span>
              <div className="min-w-0">
                <h3 className="font-display text-sm font-semibold">{o.title}</h3>
                <p className="mt-0.5 text-sm leading-relaxed text-ink-2">{o.text}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      {/* Per-school isolation, from the live data */}
      <div className="mt-8 rounded-lg border border-dashed border-emerald-300 bg-paper-2/60 p-5">
        <h3 className="font-display text-base font-semibold">One assistant, kept separate for every school</h3>
        {schools === null ? (
          <div className="flex justify-center py-6">
            <LoadingBlock label="Loading schools" className="py-2" />
          </div>
        ) : (
          <ul className="mt-4 grid gap-3 md:grid-cols-2">
            {schools.map((s) => (
              <li key={s.id} className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-2 rounded-md bg-white p-3 text-sm shadow-card">
                <span className="font-mono text-ink-2">{s.whatsapp.display_number || "No number"}</span>
                <ChevronRight className="size-4 text-emerald-600" aria-hidden />
                <span className="font-semibold">{s.name}</span>
                <span className="ml-auto text-muted-foreground">
                  {s.counts.faqs} FAQs, own staff
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

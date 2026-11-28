"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { BookOpenCheck, ChevronRight, Clock, MessageCircleQuestion, MessagesSquare, Phone, Settings, Siren, UserRound } from "lucide-react";
import { api, School } from "@/lib/api";
import { Empty } from "@/components/ui";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const STEPS = [
  {
    icon: BookOpenCheck,
    title: "Answered",
    text: "When an approved FAQ matches, the assistant replies on WhatsApp.",
    tint: "[--t:var(--p-thu)]",
  },
  {
    icon: UserRound,
    title: "Passed to staff",
    text: "No approved answer? The question lands in the school's inbox.",
    tint: "[--t:var(--p-wed)]",
  },
  {
    icon: Siren,
    title: "Urgent",
    text: "Urgent messages reach staff at once and are never answered by AI.",
    tint: "[--t:var(--p-fri)]",
  },
];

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
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-5 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5 rounded-md font-display text-lg font-bold tracking-tight">
          <span className="plastic grid size-9 place-items-center rounded-[10px] [--t:var(--p-thu)]">
            <MessagesSquare className="size-[18px] text-emerald-800" aria-hidden />
          </span>
          School WhatsApp Assistant
        </Link>
        <Button asChild variant="secondary">
          <Link href="/platform">
            <Settings aria-hidden />
            <span className="hidden sm:inline">Platform settings</span>
            <span className="sr-only sm:hidden">Platform settings</span>
          </Link>
        </Button>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="relative">
          <div className="window-light" aria-hidden />
          <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 pb-20 pt-10 sm:px-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:px-8 lg:pb-28 lg:pt-16">
            <div className="min-w-0">
              <h1 className="max-w-[15ch] text-[clamp(2.5rem,5vw,4rem)] leading-[1.02]">Every parent question, answered from your FAQs.</h1>
              <p className="mt-5 max-w-[42ch] text-lg text-ink-2">Anything unknown or urgent goes straight to school staff.</p>
              <div className="mt-8 flex flex-wrap gap-3">
                {first ? (
                  <Button asChild size="lg">
                    <Link href={`/schools/${first.id}/simulator`}>Try the parent simulator</Link>
                  </Button>
                ) : (
                  <Button size="lg" disabled aria-busy={schools === null && !error}>
                    Try the parent simulator
                  </Button>
                )}
                <Button asChild size="lg" variant="secondary">
                  <a href="#schools">See demo schools</a>
                </Button>
              </div>
            </div>

            <ChatDemo />
          </div>
        </section>

        {/* How a message is handled */}
        <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
          <h2 className="text-3xl">How a message is handled</h2>
          <ol className="mt-8 grid gap-4 md:grid-cols-3">
            {STEPS.map((s, i) => (
              <li key={s.title} className={cn("plastic flex min-h-52 flex-col p-6", s.tint)}>
                <span className="font-display text-6xl font-bold leading-none text-ink/20">{i + 1}</span>
                <h3 className="mt-auto flex items-center gap-2 pt-8 text-xl">
                  <s.icon className="size-5 shrink-0 text-ink-2" aria-hidden />
                  {s.title}
                </h3>
                <p className="mt-2 text-ink-2">{s.text}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* Demo schools */}
        <section id="schools" className="mx-auto max-w-6xl scroll-mt-6 px-4 pb-24 pt-8 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 className="text-3xl">Demo schools</h2>
            <p className="text-sm text-muted-foreground">Open one to test as a parent or as staff.</p>
          </div>

          {error && (
            <div role="alert" className="mt-6 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            {schools === null && !error && [0, 1].map((k) => <div key={k} className="h-40 animate-pulse rounded-lg bg-paper-3/60" aria-hidden />)}
          </div>
          {schools === null && !error && <p className="sr-only">Loading…</p>}
          {schools?.length === 0 && <Empty title="No schools yet" hint="Run  flask --app wsgi seed-demo  for demo data." />}

          {!!schools?.length && (
            <ul className="grid gap-4 sm:grid-cols-2">
              {schools.map((s) => (
                <li key={s.id} className="min-w-0">
                  <Link
                    href={`/schools/${s.id}/simulator`}
                    className="group flex h-full flex-col rounded-lg border border-border bg-card p-6 shadow-card transition-[transform,box-shadow] duration-200 ease-out hover:-translate-y-0.5 hover:shadow-lift"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="text-xl group-hover:text-emerald-800">{s.name}</h3>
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
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-muted-foreground sm:px-6 lg:px-8">
          <span className="font-display font-bold text-ink">School WhatsApp Assistant</span>
          <span>Demo version</span>
        </div>
      </footer>
    </div>
  );
}

/** The signature: a parent's chat, one question answered from an approved FAQ, one handed to staff. */
function ChatDemo() {
  return (
    <div className="plastic relative mx-auto w-full max-w-[520px] p-4 sm:p-6 [--t:var(--p-thu)]" aria-label="Example parent conversation">
      <div className="overflow-hidden rounded-[18px] bg-white shadow-lift">
        <div className="flex items-center gap-3 bg-wa-head px-4 py-3 text-white">
          <span className="grid size-9 place-items-center rounded-full bg-white/15">
            <MessagesSquare className="size-[18px]" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-semibold leading-tight">Green Valley Academy</p>
            <p className="font-mono text-xs text-white/75">+977 980-0000002</p>
          </div>
        </div>
        <div className="chat-bg space-y-2.5 px-4 py-5 text-sm">
          <Bubble side="parent" time="07:42">What are the school timings?</Bubble>
          <Bubble side="bot" time="07:42">Classes are held from 9:00 AM to 3:30 PM, Sunday to Friday.</Bubble>
          <Bubble side="parent" time="07:44">Do you have a swimming pool?</Bubble>
          <div className="flex justify-center pt-1">
            <span className="rounded-full bg-wa-note px-3 py-1 text-xs text-ink-2 shadow-sm">No approved answer, sent to staff</span>
          </div>
        </div>
      </div>
      <div className="stamp absolute -bottom-4 right-6 bg-white/90 px-3 py-1.5 text-xs font-medium shadow-card sm:right-10">
        Passed to staff 07:44
      </div>
    </div>
  );
}

function Bubble({ side, time, children }: { side: "parent" | "bot"; time: string; children: React.ReactNode }) {
  const mine = side === "parent";
  return (
    <div className={cn("flex", mine ? "justify-end" : "justify-start")}>
      <div className={cn("max-w-[80%] rounded-lg px-3 py-2 leading-snug shadow-sm", mine ? "bg-wa-out" : "bg-white")}>
        {!mine && <p className="mb-0.5 text-xs font-semibold text-emerald-700">Assistant</p>}
        <p>{children}</p>
        <p className="mt-1 text-right font-mono text-[11px] text-muted-foreground">{time}</p>
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { api, REASON_LABELS } from "@/lib/api";
import { useSchool } from "@/components/school-context";
import { LoadingBlock } from "@/components/ui/spinner";
import { TriangleAlert } from "lucide-react";
import { PageHeader } from "@/components/ui";

interface Report {
  days: number;
  total_questions: number;
  answered_by_assistant: number;
  small_talk: number;
  passed_to_staff: number;
  urgent: number;
  handoffs_by_reason: Record<string, number>;
  top_topics: { topic: string; count: number }[];
  per_day: { date: string; questions: number }[];
  conversations: number;
}

const RANGES = [7, 30, 90];

export default function ReportsPage() {
  const { school } = useSchool();
  const [days, setDays] = useState(30);
  const [r, setR] = useState<Report | null>(null);
  const [showTable, setShowTable] = useState(false);

  useEffect(() => {
    if (school) api<Report>(`schools/${school.id}/reports?days=${days}`).then(setR).catch(() => setR(null));
  }, [school, days]);

  const answeredPct = r && r.total_questions ? Math.round((r.answered_by_assistant / r.total_questions) * 100) : 0;
  const maxDay = Math.max(1, ...(r?.per_day.map((d) => d.questions) ?? [1]));
  const maxTopic = Math.max(1, ...(r?.top_topics.map((t) => t.count) ?? [1]));
  const reasons = Object.entries(r?.handoffs_by_reason ?? {}).sort((a, b) => b[1] - a[1]);
  const maxReason = Math.max(1, ...reasons.map(([, c]) => c));

  return (
    <div className="max-w-5xl">
      <PageHeader
        title="Reports"
        subtitle="How many questions parents asked, what about, and how many went to staff."
        actions={
          <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
            {RANGES.map((d) => (
              <button key={d} onClick={() => setDays(d)} className={`rounded-md px-3 py-1.5 text-sm ${days === d ? "bg-white font-medium shadow-sm" : "text-slate-600"}`}>
                {d} days
              </button>
            ))}
          </div>
        }
      />
      {!r ? (
        <LoadingBlock label="Loading reports" />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Tile label="Questions received" value={r.total_questions} note={`${r.conversations} parent chats`} />
            <Tile label="Answered by assistant" value={r.answered_by_assistant} note={`${answeredPct}% of questions`} />
            <Tile label="Passed to staff" value={r.passed_to_staff} note="unanswered + urgent" />
            <Tile label="Urgent" value={r.urgent} note="sent to staff immediately" alert={r.urgent > 0} />
          </div>

          <div className="card p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-semibold">Questions per day</h2>
              <button className="text-xs text-emerald-700 hover:underline" onClick={() => setShowTable(!showTable)}>
                {showTable ? "Show chart" : "Show table"}
              </button>
            </div>
            {showTable ? (
              <div className="max-h-72 overflow-y-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-xs text-slate-500">
                      <th className="pb-2 font-medium">Date</th>
                      <th className="pb-2 text-right font-medium">Questions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums">
                    {r.per_day.map((d) => (
                      <tr key={d.date}>
                        <td className="py-1.5">{d.date}</td>
                        <td className="py-1.5 text-right">{d.questions}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div>
                <div className="flex h-48 items-end gap-[2px] border-b border-slate-200">
                  {r.per_day.map((d) => (
                    <div key={d.date} className="group relative flex h-full flex-1 items-end justify-center">
                      <div
                        className="w-full max-w-[18px] rounded-t-[4px] bg-emerald-600 transition group-hover:bg-emerald-700"
                        style={{ height: `${(d.questions / maxDay) * 100}%`, minHeight: d.questions ? 3 : 0 }}
                      />
                      <div className="pointer-events-none absolute bottom-full z-10 mb-1 hidden whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-xs text-white shadow group-hover:block">
                        {new Date(d.date).toLocaleDateString(undefined, { month: "short", day: "numeric" })}: <b>{d.questions}</b>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="mt-1.5 flex justify-between text-[11px] text-slate-400">
                  <span>{r.per_day[0]?.date}</span>
                  <span>peak {maxDay === 1 && !r.total_questions ? 0 : maxDay}/day</span>
                  <span>{r.per_day[r.per_day.length - 1]?.date}</span>
                </div>
              </div>
            )}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <BarList title="Most-asked topics" empty="No topics yet" rows={r.top_topics.map((t) => [t.topic, t.count])} max={maxTopic} />
            <BarList title="Why questions went to staff" empty="Nothing passed to staff" rows={reasons.map(([k, c]) => [REASON_LABELS[k] ?? k, c])} max={maxReason} />
          </div>
        </div>
      )}
    </div>
  );
}

function Tile({ label, value, note, alert }: { label: string; value: number; note: string; alert?: boolean }) {
  return (
    <div className="card p-4">
      <div className="text-sm font-medium text-slate-500">{label}</div>
      <div className="mt-1 font-display text-4xl font-bold tabular-nums tracking-tight">{value}</div>
      <div className={`mt-1 flex items-center gap-1 text-xs ${alert ? "font-medium text-red-600" : "text-slate-500"}`}>
        {alert ? <TriangleAlert className="size-3.5" aria-hidden /> : null}
        {note}
      </div>
    </div>
  );
}

function BarList({ title, rows, max, empty }: { title: string; rows: [string, number][]; max: number; empty: string }) {
  return (
    <div className="card p-5">
      <h2 className="mb-4 font-semibold">{title}</h2>
      {rows.length === 0 ? (
        <p className="text-sm text-slate-500">{empty}</p>
      ) : (
        <ul className="space-y-2.5">
          {rows.map(([label, count]) => (
            <li key={label} className="group" title={`${label}: ${count}`}>
              <div className="mb-1 flex justify-between text-sm">
                <span className="capitalize text-slate-700">{label}</span>
                <span className="tabular-nums text-slate-500">{count}</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100">
                <div className="h-2 rounded-full bg-emerald-600 group-hover:bg-emerald-700" style={{ width: `${(count / max) * 100}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

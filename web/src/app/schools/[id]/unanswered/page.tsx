"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, Handoff, REASON_LABELS, timeAgo } from "@/lib/api";
import { useSchool } from "@/components/school-context";
import { Badge, Empty, PageHeader } from "@/components/ui";
import { useToast } from "@/components/toast";
import { LoadingBlock } from "@/components/ui/spinner";

const TABS = [
  { key: "unanswered", status: "open,replied", label: "Unanswered" },
  { key: "urgent", status: "open,replied", label: "Urgent" },
  { key: "unanswered", status: "converted,dismissed", label: "Done" },
];

export default function UnansweredPage() {
  const { school, acting, reload } = useSchool();
  const toast = useToast();
  const [tab, setTab] = useState(0);
  const [items, setItems] = useState<Handoff[] | null>(null);
  const [editing, setEditing] = useState<string>("");
  const [form, setForm] = useState({ question: "", answer: "", keywords: "", topic: "" });

  const load = useCallback(async () => {
    if (!school) return;
    const t = TABS[tab];
    setItems(await api<Handoff[]>(`schools/${school.id}/handoffs?kind=${t.key}&status=${t.status}`));
  }, [school, tab]);

  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, [load]); // eslint-disable-line react-hooks/exhaustive-deps

  function startConvert(h: Handoff) {
    setEditing(h.id);
    setForm({ question: h.question, answer: "", keywords: "", topic: h.topic ?? "" });
  }

  async function convert(h: Handoff) {
    try {
      await api(`handoffs/${h.id}/convert`, { body: form, staff: acting?.id });
      toast("Added as a new FAQ. The assistant uses it right away.");
      setEditing("");
      load();
      reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  async function dismiss(h: Handoff) {
    await api(`handoffs/${h.id}/dismiss`, { method: "POST", body: {} });
    load();
    reload();
  }

  const isPrincipal = acting?.role === "principal";

  return (
    <div className="max-w-4xl">
      <PageHeader
        title="Unanswered questions"
        subtitle="Questions the assistant could not answer from approved FAQs. The principal can turn them into new FAQs."
      />
      <div className="mb-4 flex gap-1 rounded-lg bg-slate-100 p-1 sm:w-fit">
        {TABS.map((t, i) => (
          <button key={t.label} onClick={() => setTab(i)} className={`rounded-md px-3 py-1.5 text-sm ${tab === i ? "bg-white font-medium shadow-sm" : "text-slate-600"}`}>
            {t.label}
          </button>
        ))}
      </div>
      {!isPrincipal && tab === 0 && (
        <div className="mb-4 rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-sm text-sky-800">
          You are acting as <b>{acting?.name ?? "nobody"}</b>. Switch to the principal (sidebar) to create FAQs.
        </div>
      )}

      {items === null && <LoadingBlock label="Loading questions" />}
      {items?.length === 0 && <Empty title="Nothing here" hint="Questions the assistant can't answer will show up here." />}
      <ul className="space-y-3">
        {items?.map((h) => (
          <li key={h.id} className="card p-4">
            <div className="flex flex-wrap items-start gap-3">
              <div className="min-w-0 flex-1">
                <p className="font-medium">“{h.question}”</p>
                <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <Badge color={h.priority === "urgent" ? "red" : "amber"}>
                    {REASON_LABELS[h.reason] ?? h.reason}
                    {h.urgent_category ? ` · ${h.urgent_category}` : ""}
                  </Badge>
                  {h.topic && <Badge>{h.topic}</Badge>}
                  <Badge color={h.status === "open" ? "amber" : h.status === "converted" ? "green" : "slate"}>{h.status}</Badge>
                  <span>
                    {h.parent_name || `+${h.parent_phone}`} · {timeAgo(h.created_at)}
                  </span>
                  <Link href={`/schools/${school?.id}/inbox`} className="text-emerald-700 hover:underline">
                    open inbox →
                  </Link>
                </div>
              </div>
              {tab !== 2 && editing !== h.id && (
                <div className="flex gap-2">
                  {h.priority !== "urgent" && (
                    <button className="btn-primary" disabled={!isPrincipal} onClick={() => startConvert(h)} title={isPrincipal ? "" : "Principal only"}>
                      Make FAQ
                    </button>
                  )}
                  <button className="btn-secondary" onClick={() => dismiss(h)}>
                    Dismiss
                  </button>
                </div>
              )}
            </div>
            {editing === h.id && (
              <div className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="label">Question</label>
                  <input className="input" value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} />
                </div>
                <div className="sm:col-span-2">
                  <label className="label">Approved answer</label>
                  <textarea className="input min-h-[90px]" value={form.answer} onChange={(e) => setForm({ ...form, answer: e.target.value })} autoFocus />
                </div>
                <div>
                  <label className="label">Keywords (comma separated)</label>
                  <input className="input" value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} />
                </div>
                <div>
                  <label className="label">Topic</label>
                  <input className="input" value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} placeholder="e.g. facilities" />
                </div>
                <div className="flex justify-end gap-2 sm:col-span-2">
                  <button className="btn-secondary" onClick={() => setEditing("")}>
                    Cancel
                  </button>
                  <button className="btn-primary" disabled={!form.answer.trim()} onClick={() => convert(h)}>
                    Save as FAQ
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

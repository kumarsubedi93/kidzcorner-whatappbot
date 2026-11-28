"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { api, Faq } from "@/lib/api";
import { useSchool } from "@/components/school-context";
import { Badge, Empty, PageHeader, Toggle } from "@/components/ui";
import { useToast } from "@/components/toast";
import { LoadingBlock } from "@/components/ui/spinner";

const BLANK = { question: "", answer: "", keywords: "", topic: "general", enabled: true };

export default function FaqsPage() {
  const { school, reload } = useSchool();
  const toast = useToast();
  const [faqs, setFaqs] = useState<Faq[] | null>(null);
  const [editing, setEditing] = useState<string | "new" | "">("");
  const [form, setForm] = useState(BLANK);
  const [q, setQ] = useState("");

  const load = useCallback(async () => {
    if (school) setFaqs(await api<Faq[]>(`schools/${school.id}/faqs`));
  }, [school]);

  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, [load]); // eslint-disable-line react-hooks/exhaustive-deps

  const shown = useMemo(() => {
    const term = q.toLowerCase();
    return (faqs ?? []).filter((f) => !term || `${f.question} ${f.answer} ${f.keywords} ${f.topic}`.toLowerCase().includes(term));
  }, [faqs, q]);

  async function save() {
    if (!school) return;
    try {
      if (editing === "new") await api(`schools/${school.id}/faqs`, { body: form });
      else await api(`faqs/${editing}`, { method: "PUT", body: form });
      toast("FAQ saved. The assistant uses it right away.");
      setEditing("");
      load();
      reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  async function toggle(f: Faq) {
    await api(`faqs/${f.id}`, { method: "PUT", body: { enabled: !f.enabled } });
    load();
  }

  async function remove(f: Faq) {
    if (!confirm(`Delete this FAQ?\n\n${f.question}`)) return;
    await api(`faqs/${f.id}`, { method: "DELETE" });
    load();
    reload();
  }

  const editor = (
    <div className="card mb-4 grid gap-3 p-4 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <label className="label">Question</label>
        <input className="input" value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} autoFocus />
      </div>
      <div className="sm:col-span-2">
        <label className="label">Approved answer</label>
        <textarea className="input min-h-[100px]" value={form.answer} onChange={(e) => setForm({ ...form, answer: e.target.value })} />
        <p className="mt-1 text-xs text-slate-500">The assistant only uses this text. It may translate it to the parent&apos;s language but never adds facts.</p>
      </div>
      <div>
        <label className="label">Keywords (comma separated)</label>
        <input className="input" value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} placeholder="fee, fees, payment, due" />
      </div>
      <div>
        <label className="label">Topic</label>
        <input className="input" value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} placeholder="fees" />
      </div>
      <div className="flex items-center justify-between sm:col-span-2">
        <Toggle checked={form.enabled} onChange={(v) => setForm({ ...form, enabled: v })} label="Enabled" />
        <div className="flex gap-2">
          <button className="btn-secondary" onClick={() => setEditing("")}>
            Cancel
          </button>
          <button className="btn-primary" onClick={save} disabled={!form.question.trim() || !form.answer.trim()}>
            Save FAQ
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="max-w-4xl">
      <PageHeader
        title="FAQs"
        subtitle="The only information the assistant is allowed to use. Changes go live immediately (always within one minute)."
        actions={
          <button
            className="btn-primary"
            onClick={() => {
              setForm(BLANK);
              setEditing("new");
            }}
          >
            + Add FAQ
          </button>
        }
      />
      <input className="input mb-4" placeholder="Search FAQs…" value={q} onChange={(e) => setQ(e.target.value)} />
      {editing === "new" && editor}
      {faqs === null && <LoadingBlock label="Loading FAQs" />}
      {faqs?.length === 0 && editing !== "new" && <Empty title="No FAQs yet" hint="Add the questions parents ask most: timings, fees, holidays, transport…" />}
      <ul className="space-y-3">
        {shown.map((f) =>
          editing === f.id ? (
            <li key={f.id}>{editor}</li>
          ) : (
            <li key={f.id} className={`card p-4 ${f.enabled ? "" : "opacity-60"}`}>
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-medium">{f.question}</h3>
                    <Badge color="blue">{f.topic}</Badge>
                    {!f.enabled && <Badge>disabled</Badge>}
                  </div>
                  <p className="mt-1.5 whitespace-pre-wrap text-sm text-slate-600">{f.answer}</p>
                  {f.keywords && <p className="mt-2 text-xs text-slate-400">keywords: {f.keywords}</p>}
                </div>
                <div className="flex shrink-0 flex-col items-end gap-2">
                  <Toggle checked={f.enabled} onChange={() => toggle(f)} />
                  <div className="flex gap-1">
                    <button
                      className="btn-secondary px-2.5 py-1 text-xs"
                      onClick={() => {
                        setForm({ question: f.question, answer: f.answer, keywords: f.keywords, topic: f.topic, enabled: f.enabled });
                        setEditing(f.id);
                      }}
                    >
                      Edit
                    </button>
                    <button className="btn-danger px-2.5 py-1 text-xs" onClick={() => remove(f)}>
                      Delete
                    </button>
                  </div>
                </div>
              </div>
            </li>
          ),
        )}
      </ul>
    </div>
  );
}

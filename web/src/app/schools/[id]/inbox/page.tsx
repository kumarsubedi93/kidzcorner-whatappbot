"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, clockTime, Conversation, Message, REASON_LABELS, timeAgo } from "@/lib/api";
import { useSchool } from "@/components/school-context";
import { Mic } from "lucide-react";
import { ChatBubble } from "@/components/chat";
import { Badge, Empty } from "@/components/ui";
import { useToast } from "@/components/toast";
import { LoadingBlock } from "@/components/ui/spinner";

const FILTERS = [
  { key: "", label: "All" },
  { key: "needs_staff", label: "Needs staff" },
  { key: "taken_over", label: "Taken over" },
  { key: "bot", label: "Assistant" },
];

const STATUS_BADGE: Record<string, { label: string; color: "green" | "amber" | "violet" }> = {
  bot: { label: "Assistant", color: "green" },
  needs_staff: { label: "Needs staff", color: "amber" },
  taken_over: { label: "Taken over", color: "violet" },
};

export default function InboxPage() {
  const { school, acting, reload } = useSchool();
  const toast = useToast();
  const [filter, setFilter] = useState("");
  const [list, setList] = useState<Conversation[] | null>(null);
  const [selected, setSelected] = useState<string>("");
  const [detail, setDetail] = useState<Conversation | null>(null);
  const [reply, setReply] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);

  const loadList = useCallback(async () => {
    if (!school || !acting) return;
    try {
      setList(await api<Conversation[]>(`schools/${school.id}/conversations${filter ? `?status=${filter}` : ""}`, { staff: acting.id }));
      setError("");
    } catch (e) {
      setError((e as Error).message);
      setList([]);
    }
  }, [school, acting, filter]);

  const loadDetail = useCallback(async () => {
    if (!selected || !acting) return;
    try {
      setDetail(await api<Conversation>(`conversations/${selected}`, { staff: acting.id }));
    } catch {
      setDetail(null);
    }
  }, [selected, acting]);

  useEffect(() => {
    loadList();
    const t = setInterval(loadList, 3000);
    return () => clearInterval(t);
  }, [loadList]);

  useEffect(() => {
    loadDetail();
    const t = setInterval(loadDetail, 3000);
    return () => clearInterval(t);
  }, [loadDetail]);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [detail?.messages?.length, selected]);

  async function act(path: string, body?: unknown) {
    if (!acting || !detail) return;
    setBusy(true);
    try {
      await api(`conversations/${detail.id}/${path}`, { method: "POST", body: body ?? {}, staff: acting.id });
      if (path === "reply") setReply("");
      await Promise.all([loadDetail(), loadList(), reload()]);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  if (!acting) return <Empty title="Add a staff member first" hint="Go to Settings → Staff, then choose who you are acting as." />;

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl">WhatsApp inbox</h1>
          <p className="mt-2 max-w-[60ch] text-sm text-muted-foreground">Every parent conversation, including ones passed to staff. Replies go to the parent on WhatsApp.</p>
        </div>
        <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
          {FILTERS.map((f) => (
            <button key={f.key} onClick={() => setFilter(f.key)} className={`whitespace-nowrap rounded-md px-3 py-1.5 text-sm transition-colors duration-150 ${filter === f.key ? "bg-white font-medium shadow-sm" : "text-slate-600"}`}>
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {error ? (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      ) : (
        <div className="card grid min-h-[600px] overflow-hidden md:grid-cols-[320px_1fr]">
          <ul className="max-h-[680px] divide-y divide-slate-100 overflow-y-auto border-b border-slate-200 md:border-b-0 md:border-r">
            {list === null && <li><LoadingBlock label="Loading chats" /></li>}
            {list?.length === 0 && <li className="p-6 text-center text-sm text-slate-500">No conversations yet. Use the parent simulator.</li>}
            {list?.map((c) => (
              <li key={c.id}>
                <button onClick={() => setSelected(c.id)} className={`w-full px-4 py-3 text-left transition hover:bg-slate-50 ${selected === c.id ? "bg-emerald-50/60" : ""}`}>
                  <div className="flex items-center gap-2">
                    <span className="truncate text-sm font-medium">{c.parent_name || `+${c.parent_phone}`}</span>
                    {c.urgent_open && <Badge color="red">Urgent</Badge>}
                    <span className="ml-auto shrink-0 text-xs text-slate-400">{timeAgo(c.last_message_at)}</span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-2">
                    <span className="truncate text-xs text-slate-500">{c.last_message?.body}</span>
                    <span className="ml-auto shrink-0">
                      <Badge color={STATUS_BADGE[c.status].color}>{STATUS_BADGE[c.status].label}</Badge>
                    </span>
                  </div>
                </button>
              </li>
            ))}
          </ul>

          {!detail ? (
            <div className="flex items-center justify-center p-10 text-sm text-slate-500">Select a conversation</div>
          ) : (
            <div className="flex min-w-0 flex-col">
              <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 px-5 py-3">
                <div className="min-w-0">
                  <div className="font-semibold">{detail.parent_name || "Parent"}</div>
                  <div className="font-mono text-xs text-slate-500">
                    +{detail.parent_phone} · {detail.channel}
                  </div>
                </div>
                <Badge color={STATUS_BADGE[detail.status].color}>
                  {STATUS_BADGE[detail.status].label}
                  {detail.status === "taken_over" && detail.taken_over_by_name ? ` by ${detail.taken_over_by_name}` : ""}
                </Badge>
                <div className="ml-auto">
                  {detail.status === "taken_over" ? (
                    <button className="btn-secondary" disabled={busy} onClick={() => act("release")}>
                      ▶ Resume assistant
                    </button>
                  ) : (
                    <button className="btn-secondary" disabled={busy} onClick={() => act("takeover")}>
                      ⏸ Take over chat
                    </button>
                  )}
                </div>
              </div>

              {(detail.handoffs ?? []).filter((h) => h.status === "open").length > 0 && (
                <div className="space-y-1 border-b border-amber-200 bg-amber-50 px-5 py-2 text-sm">
                  {(detail.handoffs ?? [])
                    .filter((h) => h.status === "open")
                    .map((h) => (
                      <div key={h.id} className="flex items-center gap-2">
                        <Badge color={h.priority === "urgent" ? "red" : "amber"}>
                          {REASON_LABELS[h.reason] ?? h.reason}
                          {h.urgent_category ? ` · ${h.urgent_category}` : ""}
                        </Badge>
                        <span className="truncate text-amber-900">{h.question}</span>
                      </div>
                    ))}
                </div>
              )}

              <div ref={scroller} className="max-h-[480px] min-h-[300px] flex-1 space-y-3 overflow-y-auto bg-white px-5 py-5">
                {detail.messages?.map((m, i, arr) => (
                  <StaffBubble key={m.id} m={m} next={arr[i + 1]} parentName={detail.parent_name} />
                ))}
              </div>

              <form
                className="flex gap-2 border-t border-slate-200 p-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (reply.trim()) act("reply", { text: reply });
                }}
              >
                <input className="input" placeholder={`Reply as ${acting.name}…`} value={reply} onChange={(e) => setReply(e.target.value)} disabled={busy} />
                <button className="btn-primary shrink-0" disabled={busy || !reply.trim()}>
                  Send
                </button>
              </form>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function StaffBubble({ m, next, parentName }: { m: Message; next?: Message; parentName: string | null }) {
  const fromParent = m.direction === "inbound";
  const info = m.info as Record<string, unknown>;
  const who = fromParent ? "parent" : m.sender === "staff" ? "staff" : "assistant";
  const label = fromParent ? parentName || "Parent" : m.sender === "staff" ? `${m.staff_name ?? "Staff"}` : "Assistant";
  const sameNext = next && next.direction === m.direction && next.sender === m.sender;
  return (
    <ChatBubble
      side={fromParent ? "in" : "out"}
      who={who}
      name={who === "staff" ? m.staff_name : parentName}
      showAvatar={!sameNext}
      label={label}
      time={sameNext ? undefined : clockTime(m.created_at)}
      status={
        <>
          {fromParent && info.decision ? <span>decision: {String(info.decision)}</span> : null}
          {m.delivery_status === "failed" && <span className="text-red-600">failed {info.error ? `(${String(info.error).slice(0, 80)})` : ""}</span>}
        </>
      }
    >
      {m.message_type === "voice" && (
        <span className={`mb-0.5 flex items-center gap-1 text-xs ${fromParent ? "text-muted-foreground" : "text-white/85"}`}>
          <Mic className="size-3" aria-hidden />
          voice
        </span>
      )}
      {m.body}
    </ChatBubble>
  );
}

"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, clockTime, Conversation, Message, Outcome } from "@/lib/api";
import { useSchool } from "@/components/school-context";
import Image from "next/image";
import { Camera, Mic, SendHorizontal, Square } from "lucide-react";
import { ChatBubble, TypingIndicator } from "@/components/chat";
import { ParentsCard } from "@/components/parents-card";
import { Badge } from "@/components/ui";
import { useToast } from "@/components/toast";

const SAMPLES = [
  "Hi",
  "Yes, I'm interested",
  "What time does school start?",
  "When are fees due?",
  "What documents do I need for admission?",
  "स्कूल कति बजे खुल्छ?",
  "Do you have a swimming pool?",
  "My son has a fever and was sent home, is he okay?",
  "My daughter is being bullied in class 4",
  "Thank you!",
];

const ACTION_STYLE: Record<string, { label: string; color: "green" | "red" | "amber" | "slate" | "blue" | "violet" }> = {
  answered: { label: "Answered from FAQ", color: "green" },
  greeting: { label: "Greeting", color: "blue" },
  thanks: { label: "Thanks", color: "blue" },
  handoff: { label: "Passed to staff", color: "amber" },
  urgent: { label: "URGENT → staff", color: "red" },
  enrolment: { label: "Enrolment", color: "blue" },
  paused: { label: "Paused (staff took over)", color: "violet" },
  assistant_off: { label: "Assistant off → staff", color: "slate" },
  duplicate: { label: "Duplicate ignored", color: "slate" },
};

interface LogEntry {
  at: string;
  text: string;
  outcome: Outcome;
}

function storageKey(schoolId: string, phone: string) {
  return `kc-sim-conv:${schoolId}:${phone}`;
}

export default function SimulatorPage() {
  const { school, reload } = useSchool();
  const toast = useToast();
  const [phone, setPhone] = useState("9779811111111");
  const [name, setName] = useState("Asha Gurung");
  const [text, setText] = useState("");
  const [convId, setConvId] = useState<string>("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [pending, setPending] = useState("");
  const [status, setStatus] = useState<string>("");
  const [log, setLog] = useState<LogEntry[]>([]);
  const [sending, setSending] = useState(false);
  const [recording, setRecording] = useState(false);
  const [mockTranscript, setMockTranscript] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!school) return;
    try {
      setConvId(localStorage.getItem(storageKey(school.id, phone)) ?? "");
    } catch {
      setConvId("");
    }
    setMessages([]);
    setLog([]);
  }, [school, phone]);

  const refresh = useCallback(async () => {
    if (!convId) return;
    try {
      const c = await api<Conversation>(`conversations/${convId}?as=parent`);
      setMessages(c.messages ?? []);
      setStatus(c.status);
    } catch (e) {
      if ((e as { status?: number }).status === 404) setConvId("");
    }
  }, [convId]);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 2500);
    return () => clearInterval(t);
  }, [refresh]);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages.length]);

  function remember(outcome: Outcome, sent: string) {
    if (outcome.conversation_id && school) {
      setConvId(outcome.conversation_id);
      try {
        localStorage.setItem(storageKey(school.id, phone), outcome.conversation_id);
      } catch {
        /* ignore */
      }
    }
    setLog((l) => [{ at: new Date().toISOString(), text: sent, outcome }, ...l].slice(0, 30));
    reload();
  }

  async function send(body: string, type = "text") {
    if (!school || (!body.trim() && type === "text")) return;
    setSending(true);
    setPending(type === "text" ? body : "[photo]");
    setText("");
    try {
      const outcome = await api<Outcome>(`schools/${school.id}/simulator/messages`, {
        body: { parent_phone: phone, parent_name: name, text: body, type },
      });
      remember(outcome, type === "text" ? body : `[${type}]`);
      if (outcome.conversation_id) {
        // Load the new messages before the pending bubble goes, so nothing flickers.
        const c = await api<Conversation>(`conversations/${outcome.conversation_id}?as=parent`);
        setMessages(c.messages ?? []);
        setStatus(c.status);
      }
    } catch (e) {
      setText(type === "text" ? body : "");
      toast((e as Error).message, "error");
    } finally {
      setPending("");
      setSending(false);
    }
  }

  async function sendVoice(blob: Blob | null) {
    if (!school) return;
    const fd = new FormData();
    fd.append("parent_phone", phone);
    fd.append("parent_name", name);
    if (blob) fd.append("audio", blob, blob.type.includes("mp4") ? "voice.m4a" : "voice.webm");
    if (mockTranscript.trim()) fd.append("mock_transcript", mockTranscript.trim());
    setSending(true);
    try {
      const outcome = await api<Outcome>(`schools/${school.id}/simulator/messages`, { method: "POST", form: fd });
      remember(outcome, `Voice note: ${mockTranscript.trim() || "no transcript"}`);
      setMockTranscript("");
      setTimeout(refresh, 50);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setSending(false);
    }
  }

  async function toggleRecord() {
    if (recording) {
      recorder.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunks.current = [];
      rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        sendVoice(new Blob(chunks.current, { type: rec.mimeType }));
      };
      rec.start();
      recorder.current = rec;
      setRecording(true);
    } catch {
      toast("Microphone not available. Use the mock transcript box instead.", "error");
    }
  }

  async function reset() {
    if (!convId) return;
    await api(`conversations/${convId}`, { method: "DELETE" }).catch(() => {});
    try {
      if (school) localStorage.removeItem(storageKey(school.id, phone));
    } catch {
      /* ignore */
    }
    setConvId("");
    setMessages([]);
    setLog([]);
    reload();
  }

  const lastParentId = [...messages].reverse().find((m) => m.direction === "inbound")?.id;

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl">Parent simulator</h1>
          <p className="mt-2 max-w-[60ch] text-sm text-muted-foreground">
            Send messages as a parent to <b>{school?.whatsapp.display_number || school?.name}</b>. They go through the same pipeline as real WhatsApp messages.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <div>
            <label className="label">Parent phone</label>
            <input className="input w-44 font-mono" value={phone} onChange={(e) => setPhone(e.target.value.replace(/[^\d]/g, ""))} />
          </div>
          <div>
            <label className="label">Parent name</label>
            <input className="input w-40" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <button className="btn-secondary" onClick={reset} disabled={!convId}>
            Reset chat
          </button>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,420px)_1fr]">
        {/* Chat */}
        <div className="mx-auto flex w-full max-w-[460px] flex-col overflow-hidden rounded-[24px] border border-border bg-white shadow-lift">
          <div className="flex items-center gap-3 border-b border-border px-5 py-4">
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-brand">
              <Image src="/brand/kidzcorner-logo-white.png" alt="" width={24} height={21} className="h-5 w-auto" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="truncate font-display text-sm font-semibold">{school?.name ?? "School"}</div>
              <div className="text-xs text-muted-foreground">
                {status === "taken_over" ? "Staff is replying personally" : "AI assistant, answers from approved FAQs"}
              </div>
            </div>
          </div>
          <div ref={scroller} className="h-[520px] space-y-3 overflow-y-auto bg-white px-4 py-6">
            {messages.length === 0 && !sending && (
              <div className="mx-auto mt-16 max-w-[80%] text-center">
                <span className="mx-auto mb-3 grid size-12 place-items-center rounded-full bg-paper-3">
                  <SendHorizontal className="size-5 text-emerald-700" aria-hidden />
                </span>
                <p className="text-sm font-medium text-ink">Start the conversation</p>
                <p className="mt-1 text-sm text-muted-foreground">Type a message, or pick a quick test message.</p>
              </div>
            )}
            {messages.map((m, i) => (
              <Bubble key={m.id} m={m} next={messages[i + 1]} parentName={name} lastParent={m.id === lastParentId} />
            ))}
            {pending && (
              <ChatBubble side="out" who="parent" name={name} status={<span>Sending…</span>}>
                {pending}
              </ChatBubble>
            )}
            {sending && <TypingIndicator name="Assistant" />}
          </div>
          <form
            className="flex items-center gap-2 border-t border-border bg-white p-3"
            onSubmit={(e) => {
              e.preventDefault();
              send(text);
            }}
          >
            <input
              className="h-11 min-w-0 flex-1 rounded-full border-0 bg-bubble-in px-5 text-sm outline-none ring-1 ring-input placeholder:text-muted-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-ring"
              placeholder="Message as a parent"
              aria-label="Message"
              value={text}
              onChange={(e) => setText(e.target.value)}
              disabled={sending}
            />
            {text.trim() ? (
              <button className="flex size-11 shrink-0 items-center justify-center rounded-full bg-bubble-out text-white transition-transform duration-150 hover:bg-emerald-700 active:scale-95 disabled:opacity-50" disabled={sending} aria-label="Send">
                <SendHorizontal className="size-[18px]" aria-hidden />
              </button>
            ) : (
              <button
                type="button"
                onClick={toggleRecord}
                className={`flex size-11 shrink-0 items-center justify-center rounded-full text-white transition-transform duration-150 active:scale-95 ${recording ? "animate-pulse bg-red-500" : "bg-bubble-out hover:bg-emerald-700"}`}
                aria-label="Record voice note"
                title={recording ? "Stop and send" : "Record a voice note"}
              >
                {recording ? <Square className="size-4 fill-current" aria-hidden /> : <Mic className="size-[18px]" aria-hidden />}
              </button>
            )}
          </form>
        </div>

        {/* Right column */}
        <div className="space-y-5">
          <div className="card p-4">
            <h2 className="mb-3 text-base">Quick test messages</h2>
            <div className="flex flex-wrap gap-2">
              {SAMPLES.map((s) => (
                <button key={s} title={s} onClick={() => send(s)} disabled={sending} className="max-w-full truncate whitespace-nowrap rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-left text-xs transition-colors duration-150 hover:border-emerald-400 hover:bg-emerald-50 disabled:opacity-50">
                  {s}
                </button>
              ))}
              <button onClick={() => send("", "image")} disabled={sending} className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-slate-300 px-3 py-1.5 text-xs text-slate-500 hover:bg-slate-50 disabled:opacity-50">
                <Camera className="size-3.5" aria-hidden />
                Send a photo (unsupported)
              </button>
            </div>
            <div className="mt-4 border-t border-slate-100 pt-4">
              <label className="label">Voice note: mock transcript (for testing without OpenAI)</label>
              <div className="flex gap-2">
                <input className="input" placeholder="e.g. when is the next holiday" value={mockTranscript} onChange={(e) => setMockTranscript(e.target.value)} />
                <button className="btn-secondary shrink-0" disabled={sending} onClick={() => sendVoice(null)}>
                  <Mic aria-hidden />
                  Send voice note
                </button>
              </div>
              <p className="mt-1.5 text-xs text-slate-500">With an OpenAI key, use the mic button in the chat to record real audio. It gets transcribed and answered as text.</p>
            </div>
          </div>

          <div className="card p-4">
            <h2 className="mb-3 text-base">Decision log</h2>
            {log.length === 0 ? (
              <p className="text-sm text-slate-500">What the assistant decided for each message appears here.</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {log.map((l, i) => {
                  const st = ACTION_STYLE[l.outcome.action] ?? { label: l.outcome.action, color: "slate" as const };
                  const d = l.outcome.details as Record<string, unknown>;
                  return (
                    <li key={i} className="py-2.5 text-sm">
                      <div className="flex items-center gap-2">
                        <Badge color={st.color}>{st.label}</Badge>
                        <span className="truncate text-slate-700">“{l.text}”</span>
                        <span className="ml-auto shrink-0 text-xs text-slate-400">{clockTime(l.at)}</span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-x-4 text-xs text-slate-500">
                        {d.engine ? <span>engine: {String(d.engine)}</span> : null}
                        {d.topic ? <span>topic: {String(d.topic)}</span> : null}
                        {d.language ? <span>lang: {String(d.language)}</span> : null}
                        {typeof d.score === "number" && d.score > 0 ? <span>match score: {d.score}</span> : null}
                        {d.enrolment ? <span>step: {String(d.enrolment)}</span> : null}
                        {d.urgent_category ? <span className="text-red-600">category: {String(d.urgent_category)} (matched “{String(d.matched)}”)</span> : null}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {school && (
            <ParentsCard
              school={school}
              activePhone={phone}
              onUse={(p) => {
                setPhone(p.phone);
                setName(p.name);
              }}
              onSimulatorInvite={(p, conversationId) => {
                try {
                  localStorage.setItem(storageKey(school.id, p.phone), conversationId);
                } catch {
                  /* ignore */
                }
                if (p.phone === phone) setConvId(conversationId);
                else {
                  setPhone(p.phone);
                  setName(p.name);
                }
              }}
            />
          )}
        </div>
      </div>
    </div>
  );
}

function Bubble({ m, next, parentName, lastParent }: { m: Message; next?: Message; parentName: string; lastParent: boolean }) {
  const mine = m.direction === "inbound";
  const who = m.sender === "staff" ? "staff" : mine ? "parent" : "assistant";
  const sameNext = next && next.direction === m.direction && next.sender === m.sender;
  const failed = m.delivery_status === "failed";
  return (
    <ChatBubble
      side={mine ? "out" : "in"}
      who={who}
      name={who === "staff" ? m.staff_name : parentName}
      showAvatar={!sameNext}
      label={who === "staff" ? m.staff_name ?? "Staff" : undefined}
      time={sameNext ? undefined : clockTime(m.created_at)}
      status={
        failed ? <span className="text-red-600">Not delivered</span> : mine && lastParent ? <span>Delivered</span> : undefined
      }
    >
      {m.message_type === "voice" && (
        <span className={`mb-0.5 flex items-center gap-1 text-xs ${mine ? "text-white/85" : "text-muted-foreground"}`}>
          <Mic className="size-3" aria-hidden />
          {m.info?.transcribed ? "Voice note, transcript:" : "Voice note"}
        </span>
      )}
      {m.body}
    </ChatBubble>
  );
}

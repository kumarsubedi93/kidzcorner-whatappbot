"use client";

import { useCallback, useEffect, useState } from "react";
import { GraduationCap, MessageCircle, Pencil, Plus, Send, Trash2, X } from "lucide-react";
import { api, GreetingResult, InviteResult, Parent, School } from "@/lib/api";
import { Badge } from "@/components/ui";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { ChatAvatar } from "@/components/chat";
import { cn } from "@/lib/utils";

const BLANK = { name: "", phone: "", child_name: "", child_class: "" };

const ENROL: Record<Parent["enrol_status"], { label: string; color: "green" | "amber" | "blue" | "slate" | "red" } | null> = {
  none: null,
  invited: { label: "Invited", color: "blue" },
  asked_age: { label: "Enrolling: age", color: "amber" },
  asked_address: { label: "Enrolling: address", color: "amber" },
  asked_email: { label: "Enrolling: email", color: "amber" },
  completed: { label: "Details received", color: "green" },
  declined: { label: "Not now", color: "slate" },
  opted_out: { label: "Opted out", color: "red" },
};
type Form = typeof BLANK;

/**
 * Parents registered with the school (demo data; KidzCorner provides them later).
 * Pick one to chat as them in the simulator, edit their WhatsApp number, or send the
 * school's greeting to their real WhatsApp when the school's number is connected.
 */
export function ParentsCard({
  school,
  activePhone,
  onUse,
  onSimulatorInvite,
}: {
  school: School;
  activePhone: string;
  onUse: (p: Parent) => void;
  onSimulatorInvite?: (p: Parent, conversationId: string) => void;
}) {
  const toast = useToast();
  const [parents, setParents] = useState<Parent[] | null>(null);
  const [editing, setEditing] = useState<string | "new" | "">("");
  const [form, setForm] = useState<Form>(BLANK);
  const [saving, setSaving] = useState(false);
  const [greeting, setGreeting] = useState("");
  const [inviting, setInviting] = useState("");

  const connected = !!school.whatsapp.access_token_set && !!school.whatsapp.phone_number_id && !school.whatsapp.phone_number_id.startsWith("SIM-");

  const load = useCallback(async () => {
    try {
      setParents(await api<Parent[]>(`schools/${school.id}/parents`));
    } catch (e) {
      toast((e as Error).message, "error");
      setParents([]);
    }
  }, [school.id, toast]);

  useEffect(() => {
    load();
  }, [load]);

  function startEdit(p?: Parent) {
    setEditing(p ? p.id : "new");
    setForm(p ? { name: p.name, phone: p.phone, child_name: p.child_name ?? "", child_class: p.child_class ?? "" } : BLANK);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const saved =
        editing === "new"
          ? await api<Parent>(`schools/${school.id}/parents`, { body: form })
          : await api<Parent>(`parents/${editing}`, { method: "PUT", body: form });
      toast(editing === "new" ? "Parent added" : "Parent updated");
      setEditing("");
      await load();
      if (editing !== "new" && saved && parents?.find((p) => p.id === saved.id)?.phone === activePhone) onUse(saved);
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function remove(p: Parent) {
    if (!confirm(`Remove ${p.name}?`)) return;
    try {
      await api(`parents/${p.id}`, { method: "DELETE" });
      toast("Parent removed");
      load();
    } catch (err) {
      toast((err as Error).message, "error");
    }
  }

  async function sendGreeting(p: Parent) {
    setGreeting(p.id);
    try {
      const r = await api<GreetingResult>(`parents/${p.id}/greeting`, { method: "POST" });
      toast(
        r.mode === "template"
          ? `Greeting template sent to +${p.phone}. Once they reply, the assistant answers on WhatsApp.`
          : `Greeting sent to +${p.phone} on WhatsApp.`,
      );
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setGreeting("");
    }
  }

  async function invite(p: Parent) {
    setInviting(p.id);
    try {
      const r = await api<InviteResult>(`parents/${p.id}/enrolment-invite`, { method: "POST", body: {} });
      if (r.channel === "simulator") {
        toast("Invite posted in the simulator chat");
        onSimulatorInvite?.(p, r.conversation_id);
      } else {
        toast(
          r.mode === "template"
            ? `Enrolment template sent to +${p.phone} on WhatsApp.`
            : `Enrolment invite with buttons sent to +${p.phone} on WhatsApp.`,
        );
      }
      load();
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setInviting("");
    }
  }

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <div className="card p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-base">Parents</h2>
        {editing !== "new" && (
          <Button size="sm" variant="secondary" onClick={() => startEdit()}>
            <Plus aria-hidden />
            Add parent
          </Button>
        )}
      </div>

      {editing === "new" && <ParentForm form={form} set={set} saving={saving} onSubmit={save} onCancel={() => setEditing("")} title="New parent" />}

      {parents === null ? (
        <div className="flex justify-center py-6">
          <Spinner label="Loading parents" />
        </div>
      ) : parents.length === 0 && editing !== "new" ? (
        <p className="text-sm text-muted-foreground">No parents yet. Add one to chat as them or send them the greeting.</p>
      ) : (
        <ul className="divide-y divide-border">
          {parents.map((p) =>
            editing === p.id ? (
              <li key={p.id} className="py-3">
                <ParentForm form={form} set={set} saving={saving} onSubmit={save} onCancel={() => setEditing("")} title={`Edit ${p.name}`} />
              </li>
            ) : (
              <li key={p.id} className={cn("flex flex-wrap items-center gap-3 py-3", p.phone === activePhone && "-mx-2 rounded-md bg-paper-2 px-2")}>
                <ChatAvatar who="parent" name={p.name} />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">
                    {p.name}
                    {p.phone === activePhone && <span className="ml-2 text-xs font-normal text-emerald-700">In the chat</span>}
                  </div>
                  <div className="truncate text-xs text-muted-foreground">
                    <span className="font-mono">+{p.phone}</span>
                    {p.child_name && <span>, parent of {p.child_name}{p.child_class ? ` (${p.child_class})` : ""}</span>}
                  </div>
                  {ENROL[p.enrol_status] && (
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-2">
                      <Badge color={ENROL[p.enrol_status]!.color}>{ENROL[p.enrol_status]!.label}</Badge>
                      {p.child_age != null && <span>Age {p.child_age}</span>}
                      {p.address && <span className="max-w-[24ch] truncate" title={p.address}>{p.address}</span>}
                      {p.email && <span className="font-mono">{p.email}</span>}
                    </div>
                  )}
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button size="sm" variant="ghost" onClick={() => onUse(p)} disabled={p.phone === activePhone} title="Chat as this parent in the simulator">
                    <MessageCircle aria-hidden />
                    Chat as
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => invite(p)}
                    disabled={p.opted_out || inviting === p.id}
                    aria-busy={inviting === p.id}
                    title={
                      p.opted_out
                        ? "This parent opted out of promotional messages"
                        : connected
                          ? "Invite this parent to enrol, on WhatsApp"
                          : "Invite this parent to enrol, in the simulator chat"
                    }
                  >
                    {inviting === p.id ? <Spinner size="sm" label="Sending invite" /> : <GraduationCap aria-hidden />}
                    Invite to enrol
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => sendGreeting(p)}
                    disabled={!connected || greeting === p.id}
                    aria-busy={greeting === p.id}
                    title={connected ? "Send the school's greeting to this parent on WhatsApp" : "Connect the school's WhatsApp number in Settings first"}
                  >
                    {greeting === p.id ? <Spinner size="sm" label="Sending greeting" /> : <Send aria-hidden />}
                    Greet on WhatsApp
                  </Button>
                  <Button size="icon" variant="ghost" className="size-8" onClick={() => startEdit(p)} aria-label={`Edit ${p.name}`}>
                    <Pencil aria-hidden />
                  </Button>
                  <Button size="icon" variant="ghost" className="size-8 hover:text-red-600" onClick={() => remove(p)} aria-label={`Remove ${p.name}`}>
                    <Trash2 aria-hidden />
                  </Button>
                </div>
              </li>
            ),
          )}
        </ul>
      )}
      {!connected && parents !== null && (
        <p className="mt-3 text-xs text-muted-foreground">Greeting on WhatsApp needs this school&apos;s WhatsApp number and access token (Settings).</p>
      )}
    </div>
  );
}

function ParentForm({
  form,
  set,
  saving,
  onSubmit,
  onCancel,
  title,
}: {
  form: Form;
  set: (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement>) => void;
  saving: boolean;
  onSubmit: (e: React.FormEvent) => void;
  onCancel: () => void;
  title: string;
}) {
  return (
    <form onSubmit={onSubmit} className="mb-3 rounded-md border border-border bg-paper-2/60 p-3" aria-label={title}>
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="parent-name">
            Parent name
          </label>
          <input id="parent-name" className="input" required value={form.name} onChange={set("name")} autoComplete="off" />
        </div>
        <div>
          <label className="label" htmlFor="parent-phone">
            WhatsApp number (with country code)
          </label>
          <input
            id="parent-phone"
            className="input font-mono"
            required
            inputMode="tel"
            placeholder="9779843599635"
            value={form.phone}
            onChange={set("phone")}
            autoComplete="off"
          />
        </div>
        <div>
          <label className="label" htmlFor="child-name">
            Child&apos;s name
          </label>
          <input id="child-name" className="input" value={form.child_name} onChange={set("child_name")} autoComplete="off" />
        </div>
        <div>
          <label className="label" htmlFor="child-class">
            Class
          </label>
          <input id="child-class" className="input" placeholder="Grade 2" value={form.child_class} onChange={set("child_class")} autoComplete="off" />
        </div>
      </div>
      <div className="mt-3 flex justify-end gap-2">
        <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
          <X aria-hidden />
          Cancel
        </Button>
        <Button type="submit" size="sm" disabled={saving} aria-busy={saving}>
          {saving && <Spinner size="sm" label="Saving" />}
          Save parent
        </Button>
      </div>
    </form>
  );
}

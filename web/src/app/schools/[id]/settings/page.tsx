"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, Holiday, LANGUAGE_OPTIONS, OfficeHours, School, Staff } from "@/lib/api";
import { useSchool } from "@/components/school-context";
import { Smile, Briefcase, X } from "lucide-react";
import { Badge, PageHeader, Section, Toggle } from "@/components/ui";
import { useToast } from "@/components/toast";
import { LoadingBlock } from "@/components/ui/spinner";

const DAYS: [string, string][] = [
  ["mon", "Monday"],
  ["tue", "Tuesday"],
  ["wed", "Wednesday"],
  ["thu", "Thursday"],
  ["fri", "Friday"],
  ["sat", "Saturday"],
  ["sun", "Sunday"],
];

const TIMEZONES = ["Asia/Kathmandu", "Asia/Kolkata", "Asia/Dubai", "Asia/Singapore", "Europe/London", "America/New_York", "Australia/Sydney", "UTC"];

export default function SettingsPage() {
  const { school, staff, reload } = useSchool();
  const toast = useToast();
  const router = useRouter();
  const [s, setS] = useState<School | null>(null);
  const [token, setToken] = useState("");
  const [holidays, setHolidays] = useState<Holiday[]>([]);
  const [newHoliday, setNewHoliday] = useState({ date: "", name: "" });
  const [newStaff, setNewStaff] = useState({ name: "", email: "", phone: "", role: "staff" });

  useEffect(() => {
    if (school) setS(structuredClone(school));
  }, [school]);

  const loadHolidays = useCallback(async () => {
    if (school) setHolidays(await api<Holiday[]>(`schools/${school.id}/holidays`));
  }, [school]);
  useEffect(() => {
    loadHolidays();
  }, [loadHolidays]);

  if (!s) return <LoadingBlock label="Loading settings" />;

  async function save(partial?: Partial<School> & { whatsapp?: Record<string, unknown> }) {
    if (!s) return;
    const body = partial ?? {
      name: s.name,
      assistant_enabled: s.assistant_enabled,
      timezone: s.timezone,
      office_hours: s.office_hours,
      greeting: s.greeting,
      tone: s.tone,
      languages: s.languages,
      default_language: s.default_language,
      whatsapp: {
        display_number: s.whatsapp.display_number ?? "",
        phone_number_id: s.whatsapp.phone_number_id ?? "",
        waba_id: s.whatsapp.waba_id ?? "",
        ...(token ? { access_token: token } : {}),
      },
    };
    try {
      await api(`schools/${s.id}`, { method: "PUT", body });
      setToken("");
      toast("Settings saved");
      reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  const setHours = (day: string, slots: [string, string][]) => setS({ ...s, office_hours: { ...s.office_hours, [day]: slots } as OfficeHours });

  async function addHoliday() {
    try {
      await api(`schools/${s!.id}/holidays`, { body: newHoliday });
      setNewHoliday({ date: "", name: "" });
      loadHolidays();
      reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  async function updateStaff(st: Staff, patch: Partial<Staff>) {
    try {
      await api(`staff/${st.id}`, { method: "PUT", body: patch });
      reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  async function addStaff() {
    try {
      await api(`schools/${s!.id}/staff`, { body: { ...newStaff, can_reply: true } });
      setNewStaff({ name: "", email: "", phone: "", role: "staff" });
      reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  return (
    <div className="max-w-4xl space-y-6">
      <PageHeader title="Settings" subtitle="In production these screens live inside KidzCorner. The assistant reads them over the secure API." actions={<button className="btn-primary" onClick={() => save()}>Save changes</button>} />

      <Section title="School & assistant">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label">School name (shown to parents)</label>
            <input className="input" value={s.name} onChange={(e) => setS({ ...s, name: e.target.value })} />
          </div>
          <div className="flex items-end">
            <Toggle checked={s.assistant_enabled} onChange={(v) => setS({ ...s, assistant_enabled: v })} label={s.assistant_enabled ? "Assistant is ON" : "Assistant is OFF (all messages go to staff)"} />
          </div>
        </div>
      </Section>

      <Section title="WhatsApp connection" description="The school's own WhatsApp Business number on Meta's official Cloud API. Production onboarding uses Meta Embedded Signup.">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label">Display number</label>
            <input className="input" placeholder="+977 98…" value={s.whatsapp.display_number ?? ""} onChange={(e) => setS({ ...s, whatsapp: { ...s.whatsapp, display_number: e.target.value } })} />
          </div>
          <div>
            <label className="label">Phone number ID (from Meta)</label>
            <input className="input font-mono" value={s.whatsapp.phone_number_id ?? ""} onChange={(e) => setS({ ...s, whatsapp: { ...s.whatsapp, phone_number_id: e.target.value } })} />
          </div>
          <div>
            <label className="label">WhatsApp Business Account ID</label>
            <input className="input font-mono" value={s.whatsapp.waba_id ?? ""} onChange={(e) => setS({ ...s, whatsapp: { ...s.whatsapp, waba_id: e.target.value } })} />
          </div>
          <div>
            <label className="label">
              Access token {s.whatsapp.access_token_set && <span className="normal-case text-emerald-600">· set ({s.whatsapp.access_token_masked})</span>}
            </label>
            <input className="input font-mono" type="password" autoComplete="off" placeholder={s.whatsapp.access_token_set ? "Leave empty to keep" : "EAAG…"} value={token} onChange={(e) => setToken(e.target.value)} />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">The simulator works without these. Real parents reach the school once the phone number ID and token are set and the Meta webhook points at this backend.</p>
      </Section>

      <Section title="Greeting, tone & languages">
        <div className="space-y-4">
          <div>
            <label className="label">Welcome message</label>
            <textarea className="input min-h-[80px]" value={s.greeting} onChange={(e) => setS({ ...s, greeting: e.target.value })} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Tone</label>
              <div className="flex gap-2">
                {(["friendly", "formal"] as const).map((t) => (
                  <button key={t} onClick={() => setS({ ...s, tone: t })} className={`btn flex-1 border ${s.tone === t ? "border-emerald-500 bg-emerald-50 text-emerald-800" : "border-slate-300 bg-white"}`}>
                    {t === "friendly" ? <Smile aria-hidden /> : <Briefcase aria-hidden />}
                    {t === "friendly" ? "Friendly" : "Formal"}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="label">Default language</label>
              <select className="input" value={s.default_language} onChange={(e) => setS({ ...s, default_language: e.target.value })}>
                {s.languages.map((l) => (
                  <option key={l} value={l}>
                    {LANGUAGE_OPTIONS[l] ?? l}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="label">Reply languages (the assistant replies in the parent&apos;s language if it&apos;s listed here)</label>
            <div className="flex flex-wrap gap-2">
              {Object.entries(LANGUAGE_OPTIONS).map(([code, label]) => {
                const on = s.languages.includes(code);
                return (
                  <button
                    key={code}
                    onClick={() => {
                      const langs = on ? s.languages.filter((l) => l !== code) : [...s.languages, code];
                      if (langs.length) setS({ ...s, languages: langs, default_language: langs.includes(s.default_language) ? s.default_language : langs[0] });
                    }}
                    className={`rounded-full border px-3 py-1 text-sm ${on ? "border-emerald-500 bg-emerald-50 text-emerald-800" : "border-slate-200 text-slate-600"}`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </Section>

      <Section title="Office hours" description="When staff are available. Outside these hours the assistant tells parents when to expect a reply.">
        <div className="mb-4 max-w-xs">
          <label className="label">Timezone</label>
          <select className="input" value={s.timezone} onChange={(e) => setS({ ...s, timezone: e.target.value })}>
            {[...new Set([s.timezone, ...TIMEZONES])].map((tz) => (
              <option key={tz}>{tz}</option>
            ))}
          </select>
        </div>
        <div className="divide-y divide-slate-100">
          {DAYS.map(([key, label]) => {
            const slots = (s.office_hours[key] ?? []) as [string, string][];
            return (
              <div key={key} className="flex flex-wrap items-center gap-3 py-2.5">
                <div className="w-28 text-sm font-medium">{label}</div>
                <Toggle checked={slots.length > 0} onChange={(v) => setHours(key, v ? [["08:00", "16:00"]] : [])} />
                {slots.length === 0 && <span className="text-sm text-slate-400">Closed</span>}
                {slots.map((slot, i) => (
                  <div key={i} className="flex items-center gap-1.5">
                    <input type="time" className="input w-28 py-1" value={slot[0]} onChange={(e) => setHours(key, slots.map((x, j) => (j === i ? [e.target.value, x[1]] : x)))} />
                    <span className="text-slate-400">–</span>
                    <input type="time" className="input w-28 py-1" value={slot[1]} onChange={(e) => setHours(key, slots.map((x, j) => (j === i ? [x[0], e.target.value] : x)))} />
                    {slots.length > 1 && (
                      <button className="rounded-md p-1 text-slate-400 hover:text-red-500" aria-label="Remove time slot" onClick={() => setHours(key, slots.filter((_, j) => j !== i))}>
                        <X className="size-4" aria-hidden />
                      </button>
                    )}
                  </div>
                ))}
                {slots.length > 0 && (
                  <button className="text-xs text-emerald-700 hover:underline" onClick={() => setHours(key, [...slots, ["14:00", "16:00"]])}>
                    + split shift
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </Section>

      <Section title="Holidays" description="The office counts as closed on these dates.">
        <ul className="mb-4 divide-y divide-slate-100">
          {holidays.length === 0 && <li className="py-2 text-sm text-slate-400">No holidays added.</li>}
          {holidays.map((h) => (
            <li key={h.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="w-28 font-mono">{h.date}</span>
              <span className="flex-1">{h.name}</span>
              <button
                className="rounded-md p-1 text-slate-400 hover:text-red-500"
                aria-label={`Remove ${h.name}`}
                onClick={async () => {
                  await api(`holidays/${h.id}`, { method: "DELETE" });
                  loadHolidays();
                  reload();
                }}
              >
                <X className="size-4" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          <input type="date" className="input w-44" value={newHoliday.date} onChange={(e) => setNewHoliday({ ...newHoliday, date: e.target.value })} />
          <input className="input flex-1" placeholder="Holiday name" value={newHoliday.name} onChange={(e) => setNewHoliday({ ...newHoliday, name: e.target.value })} />
          <button className="btn-secondary" disabled={!newHoliday.date} onClick={addHoliday}>
            Add holiday
          </button>
        </div>
      </Section>

      <Section title="Staff & who can reply" description="Staff with inbox access can view WhatsApp conversations and reply. Urgent alerts go to staff with alerts turned on.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="pb-2 font-medium">Name</th>
                <th className="pb-2 font-medium">Role</th>
                <th className="pb-2 font-medium">Inbox access</th>
                <th className="pb-2 font-medium">Urgent alerts</th>
                <th />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {staff.map((st) => (
                <tr key={st.id}>
                  <td className="py-2.5">
                    <div className="font-medium">{st.name}</div>
                    <div className="text-xs text-slate-500">{[st.email, st.phone].filter(Boolean).join(" · ")}</div>
                  </td>
                  <td>
                    <select className="input w-32 py-1" value={st.role} onChange={(e) => updateStaff(st, { role: e.target.value as Staff["role"] })}>
                      <option value="principal">Principal</option>
                      <option value="staff">Staff</option>
                    </select>
                  </td>
                  <td>
                    <Toggle checked={st.can_reply} onChange={(v) => updateStaff(st, { can_reply: v })} />
                  </td>
                  <td>
                    <Toggle checked={st.notify_urgent} onChange={(v) => updateStaff(st, { notify_urgent: v })} />
                  </td>
                  <td className="text-right">
                    <button
                      className="rounded-md p-1 text-slate-400 hover:text-red-500"
                      aria-label={`Remove ${st.name}`}
                      onClick={async () => {
                        if (confirm(`Remove ${st.name}?`)) {
                          await api(`staff/${st.id}`, { method: "DELETE" });
                          reload();
                        }
                      }}
                    >
                      <X className="size-4" aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-[1fr_1fr_1fr_auto_auto]">
          <input className="input" placeholder="Name" value={newStaff.name} onChange={(e) => setNewStaff({ ...newStaff, name: e.target.value })} />
          <input className="input" placeholder="Email" value={newStaff.email} onChange={(e) => setNewStaff({ ...newStaff, email: e.target.value })} />
          <input className="input" placeholder="Phone" value={newStaff.phone} onChange={(e) => setNewStaff({ ...newStaff, phone: e.target.value })} />
          <select className="input" value={newStaff.role} onChange={(e) => setNewStaff({ ...newStaff, role: e.target.value })}>
            <option value="staff">Staff</option>
            <option value="principal">Principal</option>
          </select>
          <button className="btn-secondary" disabled={!newStaff.name.trim()} onClick={addStaff}>
            Add
          </button>
        </div>
      </Section>

      <Section title="Danger zone">
        <div className="flex items-center justify-between gap-4">
          <p className="text-sm text-slate-600">
            Delete this school and all its FAQs, conversations and settings. <Badge color="red">Cannot be undone</Badge>
          </p>
          <button
            className="btn-danger"
            onClick={async () => {
              if (confirm(`Delete ${s.name} and all its data?`)) {
                await api(`schools/${s.id}`, { method: "DELETE" });
                router.push("/");
              }
            }}
          >
            Delete school
          </button>
        </div>
      </Section>

      <div className="flex justify-end pb-10">
        <button className="btn-primary" onClick={() => save()}>
          Save changes
        </button>
      </div>
    </div>
  );
}

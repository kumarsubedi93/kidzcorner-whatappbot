// Browser-side helpers. All calls go through the Next.js proxy at /api/backend.

export type OfficeHours = Record<string, [string, string][]>;

export interface School {
  id: string;
  name: string;
  assistant_enabled: boolean;
  timezone: string;
  office_hours: OfficeHours;
  greeting: string;
  tone: "friendly" | "formal";
  languages: string[];
  default_language: string;
  whatsapp: {
    display_number: string | null;
    phone_number_id: string | null;
    waba_id: string | null;
    access_token_set: boolean;
    access_token_masked: string;
  };
  office_open_now: boolean;
  next_opening: string | null;
  counts: { faqs: number; open_handoffs: number };
}

export interface Faq {
  id: string;
  question: string;
  answer: string;
  keywords: string;
  topic: string;
  enabled: boolean;
  updated_at: string;
}

export interface Staff {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  role: "principal" | "staff";
  can_reply: boolean;
  notify_urgent: boolean;
}

export interface Parent {
  id: string;
  school_id: string;
  name: string;
  phone: string;
  child_name: string | null;
  child_class: string | null;
  updated_at: string | null;
  enrol_status: "none" | "invited" | "asked_age" | "asked_address" | "asked_email" | "completed" | "declined" | "opted_out";
  child_age: number | null;
  address: string | null;
  email: string | null;
  opted_out: boolean;
  enrol_updated_at: string | null;
}

export interface InviteResult {
  ok: boolean;
  mode: "buttons" | "template";
  channel: "whatsapp" | "simulator";
  conversation_id: string;
  error: string | null;
}

export interface GreetingResult {
  ok: boolean;
  mode: "text" | "template";
  conversation_id: string;
  wa_message_id: string | null;
  error: string | null;
}

export interface Holiday {
  id: string;
  date: string;
  name: string;
}

export interface Message {
  id: string;
  direction: "inbound" | "outbound";
  sender: "parent" | "assistant" | "staff" | "system";
  staff_id: string | null;
  staff_name?: string | null;
  message_type: string;
  body: string;
  delivery_status: string;
  info: Record<string, unknown>;
  created_at: string;
}

export interface Handoff {
  id: string;
  conversation_id: string;
  question: string;
  reason: string;
  priority: "normal" | "urgent";
  urgent_category: string | null;
  topic: string | null;
  status: string;
  faq_id: string | null;
  created_at: string;
  parent_phone: string | null;
  parent_name: string | null;
}

export interface Conversation {
  id: string;
  school_id: string;
  parent_phone: string;
  parent_name: string | null;
  channel: string;
  status: "bot" | "needs_staff" | "taken_over";
  taken_over_by: string | null;
  taken_over_by_name?: string | null;
  last_message_at: string;
  last_message: Message | null;
  open_handoffs: number;
  urgent_open: boolean;
  messages?: Message[];
  handoffs?: Handoff[];
}

export interface Outcome {
  conversation_id: string | null;
  action: string;
  reply: string | null;
  handoff_id: string | null;
  details: Record<string, unknown>;
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

const ACTING_KEY = "kc-acting-staff";

export function getActingStaff(schoolId: string): string {
  try {
    return localStorage.getItem(`${ACTING_KEY}:${schoolId}`) ?? "";
  } catch {
    return "";
  }
}

export function setActingStaff(schoolId: string, staffId: string) {
  try {
    localStorage.setItem(`${ACTING_KEY}:${schoolId}`, staffId);
  } catch {
    /* ignore */
  }
}

export async function api<T = unknown>(
  path: string,
  opts: { method?: string; body?: unknown; staff?: string; form?: FormData } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  if (opts.staff) headers["X-Acting-Staff"] = opts.staff;
  const res = await fetch(`/api/backend/${path.replace(/^\//, "")}`, {
    method: opts.method ?? (body ? "POST" : "GET"),
    headers,
    body,
    cache: "no-store",
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError((data as { error?: string }).error ?? `Request failed (${res.status})`, res.status);
  return data as T;
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "";
  const s = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return new Date(iso).toLocaleDateString();
}

export function clockTime(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export const REASON_LABELS: Record<string, string> = {
  no_answer: "No approved answer",
  urgent: "Urgent",
  assistant_off: "Assistant off",
  unsupported: "Unsupported message",
  voice_failed: "Voice not understood",
  taken_over: "Taken over",
};

export const LANGUAGE_OPTIONS: Record<string, string> = {
  en: "English",
  ne: "Nepali",
  hi: "Hindi",
  es: "Spanish",
  fr: "French",
  ar: "Arabic",
  bn: "Bengali",
  ur: "Urdu",
  zh: "Chinese",
  pt: "Portuguese",
  de: "German",
  ta: "Tamil",
};

"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ArrowLeft, Settings } from "lucide-react";
import { Badge, Section } from "@/components/ui";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/toast";
import { LoadingBlock } from "@/components/ui/spinner";

interface Platform {
  openai_api_key_set: boolean;
  openai_api_key_masked: string;
  openai_model: string;
  openai_transcribe_model: string;
  meta_app_secret_set: boolean;
  meta_verify_token: string;
  meta_graph_version: string;
}

export default function PlatformPage() {
  const [p, setP] = useState<Platform | null>(null);
  const [form, setForm] = useState({ openai_api_key: "", meta_app_secret: "", openai_model: "", openai_transcribe_model: "", meta_verify_token: "", meta_graph_version: "" });
  const toast = useToast();

  const load = () =>
    api<Platform>("platform").then((d) => {
      setP(d);
      setForm({ openai_api_key: "", meta_app_secret: "", openai_model: d.openai_model, openai_transcribe_model: d.openai_transcribe_model, meta_verify_token: d.meta_verify_token, meta_graph_version: d.meta_graph_version });
    });

  useEffect(() => {
    load().catch((e) => toast(e.message, "error"));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function save(extra: Record<string, string> = {}) {
    const body: Record<string, string> = {
      openai_model: form.openai_model,
      openai_transcribe_model: form.openai_transcribe_model,
      meta_verify_token: form.meta_verify_token,
      meta_graph_version: form.meta_graph_version,
      ...extra,
    };
    if (form.openai_api_key) body.openai_api_key = form.openai_api_key;
    if (form.meta_app_secret) body.meta_app_secret = form.meta_app_secret;
    try {
      await api("platform", { method: "PUT", body });
      toast("Saved");
      load();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link href="/" className="inline-flex items-center gap-1.5 rounded-md text-sm text-muted-foreground hover:text-ink">
        <ArrowLeft className="size-4" aria-hidden />
        All schools
      </Link>
      <div className="mb-8 mt-6 flex items-start gap-4">
        <span className="plastic grid size-12 shrink-0 place-items-center [--t:var(--p-thu)]">
          <Settings className="size-6 text-emerald-800" aria-hidden />
        </span>
        <div className="min-w-0">
          <h1 className="text-3xl">Platform settings</h1>
          <p className="mt-2 max-w-[60ch] text-sm text-muted-foreground">Shared by all schools. Stored encrypted. Values here override the backend .env.</p>
        </div>
      </div>
      {!p ? (
        <LoadingBlock label="Loading settings" />
      ) : (
        <div className="space-y-6">
          <Section title="OpenAI" description="Without a key the assistant runs in mock mode: keyword FAQ matching, no voice transcription.">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label flex items-center gap-2">API key {p.openai_api_key_set && <Badge color="green">Set, {p.openai_api_key_masked}</Badge>}</label>
                <input className="input font-mono" type="password" placeholder={p.openai_api_key_set ? "Leave empty to keep current key" : "sk-…"} value={form.openai_api_key} onChange={set("openai_api_key")} autoComplete="off" />
              </div>
              <div>
                <label className="label">Chat model</label>
                <input className="input" value={form.openai_model} onChange={set("openai_model")} />
              </div>
              <div>
                <label className="label">Transcription model</label>
                <input className="input" value={form.openai_transcribe_model} onChange={set("openai_transcribe_model")} />
              </div>
            </div>
            {p.openai_api_key_set && (
              <button className="btn-danger mt-4" onClick={() => save({ openai_api_key: "" })}>
                Remove key (back to mock mode)
              </button>
            )}
          </Section>

          <Section title="Meta WhatsApp Business Platform" description="App-level settings for the webhook. Each school's own number and token are set in that school's Settings page.">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label flex items-center gap-2">App secret {p.meta_app_secret_set && <Badge color="green">Set</Badge>}</label>
                <input className="input font-mono" type="password" placeholder={p.meta_app_secret_set ? "Leave empty to keep current secret" : "Meta app secret"} value={form.meta_app_secret} onChange={set("meta_app_secret")} autoComplete="off" />
              </div>
              <div>
                <label className="label">Webhook verify token</label>
                <input className="input font-mono" value={form.meta_verify_token} onChange={set("meta_verify_token")} />
              </div>
              <div>
                <label className="label">Graph API version</label>
                <input className="input" value={form.meta_graph_version} onChange={set("meta_graph_version")} />
              </div>
            </div>
            <p className="mt-5 rounded-md bg-paper-2 p-3 text-sm text-ink-2">
              Webhook callback URL for the Meta app: <code className="font-mono">https://&lt;your-public-host&gt;/webhooks/whatsapp</code>. Subscribe to the <code>messages</code> field.
            </p>
          </Section>

          <div className="flex justify-end">
            <Button size="lg" onClick={() => save()}>
              Save settings
            </Button>
          </div>
        </div>
      )}
    </main>
  );
}

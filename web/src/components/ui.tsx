"use client";

import { Inbox } from "lucide-react";
import { Badge as BadgePrimitive, type BadgeProps } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";

export function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label?: string;
  disabled?: boolean;
}) {
  return (
    <label className="inline-flex cursor-pointer select-none items-center gap-2.5 text-sm text-ink-2">
      <Switch checked={checked} onCheckedChange={onChange} disabled={disabled} />
      {label && <span>{label}</span>}
    </label>
  );
}

const BADGE_VARIANTS: Record<string, BadgeProps["variant"]> = {
  green: "default",
  red: "destructive",
  amber: "warning",
  blue: "info",
  slate: "secondary",
  violet: "staff",
};

export function Badge({ color = "slate", children }: { color?: keyof typeof BADGE_VARIANTS; children: React.ReactNode }) {
  return <BadgePrimitive variant={BADGE_VARIANTS[color]}>{children}</BadgePrimitive>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-3xl">{title}</h1>
        {subtitle && <p className="mt-2 max-w-[60ch] text-sm text-muted-foreground">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="plastic flex flex-col items-center px-6 py-12 text-center [--t:var(--p-wed)]">
      <Inbox className="mb-3 size-6 text-ink-2" aria-hidden />
      <p className="font-medium text-ink">{title}</p>
      {hint && <p className="mt-1 max-w-[48ch] text-sm text-ink-2">{hint}</p>}
    </div>
  );
}

export function Section({ title, description, children }: { title: string; description?: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description && <CardDescription className="max-w-[70ch]">{description}</CardDescription>}
      </CardHeader>
      <CardContent className="pt-5">{children}</CardContent>
    </Card>
  );
}

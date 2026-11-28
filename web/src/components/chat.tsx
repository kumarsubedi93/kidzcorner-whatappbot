import Image from "next/image";
import { cn } from "@/lib/utils";

type Who = "parent" | "assistant" | "staff";

/** Round avatar: the KidzCorner mark for the assistant, initials for people. */
export function ChatAvatar({ who, name, className }: { who: Who; name?: string | null; className?: string }) {
  if (who === "assistant") {
    return (
      <span className={cn("grid size-8 shrink-0 place-items-center rounded-full bg-brand ring-2 ring-white", className)} aria-hidden>
        <Image src="/brand/kidzcorner-logo-white.png" alt="" width={20} height={18} className="h-[18px] w-auto" />
      </span>
    );
  }
  const initials =
    (name ?? "")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase())
      .join("") || (who === "staff" ? "S" : "P");
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-8 shrink-0 place-items-center rounded-full text-xs font-semibold ring-2 ring-white",
        who === "staff" ? "bg-violet-100 text-violet-700" : "bg-paper-3 text-emerald-800",
        className,
      )}
    >
      {initials}
    </span>
  );
}

/**
 * One message. `side="out"` sits on the right in the brand teal; `side="in"` on the left in soft grey.
 * Pass `showAvatar={false}` for follow-ups in a run from the same sender (keeps the column aligned).
 */
export function ChatBubble({
  side,
  who,
  name,
  label,
  time,
  status,
  showAvatar = true,
  children,
}: {
  side: "in" | "out";
  who: Who;
  name?: string | null;
  label?: React.ReactNode;
  time?: string;
  status?: React.ReactNode;
  showAvatar?: boolean;
  children: React.ReactNode;
}) {
  const out = side === "out";
  return (
    <div className={cn("flex flex-col", out ? "items-end" : "items-start")}>
      <div className={cn("flex max-w-[88%] items-end gap-2", out && "flex-row-reverse")}>
        {showAvatar ? <ChatAvatar who={who} name={name} /> : <span className="w-8 shrink-0" aria-hidden />}
        <div
          className={cn(
            "min-w-0 rounded-[20px] px-4 py-2.5 text-[0.9375rem] leading-snug",
            out ? "rounded-br-md bg-bubble-out text-white" : "rounded-bl-md bg-bubble-in text-ink",
            who === "staff" && !out && "bg-violet-50",
          )}
        >
          {label && <div className={cn("mb-0.5 text-xs font-semibold", out ? "text-white/90" : who === "staff" ? "text-violet-700" : "text-emerald-700")}>{label}</div>}
          <div className="whitespace-pre-wrap break-words">{children}</div>
        </div>
      </div>
      {(time || status) && (
        <div className={cn("mt-1 flex items-center gap-2 px-11 text-xs text-muted-foreground", out ? "flex-row-reverse" : "")}>
          {time && <span className="font-mono">{time}</span>}
          {status}
        </div>
      )}
    </div>
  );
}

/** "Assistant is typing" with three bouncing dots. */
export function TypingIndicator({ name = "Assistant" }: { name?: string }) {
  return (
    <div className="flex items-end gap-2" role="status" aria-live="polite">
      <ChatAvatar who="assistant" />
      <div className="flex items-center gap-1 rounded-[20px] rounded-bl-md bg-bubble-in px-4 py-3" aria-hidden>
        {[0, 150, 300].map((d) => (
          <span key={d} className="typing-dot size-1.5 rounded-full bg-slate-500" style={{ animationDelay: `${d}ms` }} />
        ))}
      </div>
      <span className="pb-1 text-xs text-muted-foreground">{name} is typing…</span>
    </div>
  );
}

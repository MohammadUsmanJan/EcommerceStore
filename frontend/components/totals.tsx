import { inr } from "@/lib/format";

export function Totals({ rows, total, note }: { rows: [string, string | number, boolean?][]; total: string; note?: string }) {
  return (
    <dl className="space-y-2 text-sm">
      {rows.map(([label, value, minus]) => (
        <div key={label} className="flex justify-between"><dt>{label}</dt><dd>{typeof value === "number" ? `${minus ? "− " : ""}${inr(value)}` : value}</dd></div>
      ))}
      <div className="flex justify-between border-t border-charcoal/20 pt-3 text-lg"><dt>Total</dt><dd>{inr(total)}</dd></div>
      {note && <p className="text-xs text-muted">{note}</p>}
    </dl>
  );
}

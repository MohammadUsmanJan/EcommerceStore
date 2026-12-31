import type { Address } from "@/lib/types";

export const emptyAddress: Address = { full_name: "", phone: "", line1: "", line2: "", city: "", state: "", pincode: "", country: "IN" };

const FIELDS: [keyof Address, string, string, boolean][] = [
  ["full_name", "Full name", "name", true], ["phone", "Mobile number", "tel", true], ["line1", "Address", "address-line1", true],
  ["line2", "Area, landmark (optional)", "address-line2", false], ["city", "City", "address-level2", true],
  ["state", "State", "address-level1", true], ["pincode", "PIN / postal code", "postal-code", true], ["country", "Country code (IN)", "country", true],
];

export function AddressFields({ value, onChange }: { value: Address; onChange: (a: Address) => void }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {FIELDS.map(([key, label, auto, required]) => (
        <label key={key} className={`label ${key.startsWith("line") ? "sm:col-span-2" : ""}`}>{label}
          <input className="input mt-1" autoComplete={auto} required={required} value={String(value[key] ?? "")} maxLength={key === "country" ? 2 : 200}
            onChange={(e) => onChange({ ...value, [key]: key === "country" ? e.target.value.toUpperCase() : e.target.value })} />
        </label>
      ))}
    </div>
  );
}

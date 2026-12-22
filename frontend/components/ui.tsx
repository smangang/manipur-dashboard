import Link from "next/link";
import type { ModuleFreshness, RecordMeta } from "@/lib/api";
import { formatDate } from "@/lib/format";

export const linkClass = "text-moss underline underline-offset-4 hover:decoration-2";
const fieldClass = "mt-1 block min-h-11 w-full border border-moss bg-white px-3 py-2";

/** Links out to an official site. */
export function Out({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} rel="noopener noreferrer" className={`${linkClass} break-words`}>
      {children}
    </a>
  );
}

export function SourceLine({
  meta,
  lastVerified,
}: {
  meta: RecordMeta;
  lastVerified?: string | null;
}) {
  return (
    <p className="mt-3 text-sm">
      Source: <Out href={meta.source_url}>{meta.source_name}</Out>. Read on{" "}
      {formatDate(meta.fetched_at)}.{" "}
      {lastVerified ? `Last verified ${formatDate(lastVerified)}.` : "Not yet verified by a person."}
    </p>
  );
}

export function Updated({ freshness }: { freshness: ModuleFreshness | undefined }) {
  if (!freshness?.newest_record_at) return null;
  const read = freshness.last_success_at ?? freshness.newest_record_at;
  return (
    <p className="mt-3 text-sm" data-testid="updated">
      Data updated {formatDate(read)}
      {freshness.automated ? "" : " by hand"}.{" "}
      <Link href="/sources" className={linkClass}>
        About the sources
      </Link>
    </p>
  );
}

export function Notice({ children }: { children: React.ReactNode }) {
  return <div className="mt-6 max-w-prose border-l-4 border-marigold bg-reed p-4">{children}</div>;
}

export function Tag({ children }: { children: React.ReactNode }) {
  return <span className="inline-block bg-reed px-2 py-0.5 text-sm">{children}</span>;
}

export function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-semibold">{label}</dt>
      <dd className="max-w-prose">{children}</dd>
    </div>
  );
}

export function TextField({
  label,
  name,
  value,
}: {
  label: string;
  name: string;
  value: string;
}) {
  return (
    <label className="block text-sm font-semibold">
      {label}
      <input
        type="search"
        name={name}
        defaultValue={value}
        maxLength={200}
        className={`${fieldClass} text-base font-normal`}
      />
    </label>
  );
}

export function SelectField({
  label,
  name,
  value,
  options,
}: {
  label: string;
  name: string;
  value: string;
  options: { value: string; label: string }[];
}) {
  return (
    <label className="block text-sm font-semibold">
      {label}
      <select name={name} defaultValue={value} className={`${fieldClass} text-base font-normal`}>
        <option value="">All</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

/** A plain GET form, so filters work without JavaScript and can be shared as a link. */
export function FilterForm({
  action,
  hidden = {},
  children,
}: {
  action: string;
  hidden?: Record<string, string>;
  children: React.ReactNode;
}) {
  return (
    <form action={action} role="search" className="mt-6 bg-reed p-4">
      {Object.entries(hidden).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-4">{children}</div>
      <button className="mt-4 min-h-11 bg-moss px-5 font-semibold text-white hover:bg-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-moss">
        Search
      </button>
    </form>
  );
}

export function href(path: string, params: Record<string, string>) {
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value));
  return query.size ? `${path}?${query}` : path;
}

export function Pager({
  path,
  params,
  page,
  pageSize,
  total,
}: {
  path: string;
  params: Record<string, string>;
  page: number;
  pageSize: number;
  total: number;
}) {
  const pages = Math.ceil(total / pageSize);
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pages" className="mt-10 flex items-center gap-6">
      {page > 1 && (
        <Link href={href(path, { ...params, page: String(page - 1) })} className={linkClass}>
          Previous
        </Link>
      )}
      <span>
        Page {page} of {pages}
      </span>
      {page < pages && (
        <Link href={href(path, { ...params, page: String(page + 1) })} className={linkClass}>
          Next
        </Link>
      )}
    </nav>
  );
}

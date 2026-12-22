import type { Metadata } from "next";
import { Out } from "@/components/ui";
import { type Source, list } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { MODULES } from "@/lib/site";

export const metadata: Metadata = { title: "Sources" };

const ROBOTS: Record<string, string> = {
  allowed: "Allowed",
  disallowed: "Not allowed",
  none: "No rules published",
  error: "Rules could not be read",
  unreachable: "Site could not be reached",
  unclear: "Unclear",
  unverified: "Not checked yet",
};
const TERMS: Record<string, string> = {
  allowed: "Allowed",
  restricted: "Needs permission",
  manual_only: "Unclear, so read by hand only",
  api_only: "Through its API only",
  none_published: "None found",
};

function Freshness({ source }: { source: Source }) {
  if (!source.enabled && !source.last_success_at) return <>Not read automatically</>;
  if (!source.last_success_at) return <strong>Stale: never read</strong>;
  return (
    <>
      {source.is_stale ? <strong>Stale: </strong> : "Up to date: "}
      {formatDate(source.last_success_at)}
    </>
  );
}

export default async function Sources() {
  const { items } = await list<{ items: Source[] }>("/meta/sources");
  return (
    <>
      <h1 className="text-3xl font-semibold">Sources</h1>
      <p className="mt-4 max-w-prose">
        Every official source this portal uses. We read a site automatically only when its rules for
        automated visitors allow it and its terms do not forbid it. The rest are switched off and
        used as manual references.
      </p>
      {MODULES.map(({ title, href }) => {
        const sources = items.filter((source) => `/${source.module}` === href);
        return (
          <section key={href} className="mt-10" aria-labelledby={title}>
            <h2 id={title} className="text-xl font-semibold">
              {title}
            </h2>
            {/* The table scrolls inside its own box on a phone. */}
            <div
              className="mt-3 overflow-x-auto"
              tabIndex={0}
              role="region"
              aria-label={`${title} sources`}
            >
              <table className="w-full min-w-[56rem] table-fixed border-collapse text-left text-sm">
                <thead>
                  <tr className="bg-reed">
                    <th className="w-[44%] p-3">Source</th>
                    <th className="p-3">Automatic reading</th>
                    <th className="p-3">Last read</th>
                    <th className="p-3">Rules for crawlers</th>
                    <th className="p-3">Terms of use</th>
                  </tr>
                </thead>
                <tbody>
                  {sources.map((source) => (
                    <tr key={source.id} className="border-t border-moss align-top" data-testid="source">
                      <td className="p-3">
                        <Out href={source.url}>{source.name}</Out>
                        {source.public_note && <p className="mt-1">{source.public_note}</p>}
                        {source.last_run?.status === "failed" && (
                          <p className="mt-1 font-semibold">
                            Last attempt failed on {formatDate(source.last_run.started_at)}.
                          </p>
                        )}
                      </td>
                      <td className="p-3">
                        {source.enabled ? `On${source.cadence ? `, ${source.cadence}` : ""}` : "Off"}
                      </td>
                      <td className="p-3">
                        <Freshness source={source} />
                      </td>
                      <td className="p-3">{ROBOTS[source.robots_status] ?? source.robots_status}</td>
                      <td className="p-3">{TERMS[source.tos_status] ?? source.tos_status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </>
  );
}

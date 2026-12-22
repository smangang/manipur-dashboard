import Link from "next/link";
import { type ModuleFreshness, list } from "@/lib/api";
import { count, formatDate } from "@/lib/format";
import { MODULES } from "@/lib/site";

const NOUNS: Record<string, string> = { schemes: "scheme", jobs: "job notice", projects: "project" };

export default async function Home() {
  // The home page must stay useful when the API is down.
  const modules = await list<{ modules: ModuleFreshness[] }>("/meta/freshness")
    .then((report) => report.modules)
    .catch((error) => {
      console.error("freshness unavailable", error);
      return null;
    });
  return (
    <>
      <h1 className="max-w-2xl text-3xl font-semibold leading-tight md:text-4xl">
        Official public information for Manipur, with a link to every source
      </h1>
      <p className="mt-4 max-w-prose">
        An independent, read-only portal. This is an early version: schemes, jobs and projects are
        here, and the MGNREGA section is being built.
      </p>
      <ul className="mt-10 grid gap-x-10 gap-y-8 md:grid-cols-2">
        {MODULES.map(({ href, title, description }) => {
          const data = modules?.find((item) => `/${item.module}` === href);
          return (
            <li key={href} className="border-t-2 border-moss pt-4">
              <h2 className="text-xl font-semibold">
                <Link href={href} className="text-moss underline underline-offset-4">
                  {title}
                </Link>
              </h2>
              <p className="mt-2">{description}</p>
              {data && (
                <p className="mt-2 text-sm font-semibold">
                  {data.newest_record_at
                    ? `${count(data.record_count, NOUNS[data.module] ?? "record")}, updated ${formatDate(
                        data.last_success_at ?? data.newest_record_at,
                      )}`
                    : "No data yet"}
                </p>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}

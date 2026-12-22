import type { Metadata } from "next";
import Link from "next/link";
import {
  Fact,
  FilterForm,
  Notice,
  Out,
  Pager,
  SelectField,
  SourceLine,
  TextField,
  Updated,
  href,
  linkClass,
} from "@/components/ui";
import {
  type Job,
  type JobPage,
  type SearchParams,
  type Source,
  freshness,
  list,
  pageNumber,
  readFilters,
} from "@/lib/api";
import { count, formatDate, formatNumber } from "@/lib/format";

export const metadata: Metadata = { title: "Jobs" };

const TABS = { "": "Open", closing: "Closing in 7 days", expired: "Closed" } as const;

function ClosingDate({ job }: { job: Job }) {
  if (!job.last_date) return <>Not known yet. Check the official notification.</>;
  return (
    <>
      {formatDate(job.last_date)}
      {job.needs_review && " (read automatically, please confirm)"}
    </>
  );
}

function JobCard({ job }: { job: Job }) {
  return (
    <li className="border-t border-moss py-5" data-testid="job">
      <h3 className="max-w-3xl text-lg font-semibold">{job.post_name}</h3>
      <dl className="mt-3 grid gap-x-8 gap-y-3 sm:grid-cols-3">
        <Fact label={job.status === "expired" ? "Closed on" : "Last date to apply"}>
          <ClosingDate job={job} />
        </Fact>
        {job.vacancies && <Fact label="Vacancies">{formatNumber(job.vacancies)}</Fact>}
        {job.department && <Fact label="Department">{job.department}</Fact>}
        {job.district && <Fact label="District">{job.district}</Fact>}
        {job.pay_scale && <Fact label="Pay">{job.pay_scale}</Fact>}
        {job.qualification && (
          <div className="sm:col-span-3">
            <Fact label="Qualification">{job.qualification}</Fact>
          </div>
        )}
      </dl>
      <p className="mt-3 flex flex-wrap gap-x-6 gap-y-2">
        {job.notification_url && <Out href={job.notification_url}>Official notification</Out>}
        {job.apply_url && job.status === "active" && (
          <Out href={job.apply_url}>Apply on the official site</Out>
        )}
      </p>
      <SourceLine meta={job.meta} />
    </li>
  );
}

export default async function Jobs({ searchParams }: { searchParams: SearchParams }) {
  const { page, tab, ...filters } = await readFilters(searchParams, [
    "q",
    "department",
    "district",
    "qualification",
    "tab",
    "page",
  ]);
  const view = tab in TABS ? (tab as keyof typeof TABS) : "";
  const [jobs, closing, updated, sources] = await Promise.all([
    list<JobPage>("/jobs", {
      ...filters,
      status: view === "expired" ? "expired" : "active",
      page: pageNumber(page),
    }),
    view === "closing" ? list<{ items: Job[] }>("/jobs/expiring") : null,
    freshness("jobs"),
    list<{ items: Source[] }>("/meta/sources"),
  ]);
  const shown = closing?.items ?? jobs.items;
  const total = closing?.items.length ?? jobs.total;
  const filtered = !closing && Object.values(filters).some(Boolean);
  const jobSources = sources.items.filter((source) => source.module === "jobs");

  return (
    <>
      <h1 className="text-3xl font-semibold">Government jobs</h1>
      <p className="mt-4 max-w-prose">
        Public job notices, with closing dates and links to the official notification.
      </p>
      <Updated freshness={updated} />

      <nav aria-label="Job notices" className="mt-8 border-b border-moss">
        <ul className="flex flex-wrap gap-x-6">
          {Object.entries(TABS).map(([value, label]) => (
            <li key={value}>
              <Link
                href={href("/jobs", { tab: value })}
                aria-current={view === value ? "page" : undefined}
                className={`inline-block border-b-4 py-3 ${
                  view === value ? "border-marigold font-semibold" : "border-transparent text-moss"
                }`}
              >
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>

      {!closing && (
        <FilterForm action="/jobs" hidden={view ? { tab: view } : {}}>
          <TextField label="Search" name="q" value={filters.q} />
          <SelectField
            label="Department"
            name="department"
            value={filters.department}
            options={jobs.facets.departments.map((d) => ({ value: d, label: d }))}
          />
          {jobs.facets.districts.length > 0 && (
            <SelectField
              label="District"
              name="district"
              value={filters.district}
              options={jobs.facets.districts.map((d) => ({ value: d, label: d }))}
            />
          )}
          <TextField label="Qualification" name="qualification" value={filters.qualification} />
        </FilterForm>
      )}

      {total > 0 ? (
        <>
          <h2 className="mt-8 text-xl font-semibold">{count(total, "notice")}</h2>
          <ul className="mt-4">
            {shown.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </ul>
        </>
      ) : (
        <Notice>
          <h2 className="font-semibold">
            {filtered
              ? "No notices match your search"
              : view === "expired"
                ? "No closed notices yet"
                : view === "closing"
                  ? "No notices we track close in the next 7 days"
                  : "No open notices in the sources we read"}
          </h2>
          {filtered ? (
            <Link href={href("/jobs", { tab: view })} className={`${linkClass} mt-2 inline-block`}>
              Clear search and filters
            </Link>
          ) : (
            <p className="mt-2">
              Other vacancies may be open. This portal does not cover every recruiting body yet, so
              also check the official sites below.{" "}
              {view !== "expired" && Boolean(updated?.record_count) && (
                <Link href={href("/jobs", { tab: "expired" })} className={linkClass}>
                  See closed notices
                </Link>
              )}
            </p>
          )}
        </Notice>
      )}
      {!closing && (
        <Pager
          path="/jobs"
          params={{ ...filters, tab: view }}
          page={jobs.page}
          pageSize={jobs.page_size}
          total={jobs.total}
        />
      )}

      <section aria-labelledby="elsewhere" className="mt-12">
        <h2 id="elsewhere" className="text-xl font-semibold">
          Official places to look for jobs
        </h2>
        <ul className="mt-4 space-y-2">
          {jobSources.map((source) => (
            <li key={source.id}>
              <Out href={source.url}>{source.name}</Out>
              {source.enabled ? " (included on this page)" : " (not included here)"}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

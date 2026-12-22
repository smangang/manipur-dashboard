import type { Metadata } from "next";
import Link from "next/link";
import { Amount, STATUS } from "@/components/project";
import {
  Fact,
  FilterForm,
  Notice,
  Pager,
  SelectField,
  SourceLine,
  Tag,
  TextField,
  Updated,
  href,
  linkClass,
} from "@/components/ui";
import {
  type Project,
  type ProjectPage,
  type ProjectSummary,
  type SearchParams,
  freshness,
  list,
  pageNumber,
  readFilters,
} from "@/lib/api";
import { count, formatDate, formatLakh, formatNumber } from "@/lib/format";

export const metadata: Metadata = { title: "Projects" };

const TABS = { "": "In progress", Completed: "Completed", all: "All" } as const;
const options = (values: string[]) => values.map((value) => ({ value, label: value }));

function Total({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="border-t-2 border-moss pt-3">
      <dt className="text-sm font-semibold">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold">{children}</dd>
    </div>
  );
}

function Totals({ summary }: { summary: ProjectSummary }) {
  const { counted, doubtful, project_count: total } = summary;
  const missing = total - counted - doubtful;
  return (
    <section aria-labelledby="totals" className="mt-10">
      <h2 id="totals" className="text-xl font-semibold">
        {count(total, "project")}
      </h2>
      {counted > 0 && (
        <dl className="mt-4 grid gap-6 sm:grid-cols-3" data-testid="totals">
          <Total label="Approved cost">{formatLakh(summary.approved_project_cost ?? 0)}</Total>
          <Total label="Funds used">{formatLakh(summary.fund_utilized ?? 0)}</Total>
          <Total label="Share used">
            {summary.utilisation_pct === null ? "Not known" : `${summary.utilisation_pct}%`}
          </Total>
        </dl>
      )}
      {counted > 0 ? (
        <Notice>
          <p>
            Treat these totals as rough. The official site labels every amount in lakhs, but some
            look like rupees.{" "}
            {doubtful > 0 &&
              `So we leave out ${count(doubtful, "project")} listed at Rs 100 crore or more, or with spending far above the approved cost, although some of them are real. `}
            Parts of one scheme sometimes each show its full cost, and many projects show no
            spending.
          </p>
        </Notice>
      ) : (
        doubtful > 0 && (
          <Notice>
            <p>
              There are no totals here, because the published amounts are too large to trust. The
              official site labels them in lakhs, but some look like rupees.
            </p>
          </Notice>
        )
      )}
      {missing > 0 && (
        <p className="mt-3 text-sm">{count(missing, "project")} without published amounts.</p>
      )}
    </section>
  );
}

function Districts({
  summary,
  link,
}: {
  summary: ProjectSummary;
  link: (district: string) => string;
}) {
  const most = Math.max(...summary.districts.map((d) => d.project_count));
  return (
    <details className="mt-6">
      <summary className="min-h-11 cursor-pointer py-2 font-semibold text-moss">
        Compare districts
      </summary>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Projects by district">
        <table className="w-full min-w-[36rem] text-left text-sm">
          <thead>
            <tr className="bg-reed">
              <th className="p-2">District</th>
              <th className="w-2/5 p-2">Projects</th>
              <th className="p-2 text-right">Approved cost</th>
              <th className="p-2 text-right">Left out of cost</th>
            </tr>
          </thead>
          <tbody>
            {summary.districts.map((d) => (
              <tr key={d.district} className="border-t border-reed">
                <td className="p-2">
                  {d.district ? (
                    <Link href={link(d.district)} className={linkClass}>
                      {d.district}
                    </Link>
                  ) : (
                    "Not stated"
                  )}
                </td>
                <td className="p-2">
                  <span className="flex items-center gap-2">
                    <span
                      aria-hidden="true"
                      className="h-3 rounded-r bg-moss"
                      style={{ width: `${(80 * d.project_count) / most}%` }}
                    />
                    {formatNumber(d.project_count)}
                  </span>
                </td>
                <td className="p-2 text-right tabular-nums">
                  {d.counted > 0 ? formatLakh(d.approved_project_cost ?? 0) : "Not known"}
                </td>
                <td className="p-2 text-right tabular-nums">
                  {formatNumber(d.project_count - d.counted)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function ProjectCard({ project }: { project: Project }) {
  return (
    <li className="border-t border-moss py-5" data-testid="project">
      <h3 className="max-w-3xl text-lg font-semibold">
        <Link href={`/projects/${project.id}`} className={`${linkClass} break-words`}>
          {project.project_name}
        </Link>
      </h3>
      <p className="mt-2 flex flex-wrap gap-2">
        <Tag>{project.status ? (STATUS[project.status] ?? project.status) : "Status not stated"}</Tag>
        {project.financial_year && <Tag>{project.financial_year}</Tag>}
        {project.sector && <Tag>{project.sector}</Tag>}
      </p>
      <dl className="mt-3 grid gap-x-8 gap-y-3 sm:grid-cols-3">
        <Fact label="Department">{project.department ?? "Not stated"}</Fact>
        <Fact label="District">{project.district ?? "Not stated"}</Fact>
        <Fact label="Latest progress report">
          {project.latest_progress || project.latest_update_date
            ? `${project.latest_progress ?? "No status given"} (${
                project.latest_update_date ? formatDate(project.latest_update_date) : "no date given"
              })`
            : "None found"}
        </Fact>
        <Fact label="Approved cost">
          <Amount value={project.approved_project_cost} project={project} />
        </Fact>
        <Fact label="Funds used">
          <Amount value={project.fund_utilized} project={project} />
        </Fact>
        {!project.amounts_doubtful && project.utilisation_pct !== null && (
          <Fact label="Share used">{formatNumber(project.utilisation_pct)}%</Fact>
        )}
      </dl>
      <SourceLine meta={project.meta} />
    </li>
  );
}

export default async function Projects({ searchParams }: { searchParams: SearchParams }) {
  const { page, status, ...filters } = await readFilters(searchParams, [
    "q",
    "department",
    "district",
    "sector",
    "financial_year",
    "source_of_funding",
    "status",
    "page",
  ]);
  const view = status in TABS ? (status as keyof typeof TABS) : "";
  const query = { ...filters, status: view };
  const [projects, summary, updated] = await Promise.all([
    list<ProjectPage>("/projects", { ...query, page: pageNumber(page) }),
    list<ProjectSummary>("/projects/summary", query),
    freshness("projects"),
  ]);
  const { facets } = projects;
  const filtered = Object.values(filters).some(Boolean);

  return (
    <>
      <h1 className="text-3xl font-semibold">Government projects</h1>
      <p className="mt-4 max-w-prose">
        Development projects listed on DARPAN, the state&apos;s project monitoring site: what was
        approved, what has been spent and the latest progress report. DARPAN still marks
        many projects as in progress after a report says they are completed, so check the latest
        report.
      </p>
      <Updated freshness={updated} />
      {!updated?.record_count ? (
        <Notice>
          <h2 className="font-semibold">No projects have been loaded yet</h2>
        </Notice>
      ) : (
        <>
          <nav aria-label="Project status" className="mt-8 border-b border-moss">
            <ul className="flex flex-wrap gap-x-6">
              {Object.entries(TABS).map(([value, label]) => (
                <li key={value}>
                  <Link
                    href={href("/projects", { ...filters, status: value })}
                    aria-current={view === value ? "page" : undefined}
                    className={`inline-block border-b-4 py-3 ${
                      view === value
                        ? "border-marigold font-semibold"
                        : "border-transparent text-moss"
                    }`}
                  >
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <FilterForm action="/projects" hidden={view ? { status: view } : {}}>
            <TextField label="Search by name or code" name="q" value={filters.q} />
            <SelectField
              label="Department"
              name="department"
              value={filters.department}
              options={options(facets.departments)}
            />
            <SelectField
              label="District"
              name="district"
              value={filters.district}
              options={options(facets.districts)}
            />
            <SelectField
              label="Financial year"
              name="financial_year"
              value={filters.financial_year}
              options={options(facets.financial_years.toReversed())}
            />
            <SelectField
              label="Funding source"
              name="source_of_funding"
              value={filters.source_of_funding}
              options={options(facets.sources_of_funding)}
            />
            <SelectField
              label="Sector (few are stated)"
              name="sector"
              value={filters.sector}
              options={options(facets.sectors)}
            />
          </FilterForm>
          {filtered && (
            <Link
              href={href("/projects", { status: view })}
              className={`${linkClass} mt-4 inline-block`}
            >
              Clear search and filters
            </Link>
          )}

          {projects.total === 0 ? (
            <Notice>
              <h2 className="font-semibold">No projects match your search</h2>
            </Notice>
          ) : (
            <>
              <Totals summary={summary} />
              {summary.districts.length > 1 && (
                <Districts
                  summary={summary}
                  link={(district) => href("/projects", { ...query, district })}
                />
              )}
              <p className="mt-4">
                {/* A plain link: the file is built by this site's own download route. */}
                <a href={href("/projects/download", query)} className={linkClass} download>
                  Download these projects (CSV)
                </a>
              </p>
              <h2 className="mt-10 text-xl font-semibold">Newest on DARPAN first</h2>
              <ul className="mt-4">
                {projects.items.map((project) => (
                  <ProjectCard key={project.id} project={project} />
                ))}
              </ul>
            </>
          )}
          <Pager
            path="/projects"
            params={query}
            page={projects.page}
            pageSize={projects.page_size}
            total={projects.total}
          />
        </>
      )}
    </>
  );
}

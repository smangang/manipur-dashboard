import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { Amount, STATUS } from "@/components/project";
import { Fact, Notice, SourceLine, Tag, linkClass } from "@/components/ui";
import { type ProjectDetail, api } from "@/lib/api";
import { count, formatDate, formatNumber } from "@/lib/format";

type Props = { params: Promise<{ id: string }> };

const getProject = cache(async (id: string) =>
  /^\d{1,12}$/.test(id) ? api<ProjectDetail>(`/projects/${id}`) : null,
);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const project = await getProject((await params).id);
  return { title: project?.project_name ?? "Project not found" };
}

const UNKNOWN = "Not stated in the source we read.";

export default async function ProjectPage({ params }: Props) {
  const project = await getProject((await params).id);
  if (!project) notFound();
  const { approved_project_cost: cost, fund_utilized: used } = project;
  return (
    <article>
      <Link href="/projects" className={linkClass}>
        All projects
      </Link>
      <h1 className="mt-4 max-w-3xl break-words text-3xl font-semibold leading-tight">
        {project.project_name}
      </h1>
      <p className="mt-3 flex flex-wrap gap-2">
        <Tag>{project.status ? (STATUS[project.status] ?? project.status) : "Status not stated"}</Tag>
        {project.financial_year && <Tag>{project.financial_year}</Tag>}
      </p>
      {project.amounts_doubtful && (
        <Notice>
          <p>
            The amounts below may be wrong. The official site labels them in lakhs, but some offices
            appear to enter rupees. We show them as published and leave them out of our totals.
          </p>
        </Notice>
      )}
      {!project.amounts_doubtful && cost !== null && used !== null && used > cost && (
        <Notice>
          <p>The official site shows more spent than was approved for this project.</p>
        </Notice>
      )}
      <dl className="mt-8 grid gap-x-8 gap-y-6 sm:grid-cols-2">
        <Fact label="Approved cost">
          <Amount value={cost} project={project} />
        </Fact>
        <Fact label="Funds used">
          <Amount value={used} project={project} />
          {!project.amounts_doubtful &&
            project.utilisation_pct !== null &&
            ` (${formatNumber(project.utilisation_pct)}% of the approved cost)`}
        </Fact>
        <Fact label="Department">{project.department ?? UNKNOWN}</Fact>
        <Fact label="District">{project.district ?? UNKNOWN}</Fact>
        <Fact label="Funding source">{project.source_of_funding ?? UNKNOWN}</Fact>
        <Fact label="Sector">{project.sector ?? UNKNOWN}</Fact>
        <Fact label="Physical progress">{project.physical_progress ?? UNKNOWN}</Fact>
        <Fact label="Financial progress">{project.financial_progress ?? UNKNOWN}</Fact>
        <Fact label="Start date">
          {project.project_start_date ? formatDate(project.project_start_date) : UNKNOWN}
        </Fact>
        <Fact label="Added to DARPAN">
          {project.listed_on ? formatDate(project.listed_on) : UNKNOWN}
        </Fact>
        <Fact label="Project code">
          <span className="break-words">{project.project_code}</span>
          {project.same_code_count > 0 &&
            ` (also used by ${count(project.same_code_count, "other project")})`}
        </Fact>
      </dl>

      <section aria-labelledby="updates" className="mt-10">
        <h2 id="updates" className="text-xl font-semibold">
          Progress reports
        </h2>
        {project.updates.length === 0 ? (
          <p className="mt-3 max-w-prose">
            We found no progress report that clearly belongs to this project.
          </p>
        ) : (
          <>
            <p className="mt-3 max-w-prose text-sm">
              As written by the department, listed by the date each was approved.
            </p>
            <ol className="mt-4 border-l-2 border-moss">
              {project.updates.map((update, i) => (
                <li key={i} className="py-2 pl-4" data-testid="update">
                  <p className="text-sm font-semibold">
                    {update.approve_date ? formatDate(update.approve_date) : "No date given"}
                  </p>
                  <p className="break-words">
                    {update.progress_status ?? "No status given"}
                    {update.phase && ` (phase: ${update.phase})`}
                  </p>
                </li>
              ))}
            </ol>
          </>
        )}
      </section>
      <div className="mt-8 border-t border-moss">
        <SourceLine meta={project.meta} />
      </div>
    </article>
  );
}

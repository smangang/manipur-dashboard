import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { Fact, Notice, Out, SourceLine, Tag, linkClass } from "@/components/ui";
import { type Scheme, api } from "@/lib/api";
import { LEVELS } from "@/lib/site";

type Props = { params: Promise<{ slug: string }> };

const getScheme = cache(async (slug: string) =>
  // Slugs are lower case words joined by hyphens; anything else cannot exist.
  /^[a-z0-9-]{1,200}$/.test(slug) ? api<Scheme>(`/schemes/${slug}`) : null,
);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const scheme = await getScheme((await params).slug);
  return { title: scheme?.scheme_name ?? "Scheme not found" };
}

const UNKNOWN = "Not stated in the source we read.";

export default async function SchemeDetail({ params }: Props) {
  const scheme = await getScheme((await params).slug);
  if (!scheme) notFound();
  return (
    <article>
      <Link href="/schemes" className={linkClass}>
        All schemes
      </Link>
      <h1 className="mt-4 max-w-3xl text-3xl font-semibold leading-tight">{scheme.scheme_name}</h1>
      <p className="mt-3 flex flex-wrap gap-2">
        <Tag>{scheme.category.name}</Tag>
        {scheme.level && <Tag>{LEVELS[scheme.level]}</Tag>}
      </p>
      {scheme.status === "closed" && (
        <Notice>
          <p className="font-semibold">This scheme has closed.</p>
        </Notice>
      )}
      {scheme.source_changed && (
        <Notice>
          <p>The official page has changed since we read it. These details may be out of date.</p>
        </Notice>
      )}
      <dl className="mt-8 space-y-6">
        <Fact label="Department">{scheme.department ?? UNKNOWN}</Fact>
        <Fact label="Who can apply">{scheme.eligibility ?? UNKNOWN}</Fact>
        <Fact label="What it offers">{scheme.benefits ?? UNKNOWN}</Fact>
        <Fact label="Documents needed">{scheme.documents_required ?? UNKNOWN}</Fact>
        {scheme.apply_url && scheme.status !== "closed" && (
          <Fact label="How to apply">
            <Out href={scheme.apply_url}>
              {/\.pdf$/i.test(scheme.apply_url) ? "Official application form (PDF)" : "Official application site"}
            </Out>
          </Fact>
        )}
        {scheme.official_page_url && (
          <Fact label="Official page">
            <Out href={scheme.official_page_url}>{new URL(scheme.official_page_url).host}</Out>
          </Fact>
        )}
        {scheme.review_note && <Fact label="Still to be checked">{scheme.review_note}</Fact>}
      </dl>
      <div className="mt-8 border-t border-moss">
        <SourceLine meta={scheme.meta} lastVerified={scheme.last_verified} />
      </div>
    </article>
  );
}

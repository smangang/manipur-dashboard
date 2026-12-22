import type { Metadata } from "next";
import Link from "next/link";
import {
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
  type Category,
  type SchemePage,
  type SearchParams,
  freshness,
  list,
  pageNumber,
  readFilters,
} from "@/lib/api";
import { count } from "@/lib/format";
import { LEVELS } from "@/lib/site";

export const metadata: Metadata = { title: "Schemes" };

export default async function Schemes({ searchParams }: { searchParams: SearchParams }) {
  const { page, ...filters } = await readFilters(searchParams, [
    "q",
    "category",
    "department",
    "level",
    "page",
  ]);
  if (!(filters.level in LEVELS)) filters.level = "";
  const [schemes, categories, updated] = await Promise.all([
    list<SchemePage>("/schemes", { ...filters, page: pageNumber(page) }),
    list<{ items: Category[] }>("/schemes/categories"),
    freshness("schemes"),
  ]);
  const filtered = Object.values(filters).some(Boolean);

  return (
    <>
      <h1 className="text-3xl font-semibold">Government schemes</h1>
      <p className="mt-4 max-w-prose">
        Who can apply, what each scheme offers and where to apply, with a link to the official page.
      </p>
      <Updated freshness={updated} />
      <Notice>
        These entries were compiled from official pages and have not all been checked by a person.
        Confirm amounts and eligibility with the department before you apply.
      </Notice>

      <FilterForm action="/schemes">
        <TextField label="Search" name="q" value={filters.q} />
        <SelectField
          label="Category"
          name="category"
          value={filters.category}
          options={categories.items.map((c) => ({ value: c.slug, label: c.name }))}
        />
        <SelectField
          label="Department"
          name="department"
          value={filters.department}
          options={schemes.facets.departments.map((d) => ({ value: d, label: d }))}
        />
        <SelectField
          label="Level"
          name="level"
          value={filters.level}
          options={Object.entries(LEVELS).map(([value, label]) => ({ value, label }))}
        />
      </FilterForm>

      {!filtered && (
        <section aria-labelledby="categories">
          <h2 id="categories" className="mt-10 text-xl font-semibold">
            Browse by category
          </h2>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2 md:grid-cols-3">
            {categories.items.map((category) => (
              <li key={category.slug}>
                <Link
                  href={href("/schemes", { category: category.slug })}
                  className="block h-full border border-moss p-3 hover:bg-reed"
                >
                  <span className="font-semibold text-moss">{category.name}</span>
                  <span className="block text-sm">{count(category.scheme_count, "scheme")}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <h2 className="mt-10 text-xl font-semibold">
        {filtered ? `${count(schemes.total, "scheme")} found` : `All ${count(schemes.total, "scheme")}`}
      </h2>
      {filtered && (
        <Link href="/schemes" className={`${linkClass} mt-2 inline-block`}>
          Clear search and filters
        </Link>
      )}
      <ul className="mt-4">
        {schemes.items.map((scheme) => (
          <li key={scheme.id} className="border-t border-moss py-5" data-testid="scheme">
            <h3 className="text-lg font-semibold">
              <Link href={`/schemes/${scheme.slug}`} className={linkClass}>
                {scheme.scheme_name}
              </Link>
            </h3>
            <p className="mt-2 flex flex-wrap gap-2">
              <Tag>{scheme.category.name}</Tag>
              {scheme.level && <Tag>{LEVELS[scheme.level]}</Tag>}
              {scheme.status === "closed" && <Tag>Closed</Tag>}
            </p>
            <p className="mt-2 max-w-prose">
              {scheme.benefits ??
                scheme.eligibility ??
                "We do not have a description of this scheme yet. See the official source."}
            </p>
            <SourceLine meta={scheme.meta} lastVerified={scheme.last_verified} />
          </li>
        ))}
      </ul>
      <Pager
        path="/schemes"
        params={filters}
        page={schemes.page}
        pageSize={schemes.page_size}
        total={schemes.total}
      />
    </>
  );
}

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NAV, SITE_NAME } from "@/lib/site";

export function SiteHeader() {
  const pathname = usePathname();
  return (
    <header className="border-b-4 border-marigold bg-ink text-white">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:block focus:bg-white focus:p-3 focus:text-ink"
      >
        Skip to content
      </a>
      <div className="mx-auto max-w-5xl px-4 py-4 md:flex md:items-center md:justify-between">
        <Link href="/" className="text-lg font-semibold focus-visible:outline-white">
          {SITE_NAME}
        </Link>
        <nav aria-label="Main" className="mt-2 md:mt-0">
          <ul className="flex flex-wrap gap-x-5">
            {NAV.map(({ href, title }) => {
              const current = pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
              return (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={current ? "page" : undefined}
                    className={`inline-block border-b-2 py-2 hover:border-white focus-visible:outline-white ${
                      current ? "border-marigold" : "border-transparent"
                    }`}
                  >
                    {title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}

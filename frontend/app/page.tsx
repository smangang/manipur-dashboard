import Link from "next/link";
import { MODULES } from "@/lib/site";

export default function Home() {
  return (
    <>
      <h1 className="max-w-2xl text-3xl font-semibold leading-tight md:text-4xl">
        Official public information for Manipur, with a link to every source
      </h1>
      <p className="mt-4 max-w-prose">
        An independent, read-only portal. This is an early version: the sections below are being
        built and do not show data yet.
      </p>
      <ul className="mt-10 grid gap-x-10 gap-y-8 md:grid-cols-2">
        {MODULES.map(({ href, title, description }) => (
          <li key={href} className="border-t-2 border-moss pt-4">
            <h2 className="text-xl font-semibold">
              <Link href={href} className="text-moss underline underline-offset-4">
                {title}
              </Link>
            </h2>
            <p className="mt-2">{description}</p>
          </li>
        ))}
      </ul>
    </>
  );
}

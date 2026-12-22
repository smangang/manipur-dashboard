import Link from "next/link";
import { linkClass } from "@/components/ui";

export default function NotFound() {
  return (
    <>
      <h1 className="text-3xl font-semibold">Page not found</h1>
      <p className="mt-4 max-w-prose">
        It may have been removed. Try the{" "}
        <Link href="/schemes" className={linkClass}>
          schemes
        </Link>{" "}
        or{" "}
        <Link href="/jobs" className={linkClass}>
          jobs
        </Link>{" "}
        page.
      </p>
    </>
  );
}

import type { Metadata } from "next";
import { SiteHeader } from "@/components/SiteHeader";
import { DEFAULT_DISCLAIMER, SITE_NAME } from "@/lib/site";
import "./globals.css";

// Rendered per request so that DISCLAIMER_TEXT is read at run time, not baked into the build.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { default: SITE_NAME, template: `%s | ${SITE_NAME}` },
  description: "Independent, read-only portal of official public information for Manipur.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col">
        <SiteHeader />
        <main id="content" className="mx-auto w-full max-w-5xl flex-1 px-4 py-10">
          {children}
        </main>
        <footer className="bg-reed">
          <p className="mx-auto max-w-5xl px-4 py-6 text-sm" data-testid="disclaimer">
            {process.env.DISCLAIMER_TEXT || DEFAULT_DISCLAIMER}
          </p>
        </footer>
      </body>
    </html>
  );
}

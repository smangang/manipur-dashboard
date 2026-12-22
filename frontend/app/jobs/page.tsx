import type { Metadata } from "next";
import { ComingSoon } from "@/components/ComingSoon";

export const metadata: Metadata = { title: "Jobs" };

export default function Page() {
  return (
    <ComingSoon title="Jobs">
      Public job notices, with closing dates and links to the official notification.
    </ComingSoon>
  );
}

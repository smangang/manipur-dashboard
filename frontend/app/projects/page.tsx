import type { Metadata } from "next";
import { ComingSoon } from "@/components/ComingSoon";

export const metadata: Metadata = { title: "Projects" };

export default function Page() {
  return (
    <ComingSoon title="Projects">
      Major development projects: cost, funds used and progress.
    </ComingSoon>
  );
}

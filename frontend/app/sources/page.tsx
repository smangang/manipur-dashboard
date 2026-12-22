import type { Metadata } from "next";
import { ComingSoon } from "@/components/ComingSoon";

export const metadata: Metadata = { title: "Sources" };

export default function Page() {
  return (
    <ComingSoon title="Sources">
      Every official source this portal uses, and when each was last read.
    </ComingSoon>
  );
}

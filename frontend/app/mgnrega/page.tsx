import type { Metadata } from "next";
import { ComingSoon } from "@/components/ComingSoon";

export const metadata: Metadata = { title: "MGNREGA" };

export default function Page() {
  return (
    <ComingSoon title="MGNREGA">
      Rural employment spending and works, by district, block and village.
    </ComingSoon>
  );
}

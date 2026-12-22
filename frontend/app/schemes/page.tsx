import type { Metadata } from "next";
import { ComingSoon } from "@/components/ComingSoon";

export const metadata: Metadata = { title: "Schemes" };

export default function Page() {
  return (
    <ComingSoon title="Schemes">
      Government schemes: who can apply, what they offer and where to apply.
    </ComingSoon>
  );
}

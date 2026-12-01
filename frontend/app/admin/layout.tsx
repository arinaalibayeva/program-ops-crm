import { NavDock } from "@/components/nav-dock";
import { PastCohortBanner } from "@/components/past-cohort-banner";
import { SyncError } from "@/components/sync-error";
import { TourProvider } from "@/components/tour";
import { CohortProvider } from "@/lib/store";

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <CohortProvider>
      <TourProvider>
        <div className="relative min-h-screen">
          {/* Edge to edge; the bottom padding keeps content clear of the dock. */}
          <main className="w-full px-4 pt-8 pb-32 sm:px-6 lg:px-10">
            <PastCohortBanner />
            {children}
          </main>
          <NavDock />
          <SyncError />
        </div>
      </TourProvider>
    </CohortProvider>
  );
}

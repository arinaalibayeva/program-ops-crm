// Public pages for participants: no admin navigation. They only load the one
// event, never the cohort.
export default function CheckinLayout({ children }: { children: React.ReactNode }) {
  return <div className="min-h-screen">{children}</div>;
}

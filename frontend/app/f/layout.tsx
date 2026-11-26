// Public forms: no admin navigation. They only load the one form, never the cohort.
export default function FormLayout({ children }: { children: React.ReactNode }) {
  return <div className="min-h-screen">{children}</div>;
}

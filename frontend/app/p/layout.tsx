// A participant's or team's own page, opened from a private link: no admin
// navigation and no sign-in. It loads only what's theirs.
export default function PersonalLayout({ children }: { children: React.ReactNode }) {
  return <div className="min-h-screen bg-muted/40">{children}</div>;
}

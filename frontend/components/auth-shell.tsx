// The frame around the sign-in, sign-up and account-link pages: the app's name
// over a centered card, on the same background as the dashboard.

export function AuthShell({
  title,
  description,
  children,
  footer,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 px-4 py-10">
      <div className="text-3xl font-semibold tracking-tight text-foreground">Program Ops</div>
      <section className="w-full max-w-md">
        <div className="w-full space-y-7 rounded-2xl border bg-card p-7 shadow-[0_12px_40px_-20px_rgb(18_40_72/0.25)] sm:p-9">
          <div className="space-y-1.5 text-center">
            <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
            {description && <p className="text-sm text-muted-foreground">{description}</p>}
          </div>
          {children}
        </div>
        {footer && <p className="mt-6 text-center text-sm text-muted-foreground">{footer}</p>}
      </section>
    </main>
  );
}

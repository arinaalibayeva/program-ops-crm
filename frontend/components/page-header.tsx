/** A page's title, written in title case, with its buttons beside it. Pages
 * don't explain themselves under the title; a detail page may show a short
 * fact there instead, like a person's email or an event's date. */
export function PageHeader({
  title,
  detail,
  actions,
}: {
  title: React.ReactNode;
  detail?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pb-8">
      <div className="min-w-0">
        <h1 className="text-3xl font-bold tracking-tight text-balance sm:text-4xl">{title}</h1>
        {detail && <p className="mt-1.5 text-sm font-medium text-muted-foreground">{detail}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

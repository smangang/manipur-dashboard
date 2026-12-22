export function ComingSoon({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <>
      <h1 className="text-3xl font-semibold">{title}</h1>
      <p className="mt-4 max-w-prose">{children}</p>
      <p className="mt-4 max-w-prose bg-reed p-4">
        No data is published here yet. It will appear once its official sources have been checked.
      </p>
    </>
  );
}

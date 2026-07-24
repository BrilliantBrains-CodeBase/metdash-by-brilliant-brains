import type { ReactNode } from "react";

export function SectionBlock({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="mb-10">
      <h2 className="text-xl font-semibold text-text">{title}</h2>
      {description && (
        <p className="mt-1 mb-5 text-sm text-muted">{description}</p>
      )}
      {!description && <div className="mb-5" />}
      {children}
    </section>
  );
}

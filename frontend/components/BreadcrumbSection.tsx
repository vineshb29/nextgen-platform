"use client";

interface Props {
  title: string | null;
}

export default function BreadcrumbSection({ title }: Props) {
  if (!title) return null;

  return (
    <div className="text-xs mb-2 mt-6 text-gray-500 uppercase tracking-wide">
      {title}
    </div>
  );
}

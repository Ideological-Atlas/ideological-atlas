interface AtlasTemplateProps {
  sidebar: React.ReactNode;
  children: React.ReactNode;
}

export function AtlasTemplate({ sidebar, children }: AtlasTemplateProps) {
  return (
    <div className="layout-content-container mx-auto flex w-full max-w-[1400px] flex-col gap-6 px-5 py-6 md:px-10 md:py-8 lg:flex-row lg:gap-10">
      <aside className="w-full lg:sticky lg:top-24 lg:w-[280px] lg:shrink-0 lg:self-start">{sidebar}</aside>

      <div className="flex min-w-0 flex-1 flex-col gap-6 lg:gap-8">{children}</div>
    </div>
  );
}

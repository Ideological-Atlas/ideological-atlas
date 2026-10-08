import { FeaturesHero } from '@/components/organisms/features/FeaturesHero';
import { CurrentFeaturesGrid } from '@/components/organisms/features/CurrentFeaturesGrid';
import { RoadmapSection } from '@/components/organisms/features/RoadmapSection';

export function FeaturesView() {
  return (
    <div className="relative flex w-full min-w-0 flex-col overflow-hidden">
      <FeaturesHero />

      <div className="bg-muted/40 border-border w-full border-t py-20 md:py-28">
        <div className="layout-content-container mx-auto w-full max-w-7xl min-w-0 px-6 md:px-10 lg:px-12">
          <CurrentFeaturesGrid />
          <RoadmapSection />
        </div>
      </div>
    </div>
  );
}

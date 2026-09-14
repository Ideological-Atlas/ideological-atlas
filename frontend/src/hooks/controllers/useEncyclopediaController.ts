import { useLocale } from 'next-intl';
import { useCatalog } from '@/hooks/useCatalog';
import { useAffinityScores } from '@/hooks/useAffinityScores';
import { cachedRead } from '@/lib/read-cache';
import { requestScope } from '@/lib/catalog';
import { useState, useEffect, useMemo } from 'react';
import { IdeologiesService } from '@/lib/client/services/IdeologiesService';
import { GeographyService } from '@/lib/client/services/GeographyService';
import type { IdeologyList } from '@/lib/client/models/IdeologyList';
import type { Country } from '@/lib/client/models/Country';
import type { Region } from '@/lib/client/models/Region';
import type { Religion } from '@/lib/client/models/Religion';
import type { Tag } from '@/lib/client/models/Tag';

export type SortOption = 'name_asc' | 'name_desc' | 'affinity_desc' | 'affinity_asc';

export function useEncyclopediaController() {
  const locale = useLocale();
  const { ideologies, isLoading, error, retry } = useCatalog();
  const {
    scores,
    isCalculating,
    progress,
    enabled: canCalculateAffinity,
  } = useAffinityScores(ideologies.map(i => i.uuid));
  const affinities = useMemo(
    () => Object.fromEntries(Object.entries(scores).map(([uuid, score]) => [uuid, score?.relevant_affinity ?? null])),
    [scores],
  );

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [sortBy, setSortBy] = useState<SortOption>('name_asc');
  const [showFilters, setShowFilters] = useState(false);

  const [countries, setCountries] = useState<Country[]>([]);
  const [regions, setRegions] = useState<Region[]>([]);
  const [religions, setReligions] = useState<Religion[]>([]);
  const [tags, setTags] = useState<Tag[]>([]);

  const [selectedCountry, setSelectedCountry] = useState<number | null>(null);
  const [selectedRegion, setSelectedRegion] = useState<number | null>(null);
  const [selectedReligion, setSelectedReligion] = useState<string | null>(null);
  const [selectedTag, setSelectedTag] = useState<string | null>(null);
  const [selectedTipo, setSelectedTipo] = useState<string | null>(null);
  const [selectedAlcance, setSelectedAlcance] = useState<string | null>(null);
  const [selectedEpoca, setSelectedEpoca] = useState<string | null>(null);
  const [selectedIdeology, setSelectedIdeology] = useState<IdeologyList | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 150);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    if (!showFilters) return;
    let active = true;
    const loadOptions = async () => {
      try {
        const [countriesRes, religionsRes, tagsRes] = await cachedRead(`${requestScope(locale)}:options`, () =>
          Promise.all([
            GeographyService.geographyCountriesList(100),
            IdeologiesService.ideologiesReligionsList(100),
            IdeologiesService.ideologiesTagsList(100),
          ]),
        );
        if (!active) return;
        setCountries(countriesRes.results);
        setReligions(religionsRes.results);
        setTags(tagsRes.results);
      } catch (e) {
        console.error(e);
      }
    };
    loadOptions();
    return () => {
      active = false;
    };
  }, [showFilters, locale]);

  useEffect(() => {
    if (!showFilters) return;
    let active = true;
    cachedRead(`${requestScope(locale)}:regions:${selectedCountry}`, () =>
      GeographyService.geographyRegionsList(selectedCountry ?? undefined, 100),
    )
      .then(res => {
        if (active) setRegions(res.results);
      })
      .catch(console.error);
    return () => {
      active = false;
    };
  }, [selectedCountry, showFilters, locale]);

  const filteredIdeologies = useMemo(
    () =>
      ideologies.filter(item => {
        if (selectedCountry && !item.associated_countries.some(c => c.id === selectedCountry)) return false;
        if (selectedRegion && !item.associated_regions.some(r => r.id === selectedRegion)) return false;
        if (selectedReligion && !item.associated_religions.some(r => r.uuid === selectedReligion)) return false;
        if (selectedTag && !item.tags.some(t => t.uuid === selectedTag)) return false;
        if (selectedTipo && item.tipo !== selectedTipo) return false;
        if (selectedAlcance && item.alcance !== selectedAlcance) return false;
        if (selectedEpoca && item.epoca !== selectedEpoca) return false;
        const needle = debouncedSearch.trim().toLowerCase();
        return (
          !needle ||
          [item.name, item.description_neutral, item.description_supporter, item.description_detractor].some(value =>
            value?.toLowerCase().includes(needle),
          )
        );
      }),
    [
      ideologies,
      selectedCountry,
      selectedRegion,
      selectedReligion,
      selectedTag,
      selectedTipo,
      selectedAlcance,
      selectedEpoca,
      debouncedSearch,
    ],
  );

  const sortedIdeologies = useMemo(() => {
    const items = [...filteredIdeologies];
    switch (sortBy) {
      case 'affinity_desc':
        return items.sort((a, b) => {
          const affA = affinities[a.uuid] ?? -1;
          const affB = affinities[b.uuid] ?? -1;
          return affB - affA;
        });
      case 'affinity_asc':
        return items.sort((a, b) => {
          const affA = affinities[a.uuid] ?? 999;
          const affB = affinities[b.uuid] ?? 999;
          return affA - affB;
        });
      case 'name_desc':
        return items.sort((a, b) => b.name.localeCompare(a.name));
      case 'name_asc':
      default:
        return items.sort((a, b) => a.name.localeCompare(b.name));
    }
  }, [filteredIdeologies, sortBy, affinities]);

  const clearFilters = () => {
    setSelectedCountry(null);
    setSelectedRegion(null);
    setSelectedReligion(null);
    setSelectedTag(null);
    setSelectedTipo(null);
    setSelectedAlcance(null);
    setSelectedEpoca(null);
  };

  const handlers = {
    setSearch,
    setSortBy,
    setShowFilters,
    setSelectedCountry: (id: number | null) => {
      setSelectedCountry(id);
      setSelectedRegion(null);
    },
    setSelectedRegion,
    setSelectedReligion,
    setSelectedTag,
    setSelectedTipo,
    setSelectedAlcance,
    setSelectedEpoca,
    clearFilters,
    setSelectedIdeology,
    retry,
  };

  return {
    state: {
      ideologies: sortedIdeologies,
      error,
      isLoading,
      isCalculating,
      progress,
      affinities,
      search,
      sortBy,
      showFilters,
      canCalculateAffinity,
      selectedIdeology,
      options: {
        countries,
        regions,
        religions,
        tags,
      },
      filters: {
        country: selectedCountry,
        region: selectedRegion,
        religion: selectedReligion,
        tag: selectedTag,
        tipo: selectedTipo,
        alcance: selectedAlcance,
        epoca: selectedEpoca,
      },
    },
    actions: handlers,
  };
}

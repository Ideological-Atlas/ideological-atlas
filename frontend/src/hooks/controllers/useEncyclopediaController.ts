import { useLocale } from 'next-intl';
import { useCatalogPage } from '@/hooks/useCatalog';
import { useAffinityScores } from '@/hooks/useAffinityScores';
import { cachedRead } from '@/lib/read-cache';
import { IDEOLOGY_PAGE_SIZE, requestScope, type IdeologyPageQuery, type IdeologyOrdering } from '@/lib/catalog';
import { useState, useEffect, useMemo } from 'react';
import { IdeologiesService } from '@/lib/client/services/IdeologiesService';
import { GeographyService } from '@/lib/client/services/GeographyService';
import type { IdeologyList } from '@/lib/client/models/IdeologyList';
import type { Country } from '@/lib/client/models/Country';
import type { Region } from '@/lib/client/models/Region';
import type { Religion } from '@/lib/client/models/Religion';
import type { Tag } from '@/lib/client/models/Tag';

export type SortOption = IdeologyOrdering;

export function useEncyclopediaController() {
  const locale = useLocale();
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
  const [page, setPage] = useState(1);

  const query = useMemo<IdeologyPageQuery>(
    () => ({
      country: selectedCountry ?? undefined,
      region: selectedRegion ?? undefined,
      religion: selectedReligion ?? undefined,
      tag: selectedTag ?? undefined,
      tipo: selectedTipo ?? undefined,
      alcance: selectedAlcance ?? undefined,
      epoca: selectedEpoca ?? undefined,
      search: debouncedSearch.trim() || undefined,
      ordering: sortBy,
      offset: (page - 1) * IDEOLOGY_PAGE_SIZE,
    }),
    [
      debouncedSearch,
      page,
      selectedAlcance,
      selectedCountry,
      selectedEpoca,
      selectedRegion,
      selectedReligion,
      selectedTag,
      selectedTipo,
      sortBy,
    ],
  );

  const { ideologies, total, isLoading, error, retry } = useCatalogPage(query);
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

  const clearFilters = () => {
    setSelectedCountry(null);
    setSelectedRegion(null);
    setSelectedReligion(null);
    setSelectedTag(null);
    setSelectedTipo(null);
    setSelectedAlcance(null);
    setSelectedEpoca(null);
    setPage(1);
  };

  const handlers = {
    setSearch: (value: string) => {
      setSearch(value);
      setPage(1);
    },
    setSortBy: (value: SortOption) => {
      setSortBy(value);
      setPage(1);
    },
    setShowFilters,
    setSelectedCountry: (id: number | null) => {
      setSelectedCountry(id);
      setSelectedRegion(null);
      setPage(1);
    },
    setSelectedRegion: (value: number | null) => {
      setSelectedRegion(value);
      setPage(1);
    },
    setSelectedReligion: (value: string | null) => {
      setSelectedReligion(value);
      setPage(1);
    },
    setSelectedTag: (value: string | null) => {
      setSelectedTag(value);
      setPage(1);
    },
    setSelectedTipo: (value: string | null) => {
      setSelectedTipo(value);
      setPage(1);
    },
    setSelectedAlcance: (value: string | null) => {
      setSelectedAlcance(value);
      setPage(1);
    },
    setSelectedEpoca: (value: string | null) => {
      setSelectedEpoca(value);
      setPage(1);
    },
    clearFilters,
    setSelectedIdeology,
    setPage,
    retry,
  };

  return {
    state: {
      ideologies,
      total,
      page,
      pageSize: IDEOLOGY_PAGE_SIZE,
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

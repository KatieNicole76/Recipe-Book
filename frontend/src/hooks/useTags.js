import { useQuery } from '@tanstack/react-query';
import { apiFetchJson } from '../api';
import { queryKeys } from '../queryKeys';

export function useTags() {
  return useQuery({
    queryKey: queryKeys.tags,
    queryFn: () => apiFetchJson('/api/recipes/tags/'),
  });
}

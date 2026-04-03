import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { chaptersApi } from '@/lib/api';

export function useChapters() {
  return useInfiniteQuery({
    queryKey: ['chapters'],
    queryFn: ({ pageParam }) =>
      chaptersApi.list(pageParam as string | undefined).then((r) => r.data),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    initialPageParam: undefined as string | undefined,
  });
}

export function useLatestChapter() {
  return useQuery({
    queryKey: ['chapters', 'latest'],
    queryFn: () =>
      chaptersApi.list(undefined, 1).then((r) => r.data.items[0] ?? null),
    refetchInterval: false,
  });
}

export function useChapter(id: number | null) {
  return useQuery({
    queryKey: ['chapters', id],
    queryFn: () => chaptersApi.get(id!).then((r) => r.data),
    enabled: id !== null,
  });
}

export function useGenerateChapter() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => chaptersApi.generate().then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['chapters'] });
    },
  });
}

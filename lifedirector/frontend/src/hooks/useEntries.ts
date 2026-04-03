import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { entriesApi } from '@/lib/api';

export function useEntries() {
  return useInfiniteQuery({
    queryKey: ['entries'],
    queryFn: ({ pageParam }) =>
      entriesApi.list(pageParam as string | undefined).then((r) => r.data),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    initialPageParam: undefined as string | undefined,
  });
}

export function useCreateEntry() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (formData: FormData) =>
      entriesApi.create(formData).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['entries'] });
      qc.invalidateQueries({ queryKey: ['entries-stats'] });
    },
  });
}

export function useDeleteEntry() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => entriesApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['entries'] });
      qc.invalidateQueries({ queryKey: ['entries-stats'] });
    },
  });
}

export function useEntriesStats() {
  return useInfiniteQuery({
    queryKey: ['entries-stats'],
    queryFn: ({ pageParam }) =>
      entriesApi.list(pageParam as string | undefined, 100).then((r) => r.data),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    initialPageParam: undefined as string | undefined,
    staleTime: 60_000,
  });
}

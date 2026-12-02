import { type QueryClient, queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  type Draft,
  type DraftStatus,
  type BioSettings,
  type DraftMediaItem,
  type DraftTexts,
  type LlmSettings,
  type LlmStatus,
  type Job,
  type JobRun,
  type Niche,
  type Overview,
  type Post,
  type PostingWindow,
  type Product,
  type SettingsData,
  type IntegrationName,
  type IntegrationsStatus,
  type TikTokMode,
  type TikTokStatus,
} from "./client";
import { nextStatusPoll } from "../lib/pool";

// Query definitions shared by the hooks below and by prefetchRoute, so both use the same cache keys.
const overviewQuery = (days: number, includeFixture: boolean) =>
  queryOptions({
    queryKey: ["overview", days, includeFixture],
    queryFn: () => {
      const end = new Date();
      const start = new Date(end.getTime() - (days - 1) * 86_400_000);
      const iso = (d: Date) => d.toLocaleDateString("sv-SE", { timeZone: "America/Sao_Paulo" });
      return api.get<Overview>(`/overview?start=${iso(start)}&end=${iso(end)}&include_fixture=${includeFixture}`);
    },
  });

export const DEFAULT_PRODUCT_PARAMS = { q: "", nicheId: null as number | null, sort: "score" };
const productsQuery = (params: { q: string; nicheId: number | null; sort: string }) =>
  queryOptions({
    queryKey: ["products", params],
    queryFn: () => {
      const qs = new URLSearchParams({ sort: params.sort, limit: "100" });
      if (params.q) qs.set("q", params.q);
      if (params.nicheId !== null) qs.set("niche_id", String(params.nicheId));
      return api.get<{ total: number; items: Product[] }>(`/products?${qs}`);
    },
  });

export const draftsQuery = (status: DraftStatus) =>
  queryOptions({ queryKey: ["drafts", status], queryFn: () => api.get<Draft[]>(`/drafts?status=${status}`) });

const postsQuery = (includeFixture: boolean) =>
  queryOptions({ queryKey: ["posts", includeFixture], queryFn: () => api.get<Post[]>(`/posts?limit=100&include_fixture=${includeFixture}`) });

const jobsQuery = queryOptions({ queryKey: ["jobs"], queryFn: () => api.get<Job[]>("/jobs") });
const settingsQuery = queryOptions({ queryKey: ["settings"], queryFn: () => api.get<SettingsData>("/settings") });
const llmSettingsQuery = queryOptions({ queryKey: ["llmSettings"], queryFn: () => api.get<LlmSettings>("/settings/llm") });
const bioSettingsQuery = queryOptions({ queryKey: ["bioSettings"], queryFn: () => api.get<BioSettings>("/settings/bio") });
const llmStatusQuery = queryOptions({ queryKey: ["llmStatus"], queryFn: () => api.get<LlmStatus>("/llm/status") });

/** Start loading a page's data when its link is hovered or focused, so it's usually there by the click. */
export function prefetchRoute(qc: QueryClient, path: string) {
  const opts = { staleTime: 10_000 }; // hovering back and forth doesn't refetch
  const routes: Record<string, () => unknown[]> = {
    "/": () => [qc.prefetchQuery({ ...overviewQuery(30, false), ...opts })],
    "/rascunhos": () => [
      qc.prefetchQuery({ ...draftsQuery("pending"), ...opts }),
      qc.prefetchQuery({ ...draftCountsQuery, ...opts }),
      qc.prefetchQuery({ ...llmStatusQuery, ...opts }),
    ],
    "/produtos": () => [qc.prefetchQuery({ ...productsQuery(DEFAULT_PRODUCT_PARAMS), ...opts }), qc.prefetchQuery({ ...settingsQuery, ...opts })],
    "/publicados": () => [qc.prefetchQuery({ ...postsQuery(false), ...opts })],
    "/rotinas": () => [qc.prefetchQuery({ ...jobsQuery, ...opts })],
    "/ajustes": () => [
      qc.prefetchQuery({ ...settingsQuery, ...opts }),
      qc.prefetchQuery({ ...llmSettingsQuery, ...opts }),
      qc.prefetchQuery({ ...bioSettingsQuery, ...opts }),
      qc.prefetchQuery({ ...llmStatusQuery, ...opts }),
    ],
  };
  routes[path]?.();
}

export const useOverview = (days: number, includeFixture: boolean) => useQuery(overviewQuery(days, includeFixture));

export const useProducts = (params: { q: string; nicheId: number | null; sort: string }) => useQuery(productsQuery(params));

export const useDrafts = (status: DraftStatus) => useQuery(draftsQuery(status));

// Under ["drafts"], so every draft change (approve, reject, edit) refreshes the tab counts too.
const draftCountsQuery = queryOptions({
  queryKey: ["drafts", "counts"],
  queryFn: () => api.get<Partial<Record<DraftStatus, number>>>("/drafts/counts"),
});
export const useDraftCounts = () => useQuery(draftCountsQuery);

export const usePosts = (includeFixture: boolean) => useQuery(postsQuery(includeFixture));

export const useJobs = () => useQuery({ ...jobsQuery, refetchInterval: 10_000 });

export const useJobRuns = (name: string, enabled: boolean) =>
  useQuery({
    queryKey: ["jobRuns", name],
    queryFn: () => api.get<JobRun[]>(`/jobs/${name}/runs`),
    enabled,
    refetchInterval: 10_000,
  });

export const useSettings = () => useQuery(settingsQuery);

function useInvalidating<TVars, TData = unknown>(fn: (vars: TVars) => Promise<TData>, keys: string[][]) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => keys.forEach((queryKey) => qc.invalidateQueries({ queryKey })),
  });
}

export const usePatchProduct = () =>
  useInvalidating((v: { id: number; pinned?: boolean; excluded?: boolean }) => {
    const { id, ...body } = v;
    return api.patch<Product>(`/products/${id}`, body);
  }, [["products"]]);

export type DraftPatch = Partial<{
  headline: string;
  text: string;
  price_override: number | null;
  link_override: string | null;
  content: Record<string, Record<string, string | string[]>>;
}>;

export const usePatchDraft = () =>
  useInvalidating((v: { id: number; patch: DraftPatch }) => api.patch<Draft>(`/drafts/${v.id}`, v.patch), [
    ["drafts"],
    ["texts"],
  ]);

export const useRegenerate = () =>
  useInvalidating(
    (v: { id: number; pool: "free" | "paid" }) => api.post<Draft>(`/drafts/${v.id}/regenerate`, { pool: v.pool }),
    [["drafts"], ["texts"], ["llmStatus"]], // a 429 may have just put free models on cooldown
  );

export type LinkChannel = "telegram" | "whatsapp" | "pinterest" | "instagram" | "facebook" | "video";

/** The link to paste on a platform: the draft's own link, or a tracked one made on the first copy. */
export const useCopyLink = () =>
  useInvalidating(
    (v: { id: number; channel: LinkChannel }) =>
      api.post<{ link: string; sub_id: string | null; number: number }>(`/drafts/${v.id}/links`, { channel: v.channel }),
    [["posts"]],
  );

export const useDeleteMedia = () => useInvalidating((id: number) => api.delete(`/media/${id}`), [["drafts"]]);

export const useReorderMedia = () =>
  useInvalidating(
    (v: { draftId: number; ids: number[] }) => api.put<DraftMediaItem[]>(`/drafts/${v.draftId}/media/order`, { ids: v.ids }),
    [["drafts"]],
  );

export const useDraftTexts = (id: number, enabled: boolean) =>
  useQuery({ queryKey: ["texts", id], queryFn: () => api.get<DraftTexts>(`/drafts/${id}/texts`), enabled });

export const useBioSettings = () => useQuery(bioSettingsQuery);

export const useSaveBioSettings = () =>
  useInvalidating((s: BioSettings) => api.put<BioSettings>("/settings/bio", s), [["bioSettings"]]);

export const usePublishBio = () => useInvalidating(() => api.post<BioSettings>("/bio/publish"), [["bioSettings"]]);

export const useIntegrations = () =>
  useQuery({ queryKey: ["integrations"], queryFn: () => api.get<IntegrationsStatus>("/integrations") });

export const useToggleIntegration = () =>
  useInvalidating(
    (v: { name: IntegrationName; enabled: boolean }) => api.put<IntegrationsStatus>(`/integrations/${v.name}`, { enabled: v.enabled }),
    [["integrations"], ["tiktok"]],
  );

export const useTikTokStatus = () =>
  useQuery({ queryKey: ["tiktok"], queryFn: () => api.get<TikTokStatus>("/tiktok/status") });

export const useSetTikTokMode = () =>
  useInvalidating((mode: TikTokMode) => api.put<TikTokStatus>("/settings/tiktok", { mode }), [["tiktok"], ["integrations"]]);

export const useDisconnectInstagram = () =>
  useInvalidating(() => api.post("/instagram/disconnect"), [["integrations"]]);

export const useDisconnectYouTube = () =>
  useInvalidating(() => api.post("/youtube/disconnect"), [["integrations"]]);

export const useDisconnectTikTok = () =>
  useInvalidating(() => api.post<TikTokStatus>("/tiktok/disconnect"), [["tiktok"], ["integrations"]]);

export const useLlmSettings = () => useQuery(llmSettingsQuery);

export const useSaveLlmSettings = () =>
  useInvalidating((s: LlmSettings) => api.put("/settings/llm", s), [["llmSettings"], ["llmStatus"]]);

export const useLlmStatus = () =>
  useQuery({
    ...llmStatusQuery,
    // Poll again right after the free models come back, so the UI switches back by itself.
    refetchInterval: (q) => nextStatusPoll(q.state.data?.free.available ?? true, q.state.data?.free.available_at ?? null),
  });

export const useAckLlm = () => useInvalidating(() => api.post("/llm/ack"), [["llmStatus"]]);

export const useApproveDraft = () =>
  useInvalidating(
    (v: { id: number; scheduledFor?: string }) =>
      api.post<Draft>(`/drafts/${v.id}/approve`, v.scheduledFor ? { scheduled_for: v.scheduledFor } : {}),
    [["drafts"]],
  );

export const useRejectDraft = () =>
  useInvalidating((id: number) => api.post<Draft>(`/drafts/${id}/reject`), [["drafts"]]);

export const useRunJob = () =>
  useInvalidating((name: string) => api.post(`/jobs/${name}/run`), [["jobs"], ["jobRuns"]]);

export const useSaveNiches = () =>
  useInvalidating((niches: Niche[]) => api.put("/settings/niches", niches), [["settings"]]);

export const useSaveSchedules = () =>
  useInvalidating((s: Record<string, string>) => api.put("/settings/schedules", s), [["settings"], ["jobs"]]);

export const useSaveWindow = () =>
  useInvalidating((w: PostingWindow) => api.put("/settings/posting-window", w), [["settings"]]);

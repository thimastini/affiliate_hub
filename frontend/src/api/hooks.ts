import { type QueryClient, queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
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
  type JobRunLog,
  type NavCounts,
  type CategoryIn,
  type ShopeeCategory,
  type Overview,
  type Post,
  type PostingWindow,
  type Product,
  type SettingsData,
  type IntegrationName,
  type IntegrationsStatus,
  type PinterestStatus,
  type PostFormat,
  type PublishingChannel,
  type TikTokMode,
  type TikTokStatus,
} from "./client";
import { draftsPoll, jobsPoll, nextStatusPoll } from "../lib/pool";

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

export const DEFAULT_PRODUCT_PARAMS = { q: "", categoryId: null as string | null, sort: "score" };
const productsQuery = (params: { q: string; categoryId: string | null; sort: string }) =>
  queryOptions({
    queryKey: ["products", params],
    queryFn: () => {
      const qs = new URLSearchParams({ sort: params.sort, limit: "50" });
      if (params.q) qs.set("q", params.q);
      if (params.categoryId !== null) qs.set("category_id", params.categoryId);
      return api.get<{ total: number; items: Product[] }>(`/products?${qs}`);
    },
  });

export const draftsQuery = (status: DraftStatus) =>
  queryOptions({ queryKey: ["drafts", status], queryFn: () => api.get<Draft[]>(`/drafts?status=${status}`) });

const postsQuery = (includeFixture: boolean) =>
  queryOptions({ queryKey: ["posts", includeFixture], queryFn: () => api.get<Post[]>(`/posts?limit=50&include_fixture=${includeFixture}`) });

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
    "/ajustes": () => [qc.prefetchQuery({ ...settingsQuery, ...opts })], // opens on Publicação; the other pages load their own
  };
  routes[path]?.();
}

export const useOverview = (days: number, includeFixture: boolean) => useQuery(overviewQuery(days, includeFixture));

export const useProducts = (params: { q: string; categoryId: string | null; sort: string }) => useQuery(productsQuery(params));

export const useDrafts = (status: DraftStatus) =>
  useQuery({ ...draftsQuery(status), refetchInterval: (q) => draftsPoll(q.state.data) });

// Under ["drafts"], so every draft change (approve, reject, edit) refreshes the tab counts too.
const draftCountsQuery = queryOptions({
  queryKey: ["drafts", "counts"],
  queryFn: () => api.get<Partial<Record<DraftStatus, number>>>("/drafts/counts"),
});
export const useDraftCounts = () => useQuery(draftCountsQuery);

export const usePosts = (includeFixture: boolean) => useQuery(postsQuery(includeFixture));

/**
 * Whether `job` runs now. What's under `queryKey` refreshes whenever its last run starts, ends or changes something
 * (a product, draft or post saved or removed): never on a timer, since each refresh reads documents and a search can
 * run for many minutes. Asks every 5 s; the jobs list comes from the server's memory, so that's free.
 */
export function useLiveWhileRunning(job: string, queryKey: readonly unknown[]): boolean {
  const { data: last } = useQuery({
    ...jobsQuery,
    refetchInterval: 5000,
    select: (jobs) => {
      const run = jobs.find((j) => j.name === job)?.last_run;
      return run ? `${run.id}:${run.status}:${run.changes}` : "";
    },
  });
  const running = last?.split(":")[1] === "running";
  const qc = useQueryClient();
  const key = JSON.stringify(queryKey);
  const seen = useRef(last);
  useEffect(() => {
    const refresh = () => void qc.invalidateQueries({ queryKey: JSON.parse(key) as unknown[] });
    if (seen.current !== undefined && last !== seen.current) refresh();
    seen.current = last;
  }, [last, key, qc]);
  return running;
}

// Under ["drafts"], so every draft change refreshes it too.
const navCountsQuery = queryOptions({ queryKey: ["drafts", "nav"], queryFn: () => api.get<NavCounts>("/counts") });

/** The sidebar's numbers, refreshed while the jobs that change them run: products, drafts and posts appear live. */
export function useNavCounts() {
  useLiveWhileRunning("ingest_offers", navCountsQuery.queryKey);
  useLiveWhileRunning("build_drafts", navCountsQuery.queryKey);
  useLiveWhileRunning("publish_due", navCountsQuery.queryKey);
  return useQuery(navCountsQuery);
}

export const useJobs = () =>
  useQuery({ ...jobsQuery, refetchInterval: (q) => jobsPoll(q.state.data), refetchOnWindowFocus: true });

// Each poll reads documents, so the history refreshes only when the last run changes: one starts or ends.
export const useJobRuns = (name: string, enabled: boolean, lastRun: string | undefined) =>
  useQuery({
    queryKey: ["jobRuns", name, lastRun],
    queryFn: () => api.get<JobRun[]>(`/jobs/${name}/runs`),
    enabled,
    refetchOnWindowFocus: true,
    placeholderData: (previous) => previous, // the list stays put while a finished run refreshes it
  });

/** A run's log; asked for every second while the run goes on, once after. */
export const useJobRunLog = (name: string, runId: string, running: boolean) =>
  useQuery({
    queryKey: ["jobRunLog", name, runId],
    queryFn: () => api.get<JobRunLog>(`/jobs/${name}/runs/${runId}/log`),
    refetchInterval: (q) => ((q.state.data?.status ?? (running ? "running" : "")) === "running" ? 1000 : false),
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
  useInvalidating((v: { id: string; pinned?: boolean; excluded?: boolean }) => {
    const { id, ...body } = v;
    return api.patch<Product>(`/products/${id}`, body);
  }, [["products"]]);

/** Drafts one product now, writing its copy before answering (up to ~90 s with slow models). */
export const useDraftProduct = () =>
  useInvalidating((id: string) => api.post<Draft>(`/products/${id}/draft`), [["drafts"], ["products"], ["llmStatus"]]);

export type DraftPatch = Partial<{
  headline: string;
  text: string;
  price_override: number | null;
  link_override: string | null;
  content: Record<string, Record<string, string | string[]>>;
}>;

export const usePatchDraft = () =>
  useInvalidating((v: { id: string; patch: DraftPatch }) => api.patch<Draft>(`/drafts/${v.id}`, v.patch), [
    ["drafts"],
    ["texts"],
  ]);

export const useRegenerate = () =>
  useInvalidating(
    (v: { id: string; pool: "free" | "paid" }) => api.post<Draft>(`/drafts/${v.id}/regenerate`, { pool: v.pool }),
    [["drafts"], ["texts"], ["llmStatus"]], // a 429 may have just put free models on cooldown
  );

export type LinkChannel = "telegram" | "whatsapp" | "pinterest" | "instagram" | "facebook" | "video";

/** The link to paste on a platform: the draft's own link, or a tracked one made on the first copy. */
export const useCopyLink = () =>
  useInvalidating(
    (v: { id: string; channel: LinkChannel }) =>
      api.post<{ link: string; sub_id: string | null; number: number }>(`/drafts/${v.id}/links`, { channel: v.channel }),
    [["posts"]],
  );

// The URL a file is served at also deletes it.
export const useDeleteMedia = () =>
  useInvalidating((m: DraftMediaItem) => api.delete(m.url.replace(/^\/api/, "")), [["drafts"]]);

// Copies chosen product photos into the draft and/or makes its video from chosen photos (in order).
export const useMediaFromProduct = () =>
  useInvalidating(
    (v: { draftId: string; photos: number[]; video: string[] }) =>
      api.post<DraftMediaItem[]>(`/drafts/${v.draftId}/media/from-product`, { photos: v.photos, video: v.video }),
    [["drafts"]],
  );

// Regenerates, turns off or sets the volume of a hub-made video's music; the video comes back as a new file.
export const useVideoMusic = () =>
  useInvalidating(
    ({ draftId, id, ...body }: { draftId: string; id: string; on?: boolean; volume?: number; regenerate?: boolean; mood?: string; elaborate?: boolean }) =>
      api.patch<DraftMediaItem[]>(`/drafts/${draftId}/media/${id}/music`, body),
    [["drafts"]],
  );

export const useReorderMedia = () =>
  useInvalidating(
    (v: { draftId: string; ids: string[] }) => api.put<DraftMediaItem[]>(`/drafts/${v.draftId}/media/order`, { ids: v.ids }),
    [["drafts"]],
  );

export const useDraftTexts = (id: string, enabled: boolean) =>
  useQuery({ queryKey: ["texts", id], queryFn: () => api.get<DraftTexts>(`/drafts/${id}/texts`), enabled });

export const useBioSettings = () => useQuery(bioSettingsQuery);

export const useSaveBioSettings = () =>
  useInvalidating((s: BioSettings) => api.put<BioSettings>("/settings/bio", s), [["bioSettings"]]);

export const usePublishBio = () => useInvalidating(() => api.post<BioSettings>("/bio/publish"), [["bioSettings"]]);

export const useIntegrations = () =>
  useQuery({ queryKey: ["integrations"], queryFn: () => api.get<IntegrationsStatus>("/integrations") });

export const useSaveShopeeKeys = () =>
  useInvalidating((keys: { app_id: string; secret: string }) => api.put<IntegrationsStatus>("/integrations/shopee/keys", keys), [["integrations"]]);

export const useRemoveShopeeKeys = () => useInvalidating(() => api.delete("/integrations/shopee/keys"), [["integrations"]]);

export const useConnectTelegram = () =>
  useInvalidating((channel: string) => api.put<IntegrationsStatus>("/integrations/telegram/channel", { channel }), [["integrations"]]);

export const useDisconnectTelegram = () => useInvalidating(() => api.delete("/integrations/telegram/channel"), [["integrations"]]);

export const useTestTelegram = () => useMutation({ mutationFn: () => api.post("/integrations/telegram/test") });

export const useSaveFormats = () =>
  useInvalidating(
    (v: { channel: PublishingChannel; formats: PostFormat[] }) =>
      api.put<IntegrationsStatus>(`/integrations/${v.channel}/formats`, { formats: v.formats }),
    [["integrations"]],
  );

export const useToggleIntegration = () =>
  useInvalidating(
    (v: { name: IntegrationName; enabled: boolean }) => api.put<IntegrationsStatus>(`/integrations/${v.name}`, { enabled: v.enabled }),
    [["integrations"], ["tiktok"]],
  );

export const useTikTokStatus = () =>
  useQuery({ queryKey: ["tiktok"], queryFn: () => api.get<TikTokStatus>("/tiktok/status") });

export const useSetTikTokMode = () =>
  useInvalidating((mode: TikTokMode) => api.put<TikTokStatus>("/settings/tiktok", { mode }), [["tiktok"], ["integrations"]]);

export const useDisconnectMeta = () => useInvalidating(() => api.post("/meta/disconnect"), [["integrations"]]);

export const useDeleteAccount = () => useMutation({ mutationFn: (body: { email: string }) => api.post("/account/delete", body) });

export const useDisconnectThreads = () => useInvalidating(() => api.post("/threads/disconnect"), [["integrations"]]);

export const useDisconnectPinterest = () =>
  useInvalidating(() => api.post("/pinterest/disconnect"), [["integrations"], ["pinterestBoards"]]);

export const usePinterestBoards = (enabled: boolean) =>
  useQuery({
    queryKey: ["pinterestBoards"],
    queryFn: () => api.get<{ id: string; name: string }[]>("/pinterest/boards"),
    enabled,
  });

export const useChoosePinterestBoard = () =>
  useInvalidating((boardId: string) => api.put<PinterestStatus>("/pinterest/board", { board_id: boardId }), [["integrations"]]);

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
    (v: { id: string; scheduledFor?: string }) =>
      api.post<Draft>(`/drafts/${v.id}/approve`, v.scheduledFor ? { scheduled_for: v.scheduledFor } : {}),
    [["drafts"]],
  );

/** A scheduled draft goes out now: its status, why not (message), and on how many channels it went out (sent). */
export const usePublishNow = () =>
  useInvalidating(
    (id: string) =>
      api.post<{ draft: Draft; status: string; message: string | null; sent: number }>(`/drafts/${id}/publish-now`),
    [["drafts"], ["posts"], ["jobs"]],
  );

export const useRejectDraft = () =>
  useInvalidating((id: string) => api.post<Draft>(`/drafts/${id}/reject`), [["drafts"]]);

export const useRunJob = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => api.post(`/jobs/${name}/run`),
    // The run starts in a background thread: ask again shortly so "running" is seen and polling starts.
    onSuccess: () => [0, 1500].forEach((ms) => setTimeout(() => qc.invalidateQueries({ queryKey: ["jobs"] }), ms)),
  });
};

export const useCategories = () =>
  useQuery({ queryKey: ["categories"], queryFn: () => api.get<ShopeeCategory[]>("/categories"), staleTime: 3_600_000 });

export const useSaveCategories = () =>
  useInvalidating((cats: CategoryIn[]) => api.put("/settings/categories", cats), [["settings"]]);

export const useSaveSchedules = () =>
  useInvalidating((s: Record<string, string>) => api.put("/settings/schedules", s), [["settings"], ["jobs"]]);

export const useSetPublishLive = () =>
  useInvalidating((value: boolean) => api.put("/settings/publish-live", { value }), [["settings"], ["integrations"]]);

export const useClearDemoData = () =>
  useInvalidating(
    () => api.delete<{ products: number; drafts: number; posts: number; conversions: number }>("/demo-data"),
    [["drafts"], ["posts"], ["overview"], ["products"]],
  );

export const useSaveDraftsPerDay = () =>
  useInvalidating((value: number) => api.put("/settings/drafts-per-day", { value }), [["settings"]]);

export const useSaveWindow = () =>
  useInvalidating((w: PostingWindow) => api.put("/settings/posting-window", w), [["settings"]]);

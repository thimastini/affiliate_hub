export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** Any 401 means the session ended (expired or signed out elsewhere): the gate shows the sign-in again. */
export const SIGNED_OUT = "hub:signed-out";
export function noteStatus(status: number) {
  if (status === 401) window.dispatchEvent(new Event(SIGNED_OUT));
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  noteStatus(res.status);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  delete: <T = void>(path: string) => request<T>("DELETE", path),
};

export type Money = number;

export interface Ranked {
  commission: Money;
  orders: number;
}

export interface Overview {
  start: string;
  end: string;
  total: Money;
  confirmed: Money;
  pending: Money;
  orders: number;
  unattributed: Money;
  posts: number;
  previous_total: Money;
  by_program: (Ranked & { program: string })[];
  by_channel: (Ranked & { channel: string })[];
  by_day: { day: string; commission: Money }[];
  /** clicks: link-page clicks so far, only for the page's owner. */
  top_posts: (Ranked & { post_id: number; sub_id: string; channel: string; clicks?: number })[];
  top_products: (Ranked & { product_id: string; title: string })[];
}

export interface Product {
  id: string;
  program: string;
  title: string;
  url: string;
  image_url: string | null;
  price: Money | null;
  rating: number | null;
  sales: number | null;
  shop_name: string | null;
  category_id: string | null;
  subcategory_id: string | null;
  /** Shopee's discount, in percent (0: none). */
  discount_rate: number;
  /** Shopee's shop seals: 1 Loja Oficial, 2 or 4 Indicado. */
  shop_type: number[];
  /** When the extra commission ends (ISO), or null. */
  period_end: string | null;
  pinned: boolean;
  excluded: boolean;
  score: number | null;
  commission_rate: number | null;
  extra_commission_rate: number | null;
  /** A draft for it is waiting (pending or approved). Only the list sends this. */
  has_draft?: boolean;
  /** That waiting draft, for opening it. Only the list sends this. */
  draft?: { id: string; status: DraftStatus } | null;
  /** When it last really went out; such products aren't drafted again automatically. Only the list sends this. */
  published_at?: string | null;
}

export type DraftStatus = "pending" | "approved" | "published" | "rejected" | "expired" | "failed";

export interface DraftMeta {
  model: string | null;
  pool: "free" | "paid" | "template";
  prompt_version: string;
  generated_at: string;
}

export interface DraftMediaItem {
  id: string; // the stored file name
  kind: "image" | "video";
  url: string;
  size: number;
  name: string;
  content_type: string;
  /** Music the hub composed for a video it made from the photos; null on uploads. */
  music: { on: boolean; volume: number; mood: string; style: string; elaborate: boolean; bpm: number; preview: string; track: string } | null;
}

export interface DraftContent {
  message: { kicker?: string; headline: string; hook: string };
  pinterest: { title: string; description: string; hashtags: string[] };
  social: { caption: string; hashtags: string[] };
  video: { on_screen_hook: string; caption: string; shorts_title: string; hashtags: string[] };
}

export interface Draft {
  id: string;
  product_id: string;
  product_title: string;
  product_url: string;
  price: Money | null;
  effective_price: Money;
  price_override: Money | null;
  link_override: string | null;
  headline: string | null;
  has_content: boolean;
  content: DraftContent;
  meta: DraftMeta | null;
  ai_cost: number | null;
  channel: string;
  text: string;
  image_url: string | null;
  /** The store's photos of the product, offered for the draft's photos and video. */
  product_photos: { index: number; url: string }[]; // not yet copied into the draft
  media: DraftMediaItem[];
  /** Set once its photos and videos were deleted, 90 days after its newest post. */
  media_removed_at: string | null;
  status: DraftStatus;
  scheduled_for: string | null;
  published_at: string | null;
  created_at: string;
}

export interface Post {
  id: number;
  channel: string;
  sub_id: string | null;
  link: string | null;
  external_post_id: string | null;
  published_at: string;
  product_title: string;
  /** Clicks on its card on the public link page; null when the post never appears there. */
  page_clicks: number | null;
  commission: Money;
}

export interface JobRun {
  id: string;
  job_name: string;
  status: "running" | "success" | "failed" | "skipped";
  message: string | null;
  started_at: string;
  finished_at: string | null;
  /** Products, drafts and posts it saved or removed so far. */
  changes: number;
}

/** What a run's job said as it ran; `t` is seconds since it started. */
export interface JobRunLog {
  status: JobRun["status"];
  message: string | null;
  lines: { t: number; level: "info" | "warning" | "error"; msg: string }[];
}

/** The sidebar's numbers. */
export interface NavCounts {
  drafts_pending: number;
  drafts_failed: number;
  products: number;
  posts_today: number;
  next_post_at: string | null;
}

export interface Job {
  name: string;
  cron: string;
  next_run: string | null;
  last_run: JobRun | null;
}

/** One of Shopee's categories the person posts about. */
export interface Category {
  id: string;
  name: string;
  /** Shopee dropped it: nothing new is found there. */
  gone: boolean;
  enabled: boolean;
  /** Empty: the whole category. */
  subcategories: { id: string; name: string }[];
  keywords: string[];
  /** The music style of its videos (a key of SettingsData.moods); the server fills in the default for the name. */
  mood?: string;
}

/** What PUT /settings/categories takes. */
export interface CategoryIn {
  id: string;
  enabled: boolean;
  subcategories: string[];
  keywords: string[];
  mood?: string;
}

/** A top-level category in Shopee's shared list, with its live subcategories. */
export interface ShopeeCategory {
  id: string;
  name: string;
  gone: boolean;
  children: { id: string; name: string }[];
  /** Its best-selling subcategories, ticked when the category is added. Empty: the whole category. */
  top: string[];
}

export interface PostingWindow {
  start_hour: number;
  end_hour: number;
  interval_minutes: number;
}

export interface SettingsData {
  categories: Category[];
  /** Music styles for the categories' videos (services/music.py). */
  moods: { value: string; label: string }[];
  schedules: Record<string, string>;
  posting_window: PostingWindow;
  drafts_per_day: number;
  connectors: {
    shopee: "configured" | "fixture";
    telegram: "configured" | "missing";
    pinterest: "configured" | "sandbox" | "missing";
    /** "Publicar de verdade" is on: approved posts go out for real. */
    publish_live: boolean;
    /** Their switches in Integrações; new accounts start with them off. */
    on: { shopee: boolean; telegram: boolean };
  };
}

export interface DraftTexts {
  telegram_html: string;
  telegram_text: string;
  link: string;
  link_placeholder: string;
  whatsapp: string;
  pinterest_title: string;
  pinterest_description: string;
  instagram: string;
  facebook: string;
  video_hook: string;
  video_caption: string;
  shorts_title: string;
  labels: Record<string, string>;
}

export interface LlmSettings {
  free: string[];
  paid: string[];
  free_enabled: boolean;
  paid_enabled: boolean;
  paid_daily_cap: number;
  api_key?: "configured" | "missing";
}

export interface BioSettings {
  title: string;
  subtitle: string;
  whatsapp_url: string;
  telegram_url: string;
  public_url: string;
  enabled?: boolean;
  published?: Record<string, number> | null;
}

export type TikTokMode = "off" | "direct" | "inbox";

export interface TikTokStatus {
  enabled: boolean;
  mode: Exclude<TikTokMode, "off">;
  inbox: { configured: boolean; redirect_uri: string; connected: boolean; expires_at: number | null };
}

export type PostFormat = "video" | "carousel" | "photo" | "text";
/** What a channel may post (best first) and what it could post. */
export interface ChannelFormats {
  formats: PostFormat[];
  supported: PostFormat[];
}

export interface ShopeeStatus {
  enabled: boolean;
  configured: boolean;
  keys: { source: "own" | "server" | null; app_id: string | null };
}

export interface TelegramStatus extends ChannelFormats {
  enabled: boolean;
  configured: boolean;
  bot: string | null;
  bot_configured: boolean;
  channel: { title: string; username: string | null } | null;
}

export type PublishingChannel = "telegram" | "pinterest" | "instagram" | "facebook" | "threads" | "tiktok" | "youtube";

export interface IntegrationsStatus {
  publish_live: boolean;
  shopee: ShopeeStatus;
  telegram: TelegramStatus;
  pinterest: PinterestStatus & ChannelFormats;
  instagram: MetaChannelStatus & ChannelFormats;
  facebook: MetaChannelStatus & ChannelFormats;
  threads: ThreadsStatus & ChannelFormats;
  tiktok: TikTokStatus & ChannelFormats;
  youtube: YouTubeStatus & ChannelFormats;
}

export interface PinterestStatus {
  enabled: boolean;
  configured: boolean;
  sandbox: boolean;
  redirect_uri: string;
  connected: boolean;
  username: string | null;
  board_id: string | null;
  board_name: string | null;
}

export interface YouTubeStatus {
  enabled: boolean;
  configured: boolean;
  redirect_uri: string;
  connected: boolean;
  channel: string | null;
}

/** Instagram and Facebook share one Meta login; each channel says what that login got for it. */
export type MetaState = "ready" | "not_connected" | "missing" | "no_permission" | "expired";

export interface MetaChannelStatus {
  enabled: boolean;
  configured: boolean;
  redirect_uri: string;
  state: MetaState;
  /** The Instagram username or the Facebook Page name. */
  name: string | null;
}

/** Threads has its own login; it lasts 60 days and the hub renews it weekly. */
export interface ThreadsStatus {
  enabled: boolean;
  configured: boolean;
  redirect_uri: string;
  state: "ready" | "not_connected" | "expired";
  name: string | null;
}

export type IntegrationName = "shopee" | "telegram" | "pinterest" | "instagram" | "facebook" | "threads" | "tiktok" | "youtube";

export interface LlmCall {
  id: string;
  draft_id: string | null;
  model: string | null;
  pool: "free" | "paid" | "template";
  ok: boolean;
  error: string | null;
  latency_ms: number | null;
  cost: number | null;
  created_at: string;
}

export interface LlmStatus {
  alert: { count: number; paid: number; template: number; last_error: string | null; since: string | null };
  recent: LlmCall[];
  free: { enabled: boolean; available: boolean; available_at: string | null };
}

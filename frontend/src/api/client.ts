export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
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
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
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
  orders: number;
  unattributed: Money;
  by_program: (Ranked & { program: string })[];
  by_channel: (Ranked & { channel: string })[];
  by_day: { day: string; commission: Money }[];
  top_posts: (Ranked & { post_id: number; sub_id: string; channel: string })[];
  top_products: (Ranked & { product_id: number; title: string })[];
}

export interface Product {
  id: number;
  program: string;
  title: string;
  url: string;
  image_url: string | null;
  price: Money | null;
  rating: number | null;
  sales: number | null;
  shop_name: string | null;
  niche_id: number | null;
  pinned: boolean;
  excluded: boolean;
  score: number | null;
  commission_rate: number | null;
  extra_commission_rate: number | null;
}

export type DraftStatus = "pending" | "approved" | "published" | "rejected" | "expired" | "failed";

export interface Draft {
  id: number;
  product_id: number;
  product_title: string;
  price: Money | null;
  channel: string;
  text: string;
  image_url: string | null;
  status: DraftStatus;
  scheduled_for: string | null;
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
  commission: Money;
}

export interface JobRun {
  id: number;
  job_name: string;
  status: "running" | "success" | "failed" | "skipped";
  message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface Job {
  name: string;
  cron: string;
  next_run: string | null;
  last_run: JobRun | null;
}

export interface Niche {
  id?: number;
  name: string;
  keywords: string[];
  enabled: boolean;
}

export interface PostingWindow {
  start_hour: number;
  end_hour: number;
  interval_minutes: number;
}

export interface SettingsData {
  niches: Niche[];
  schedules: Record<string, string>;
  posting_window: PostingWindow;
  connectors: { shopee: "configured" | "fixture"; telegram: "configured" | "missing"; publish_enabled: boolean };
}

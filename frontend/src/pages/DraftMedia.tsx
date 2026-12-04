import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Download,
  Film,
  ImagePlus,
  Images,
  LoaderCircle,
  Maximize2,
  Music,
  PackageOpen,
  Repeat,
  Shuffle,
  Star,
  Trash2,
  TriangleAlert,
  Upload,
  X,
} from "lucide-react";
import { Dialog } from "radix-ui";
import { type DragEvent, type KeyboardEvent, type PointerEvent, type ReactNode, type RefObject, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { type Draft, type DraftMediaItem, noteStatus } from "../api/client";
import { useDeleteMedia, useMediaFromProduct, useReorderMedia, useSettings, useVideoMusic } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Segmented, Switch, Tabs, TabsContent, TabsList, TabsTrigger, Tooltip } from "../components/ui/controls";
import { cn } from "../lib/utils";

const PHOTO_TYPES = "image/jpeg,image/png,image/webp";
const VIDEO_TYPES = "video/mp4,video/quicktime,video/webm";
const TELEGRAM_VIDEO_MAX = 50 * 1024 * 1024; // publishers/telegram.TELEGRAM_VIDEO_MAX

const mb = (bytes: number) => `${(bytes / 1024 / 1024).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} MB`;
/** "6 s" or "1 min 05 s": a unit reads better than a bare 0:06 next to the size. */
const length = (seconds: number) => {
  const s = Math.round(seconds);
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
};

type Upload = { key: string; name: string; progress: number };

/** Uploads files one by one (raw body, like the API expects) with progress for each. */
function useUploads(draftId: string) {
  const qc = useQueryClient();
  const [uploads, setUploads] = useState<Upload[]>([]);
  const send = (file: File, key: string) =>
    new Promise<void>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `/api/drafts/${draftId}/media`);
      xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
      xhr.upload.onprogress = (e) =>
        e.lengthComputable &&
        setUploads((u) => u.map((x) => (x.key === key ? { ...x, progress: e.loaded / e.total } : x)));
      xhr.onload = () => {
        noteStatus(xhr.status);
        if (xhr.status < 300) return resolve();
        let detail = xhr.statusText;
        try {
          detail = JSON.parse(xhr.responseText).detail ?? detail;
        } catch {
          /* keep statusText */
        }
        reject(new Error(detail));
      };
      xhr.onerror = () => reject(new Error("Sem conexão com o servidor."));
      xhr.send(file);
    });
  const start = async (files: File[]) => {
    const batch = files.map((f, i) => ({ file: f, key: `${Date.now()}-${i}`, name: f.name, progress: 0 }));
    setUploads((u) => [...u, ...batch.map(({ key, name }) => ({ key, name, progress: 0 }))]);
    for (const b of batch) {
      try {
        await send(b.file, b.key);
      } catch (e) {
        toast.error(`${b.name}: ${e instanceof Error ? e.message : String(e)}`);
      } finally {
        setUploads((u) => u.filter((x) => x.key !== b.key));
        await qc.invalidateQueries({ queryKey: ["drafts"] });
      }
    }
  };
  return { uploads, start };
}

/** A drop target that is also a button (keyboard and touch pick files the usual way). */
function DropZone(props: {
  accept: string;
  multiple?: boolean;
  onFiles: (files: File[]) => void;
  className?: string;
  children: ReactNode;
  label: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const files = Array.from(e.dataTransfer.files).filter((f) => props.accept.split(",").includes(f.type));
    if (files.length) props.onFiles(props.multiple ? files : files.slice(0, 1));
    else toast.error("Tipo de arquivo não aceito.");
  };
  return (
    <>
      <button
        type="button"
        aria-label={props.label}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
        className={cn(
          "grid place-items-center rounded-lg border-2 border-dashed border-line text-center text-sm text-muted transition-colors hover:border-primary/60 hover:text-ink",
          over && "border-primary bg-primary/10 text-ink",
          props.className,
        )}
      >
        {props.children}
      </button>
      <input
        ref={input}
        type="file"
        hidden
        accept={props.accept}
        multiple={props.multiple}
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);
          e.target.value = "";
          if (files.length) props.onFiles(files);
        }}
      />
    </>
  );
}

function UploadBars({ uploads }: { uploads: Upload[] }) {
  if (!uploads.length) return null;
  return (
    <ul className="space-y-1.5" aria-live="polite">
      {uploads.map((u) => (
        <li key={u.key} className="text-xs">
          <div className="mb-0.5 flex justify-between gap-2 text-muted">
            <span className="truncate">{u.name}</span>
            <span className="nums">{Math.round(u.progress * 100)}%</span>
          </div>
          <div className="h-1 overflow-hidden rounded-full bg-raised">
            <div className="h-full rounded-full bg-primary transition-[width]" style={{ width: `${u.progress * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Full-screen viewer: arrows, swipe-free keyboard (←/→), Esc closes. */
function Lightbox(props: { photos: DraftMediaItem[]; index: number | null; onIndex: (i: number | null) => void }) {
  const { photos, index } = props;
  const open = index !== null && photos[index] !== undefined;
  const go = (step: number) => index !== null && props.onIndex((index + step + photos.length) % photos.length);
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "ArrowRight") go(1);
    if (e.key === "ArrowLeft") go(-1);
  };
  const photo = open ? photos[index] : null;
  return (
    <Dialog.Root open={open} onOpenChange={(o) => !o && props.onIndex(null)}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/90" />
        <Dialog.Content
          onKeyDown={onKey}
          className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-3 p-4 focus-visible:outline-none"
          aria-describedby={undefined}
        >
          {photo && (
            <>
              <Dialog.Title className="sr-only">
                Foto {index! + 1} de {photos.length}
              </Dialog.Title>
              <img src={photo.url} alt="" className="max-h-[82vh] max-w-full rounded-md object-contain" />
              <div className="flex items-center gap-2 text-sm text-white/80">
                <span className="nums">
                  {index! + 1} de {photos.length}
                </span>
                {index === 0 && <span className="rounded-full bg-tag px-2 py-0.5 text-xs font-bold text-tag-ink">Capa</span>}
                <span className="max-w-60 truncate">{photo.name}</span>
                <a href={photo.url} download={photo.name} className="inline-flex items-center gap-1 rounded-md px-2 py-1 hover:bg-white/10">
                  <Download className="size-4" /> Baixar
                </a>
              </div>
              {photos.length > 1 && (
                <>
                  <button type="button" aria-label="Foto anterior" onClick={() => go(-1)} className="fixed left-3 top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-full bg-white/10 text-white hover:bg-white/20">
                    <ChevronLeft />
                  </button>
                  <button type="button" aria-label="Próxima foto" onClick={() => go(1)} className="fixed right-3 top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-full bg-white/10 text-white hover:bg-white/20">
                    <ChevronRight />
                  </button>
                </>
              )}
              <Dialog.Close aria-label="Fechar" className="fixed right-3 top-3 grid size-10 place-items-center rounded-full bg-white/10 text-white hover:bg-white/20">
                <X />
              </Dialog.Close>
            </>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** The store's own photo, shown for reference like the draft's photos, without leaving the page. */
function StorePhoto({ url }: { url: string }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="flex items-center gap-2 rounded-md text-left text-xs text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-primary">
        <img src={url} alt="" className="size-8 rounded object-cover ring-1 ring-line" /> Ver a foto da loja (referência)
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/90" />
        <Dialog.Content
          className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-3 p-4 focus-visible:outline-none"
          aria-describedby={undefined}
        >
          <Dialog.Close asChild>
            {/* A click beside the photo closes it, as on the overlay. */}
            <button type="button" tabIndex={-1} aria-hidden="true" className="absolute inset-0 cursor-default" />
          </Dialog.Close>
          <img src={url} alt="Foto do produto na loja" className="relative max-h-[82vh] max-w-full rounded-md object-contain" />
          <Dialog.Title className="relative text-sm text-white/80">Foto da loja (referência)</Dialog.Title>
          <Dialog.Close aria-label="Fechar" className="fixed right-3 top-3 grid size-10 place-items-center rounded-full bg-white/10 text-white hover:bg-white/20">
            <X />
          </Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Photos({ draft, editable }: { draft: Draft; editable: boolean }) {
  const photos = draft.media.filter((m) => m.kind === "image");
  const [selected, setSelected] = useState(0);
  const [lightbox, setLightbox] = useState<number | null>(null);
  const { uploads, start } = useUploads(draft.id);
  const remove = useDeleteMedia();
  const reorder = useReorderMedia();
  useEffect(() => {
    if (selected >= photos.length) setSelected(Math.max(0, photos.length - 1));
  }, [photos.length, selected]);
  const move = (from: number, to: number) => {
    const ids = photos.map((p) => p.id);
    const [id] = ids.splice(from, 1);
    ids.splice(to, 0, id);
    reorder.mutate({ draftId: draft.id, ids }, { onError: (e) => toast.error(e.message) });
    setSelected(to);
  };
  const main = photos[selected];

  if (!photos.length) {
    return (
      <div className="space-y-3">
        {editable ? (
          <DropZone accept={PHOTO_TYPES} multiple onFiles={start} label="Enviar fotos" className="aspect-square w-full p-6">
            <span>
              <ImagePlus className="mx-auto mb-2 size-7" />
              <strong className="block text-ink">Arraste suas fotos aqui</strong>
              ou toque para escolher. JPG, PNG ou WebP, até 10 MB cada.
            </span>
          </DropZone>
        ) : (
          <div className="grid aspect-square place-items-center rounded-lg bg-bg text-sm text-muted ring-1 ring-line">Sem fotos</div>
        )}
        <UploadBars uploads={uploads} />
        {draft.image_url && <StorePhoto url={draft.image_url} />}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <button
        type="button"
        onClick={() => setLightbox(selected)}
        aria-label="Ver foto em tela cheia"
        className="group relative block aspect-square w-full overflow-hidden rounded-lg bg-bg ring-1 ring-line"
      >
        {main && <img src={main.url} alt={`Foto ${selected + 1}`} className="size-full object-contain" />}
        {selected === 0 && (
          <span className="absolute left-2 top-2 rounded-full bg-tag px-2 py-0.5 text-xs font-bold text-tag-ink">Capa</span>
        )}
        <span className="absolute right-2 top-2 grid size-8 place-items-center rounded-md bg-black/50 text-white opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
          <Maximize2 className="size-4" />
        </span>
      </button>

      {editable && main && (
        <div className="flex flex-wrap items-center gap-1" role="toolbar" aria-label={`Foto ${selected + 1}`}>
          <Button size="icon" variant="ghost" aria-label="Mover para a esquerda" disabled={selected === 0} onClick={() => move(selected, selected - 1)}>
            <ArrowLeft />
          </Button>
          <Button size="icon" variant="ghost" aria-label="Mover para a direita" disabled={selected === photos.length - 1} onClick={() => move(selected, selected + 1)}>
            <ArrowRight />
          </Button>
          <Button size="sm" variant="ghost" disabled={selected === 0} onClick={() => move(selected, 0)}>
            <Star /> {selected === 0 ? "É a capa" : "Tornar capa"}
          </Button>
          <Tooltip content="Remover esta foto">
            <Button size="icon" variant="ghost" aria-label="Remover esta foto" className="ml-auto hover:text-fail" onClick={() => remove.mutate(main, { onSuccess: () => toast("Foto removida"), onError: (e) => toast.error(e.message) })}>
              <Trash2 />
            </Button>
          </Tooltip>
        </div>
      )}

      <ol className="grid grid-cols-4 gap-2" aria-label="Fotos, a primeira é a capa">
        {photos.map((p, i) => (
          <li key={p.id} className="group relative">
            <button
              type="button"
              onClick={() => setSelected(i)}
              aria-label={`Foto ${i + 1}${i === 0 ? ", capa" : ""}`}
              aria-current={i === selected}
              className={cn(
                "block aspect-square w-full overflow-hidden rounded-md ring-1 ring-line",
                i === selected && "ring-2 ring-primary",
              )}
            >
              <img src={p.url} alt="" loading="lazy" className="size-full object-cover" />
            </button>
            {i === 0 && <Star className="pointer-events-none absolute left-1 top-1 size-3.5 fill-tag text-tag drop-shadow" aria-hidden />}
          </li>
        ))}
        {editable && (
          <li>
            <DropZone accept={PHOTO_TYPES} multiple onFiles={start} label="Adicionar fotos" className="aspect-square w-full">
              <ImagePlus className="size-5" />
            </DropZone>
          </li>
        )}
      </ol>
      <UploadBars uploads={uploads} />
      {editable && <p className="text-xs text-muted">★ Capa: a foto do Telegram. Mais fotos viram álbum.</p>}
      <Lightbox photos={photos} index={lightbox} onIndex={setLightbox} />
    </div>
  );
}

const BARS = 10;

/** The music on a video the hub made: on or off, its mood and arrangement, a new track, and the volume it gets published with.
 *  `onLevel` turns the player down right away; the published file is mixed again once the volume rests. */
function MusicPanel(props: {
  draftId: string;
  video: DraftMediaItem;
  editable: boolean;
  onNewTrack: () => void;
  onLevel: (percent: number) => void;
}) {
  const { draftId, video, editable, onNewTrack, onLevel } = props;
  const music = video.music!;
  const change = useVideoMusic();
  const moods = useSettings().data?.moods ?? [];
  const [volume, setVolume] = useState(music.volume);
  const [asked, setAsked] = useState<boolean>(); // the arrangement picked, shown while its track is made
  const send = (body: { on?: boolean; volume?: number; regenerate?: boolean; mood?: string; elaborate?: boolean }, done?: string) =>
    change.mutate({ draftId, id: video.id, ...body }, { onSuccess: () => done && toast(done), onError: (e) => toast.error(e.message) });
  // One mix at a time, once the volume rests: the last level wins.
  useEffect(() => {
    if (change.isPending || volume === music.volume) return;
    const t = setTimeout(() => send({ volume }), 500);
    return () => clearTimeout(t);
  }, [volume, change.isPending, music.volume]); // eslint-disable-line react-hooks/exhaustive-deps
  const level = (percent: number) => {
    setVolume(percent);
    onLevel(percent);
  };
  // The bar under the pointer, so a click on the 4th bar is 40%, wherever in the bar it lands.
  const pick = (e: PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const bar = Math.ceil(((e.clientX - box.left) / box.width) * BARS);
    level(Math.min(BARS, Math.max(0, bar)) * (100 / BARS));
  };
  const busy = change.isPending || !editable;

  return (
    <div className="space-y-3 rounded-lg bg-bg/60 p-3 ring-1 ring-line">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <Switch
            checked={music.on}
            disabled={busy}
            aria-label="Música"
            onCheckedChange={(on) => {
              onLevel(on ? volume : 0);
              send({ on }, on ? "Música de volta" : "Música removida");
            }}
          />
          <Music className="size-4 shrink-0 text-primary" />
          <span className="text-sm font-semibold">Música</span>
          {moods.length ? (
            <label className="relative inline-flex items-center rounded-md ring-1 ring-line transition-colors hover:ring-primary/60 has-[select:focus-visible]:ring-2 has-[select:focus-visible]:ring-primary">
              <select
                aria-label="Estilo da música"
                value={music.mood}
                disabled={busy}
                onChange={(e) => {
                  const mood = moods.find((m) => m.value === e.target.value);
                  onNewTrack();
                  send({ mood: e.target.value }, `Música nova: ${mood?.label ?? ""}`);
                }}
                className="cursor-pointer appearance-none bg-transparent py-0.5 pr-6 pl-2 text-xs font-semibold text-ink outline-none disabled:cursor-not-allowed disabled:opacity-60"
              >
                {moods.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
              <ChevronDown aria-hidden="true" className="pointer-events-none absolute right-1.5 size-3.5 text-muted" />
            </label>
          ) : (
            <span className="text-xs text-muted">{music.style}</span>
          )}
          <span className="nums text-xs whitespace-nowrap text-muted">{Math.round(music.bpm)} BPM</span>
        </div>
      </div>
      {/* How the next track is arranged: picking one makes a new track that way, and "Outra música" keeps it. */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Segmented
          size="sm"
          label="Arranjo da música"
          value={(change.isPending ? (asked ?? music.elaborate) : music.elaborate) ? "elaborada" : "simples"}
          onChange={(v) => {
            setAsked(v === "elaborada");
            onNewTrack();
            send({ elaborate: v === "elaborada" }, v === "elaborada" ? "Música nova, elaborada" : "Música nova, simples");
          }}
          options={[
            { value: "simples", label: "Simples", disabled: busy, title: "Poucos instrumentos, um acorde por compasso" },
            { value: "elaborada", label: "Elaborada", disabled: busy, title: "Melodia, mais instrumentos e variações" },
          ]}
        />
        <Button
          size="sm"
          variant="ghost"
          disabled={busy}
          onClick={() => {
            onNewTrack();
            send({ regenerate: true }, "Música nova");
          }}
        >
          {change.isPending ? <LoaderCircle className="animate-spin" /> : <Shuffle />} Outra música
        </Button>
      </div>
      {music.on ? (
        <div className="flex items-center gap-3">
          <span className="text-xs font-semibold text-muted" id={`vol-${video.id}`}>
            Volume
          </span>
          {/* Rising bars light up to the level. The pointer picks a bar; a native range underneath serves keys and
              screen readers. */}
          <div
            onPointerDown={(e) => {
              if (!editable) return;
              e.currentTarget.setPointerCapture(e.pointerId);
              pick(e);
            }}
            onPointerMove={(e) => e.currentTarget.hasPointerCapture(e.pointerId) && pick(e)}
            className={cn(
              "relative h-7 flex-1 touch-none rounded-sm ring-offset-2 ring-offset-surface has-[input:focus-visible]:ring-2 has-[input:focus-visible]:ring-primary",
              editable ? "cursor-pointer" : "cursor-not-allowed",
            )}
          >
            <div aria-hidden="true" className="absolute inset-0 flex items-end gap-1">
              {Array.from({ length: BARS }, (_, i) => (
                <span
                  key={i}
                  style={{ height: `${30 + (i * 70) / (BARS - 1)}%` }}
                  className={cn(
                    "flex-1 rounded-sm transition-colors motion-reduce:transition-none",
                    (i + 1) * (100 / BARS) <= volume ? "bg-primary" : "bg-line",
                  )}
                />
              ))}
            </div>
            <input
              type="range"
              min={0}
              max={100}
              step={100 / BARS}
              value={volume}
              disabled={!editable}
              aria-labelledby={`vol-${video.id}`}
              aria-valuetext={`${volume}%`}
              onChange={(e) => level(Number(e.target.value))}
              className="pointer-events-none absolute inset-0 h-full w-full opacity-0"
            />
          </div>
          <span className="nums w-10 text-right text-xs font-semibold">{volume}%</span>
        </div>
      ) : (
        <p className="text-xs text-muted">O vídeo sai sem música.</p>
      )}
    </div>
  );
}

/** The music of a hub video, looped gap-free through Web Audio at `level` percent.
 *  A looping <video> goes quiet for a few frames at every restart; here the video is the silent master (its picture
 *  stalls invisibly: the last frame leads into the first) and the music follows its play, pause, seek, speed and volume. */
function useLoopedMusic(video: RefObject<HTMLVideoElement | null>, url: string | undefined, level: number, loop: boolean) {
  const audio = useRef<{ ctx: AudioContext; gain: GainNode; buffer?: AudioBuffer; source?: AudioBufferSourceNode; at: number; from: number; rate: number } | null>(null);
  const settings = useRef({ level, loop });
  const volume = () => {
    const a = audio.current, v = video.current;
    if (a && v) a.gain.gain.value = (settings.current.level / 100) * (v.muted ? 0 : v.volume);
  };
  useEffect(() => {
    settings.current = { level, loop };
    volume();
    if (audio.current?.source) audio.current.source.loop = loop;
  }, [level, loop]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const v = video.current;
    if (!url || !v) return;
    const ctx = new AudioContext();
    const a = { ctx, gain: ctx.createGain(), at: 0, from: 0, rate: 1 } as NonNullable<typeof audio.current>;
    a.gain.connect(ctx.destination);
    audio.current = a;
    volume();
    // Where the music is now, in seconds into the track (at the speed it has played since `at`).
    const position = () => (a.source ? (a.from + (ctx.currentTime - a.at) * a.rate) % a.buffer!.duration : v.currentTime);
    const stop = () => {
      a.source?.stop();
      a.source = undefined;
    };
    const start = () => {
      stop();
      if (!a.buffer || v.paused) return;
      void ctx.resume();
      const s = ctx.createBufferSource();
      s.buffer = a.buffer;
      s.loop = settings.current.loop;
      s.playbackRate.value = a.rate = v.playbackRate;
      s.connect(a.gain);
      a.from = v.currentTime % a.buffer.duration;
      a.at = ctx.currentTime;
      s.start(0, a.from);
      a.source = s;
    };
    let last = 0, before = 0; // the video's time at its last two updates (a seek sends one itself, first)
    let nudging = false;
    const tick = () => {
      before = last;
      last = v.currentTime;
    };
    const seeked = () => {
      if (nudging) return void (nudging = false);
      const length = a.buffer?.duration ?? v.duration;
      // A loop restart: the video was near its end and is back at the start (updates come every ~0.25 s).
      const was = Math.abs(last - v.currentTime) < 0.01 ? before : last;
      const restarted = v.loop && v.currentTime < 0.5 && was > length - Math.max(1, v.playbackRate);
      if (!a.source || !restarted) return start(); // the person moved the playhead
      // The music never stopped and is a few frames ahead, around the loop. Bring the picture up to it, a little
      // past, so the seek's own stall doesn't leave it behind again.
      const drift = ((((position() - v.currentTime) % length) + length * 1.5) % length) - length / 2;
      if (drift > 0.1) {
        nudging = true;
        v.currentTime = (position() + 0.05) % length;
      }
    };
    const rate = () => {
      if (!a.source) return;
      a.from = position();
      a.at = ctx.currentTime;
      a.source.playbackRate.value = a.rate = v.playbackRate;
    };
    let cancelled = false;
    void fetch(url)
      .then((r) => r.arrayBuffer())
      .then((data) => ctx.decodeAudioData(data))
      .then((buffer) => {
        if (cancelled) return;
        a.buffer = buffer;
        start();
      })
      .catch(() => {});
    const events: [string, () => void][] = [["play", start], ["pause", stop], ["ended", stop], ["seeked", seeked], ["timeupdate", tick], ["ratechange", rate], ["volumechange", volume]];
    for (const [name, fn] of events) v.addEventListener(name, fn);
    return () => {
      cancelled = true;
      for (const [name, fn] of events) v.removeEventListener(name, fn);
      stop();
      void ctx.close();
      audio.current = null;
    };
  }, [url]); // eslint-disable-line react-hooks/exhaustive-deps
}

function VideoPlayer({ draft, editable }: { draft: Draft; editable: boolean }) {
  const video = draft.media.find((m) => m.kind === "video");
  const ref = useRef<HTMLVideoElement>(null);
  const [speed, setSpeed] = useState("1");
  const [loop, setLoop] = useState(true);
  const [duration, setDuration] = useState<number | null>(null);
  const { uploads, start } = useUploads(draft.id);
  const remove = useDeleteMedia();
  const replace = useRef<HTMLInputElement>(null);
  const playNext = useRef(false); // after "Outra música", play the new mix right away
  const [level, setLevel] = useState(video?.music ? (video.music.on ? video.music.volume : 0) : 0);
  // While the music can change, the player loops it itself; once out, only the published file is kept.
  const preview = editable ? video?.music ?? undefined : undefined;
  useLoopedMusic(ref, preview?.track, level, loop);
  useEffect(() => {
    if (ref.current) ref.current.playbackRate = Number(speed);
  }, [speed, video?.id]);

  if (!video) {
    return (
      <div className="space-y-3">
        {editable ? (
          <DropZone accept={VIDEO_TYPES} onFiles={start} label="Enviar vídeo" className="aspect-[4/5] w-full p-6">
            <span>
              <Film className="mx-auto mb-2 size-7" />
              <strong className="block text-ink">Arraste o vídeo aqui</strong>
              ou toque para escolher. MP4, MOV ou WebM, até 300 MB.
            </span>
          </DropZone>
        ) : (
          <div className="grid aspect-[4/5] place-items-center rounded-lg bg-bg text-sm text-muted ring-1 ring-line">Sem vídeo</div>
        )}
        <UploadBars uploads={uploads} />
      </div>
    );
  }

  const src = preview?.preview ?? video.url;
  return (
    <div className="space-y-3">
      {/* With hub music: the silent video, the music looped beside it (useLoopedMusic). */}
      <video
        key={src}
        ref={ref}
        src={src}
        controls
        playsInline
        preload="metadata"
        loop={loop}
        onLoadedMetadata={(e) => {
          setDuration(e.currentTarget.duration);
          e.currentTarget.playbackRate = Number(speed);
          if (playNext.current) {
            playNext.current = false;
            void e.currentTarget.play().catch(() => {});
          }
        }}
        className="aspect-[4/5] w-full rounded-lg bg-black object-contain"
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Segmented
          size="sm"
          label="Velocidade"
          value={speed}
          onChange={setSpeed}
          options={["0.5", "1", "1.5", "2"].map((s) => ({ value: s, label: `${s.replace(".", ",")}×` }))}
        />
        <label className="flex items-center gap-2 text-xs font-semibold">
          <Switch checked={loop} onCheckedChange={setLoop} />
          <Repeat className="size-3.5" /> Repetir
        </label>
      </div>
      {video.music && (
        <MusicPanel
          key={`music-${video.music.preview}`}
          draftId={draft.id}
          video={video}
          editable={editable}
          onNewTrack={() => (playNext.current = true)}
          onLevel={setLevel}
        />
      )}
      <p className="nums truncate text-xs text-muted">
        {video.name}, {mb(video.size)}
        {duration ? `, ${length(duration)}` : ""}
      </p>
      {video.size > TELEGRAM_VIDEO_MAX && (
        <p className="flex items-start gap-1.5 rounded-md bg-warn/10 px-2 py-1.5 text-xs text-warn">
          <TriangleAlert className="mt-0.5 size-3.5 shrink-0" /> Acima de 50 MB o Telegram não aceita vídeo de bot: lá o post sai com as fotos.
        </p>
      )}
      <div className="flex flex-wrap gap-1">
        <Button size="sm" variant="ghost" asChild>
          <a href={video.url} download={video.name}>
            <Download /> Baixar
          </a>
        </Button>
        {editable && (
          <>
            <Button size="sm" variant="ghost" onClick={() => replace.current?.click()}>
              <Upload /> Substituir
            </Button>
            <Tooltip content="Apaga o arquivo do servidor.">
              <Button
                size="sm"
                variant="ghost"
                className="hover:text-fail"
                onClick={() => remove.mutate(video, { onSuccess: () => toast("Vídeo removido"), onError: (e) => toast.error(e.message) })}
              >
                <Trash2 /> Remover
              </Button>
            </Tooltip>
            <input
              ref={replace}
              type="file"
              hidden
              accept={VIDEO_TYPES}
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f) start([f]);
              }}
            />
          </>
        )}
      </div>
      <UploadBars uploads={uploads} />
    </div>
  );
}

const VIDEO_MAX_PHOTOS = 10; // services/slideshow.MAX_PHOTOS

/** The product's photos (and the draft's own): each can go to the draft's photos, to a new video, or both. */
function FromProduct({ draft }: { draft: Draft }) {
  const [open, setOpen] = useState(false);
  const [photos, setPhotos] = useState<number[]>([]);
  const [video, setVideo] = useState<string[]>([]);
  const make = useMediaFromProduct();
  const hasVideo = draft.media.some((m) => m.kind === "video");
  const choices = [
    ...draft.product_photos.map(({ index, url }) => ({ key: `product:${index}`, url, product: index })),
    ...draft.media.filter((m) => m.kind === "image").map((m) => ({ key: m.id, url: m.url, product: null })),
  ];
  const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);
  const submit = () =>
    make.mutate(
      { draftId: draft.id, photos, video },
      {
        onSuccess: () => {
          toast.success(video.length ? "Vídeo criado" : "Fotos adicionadas");
          setPhotos([]);
          setVideo([]);
          setOpen(false);
        },
        onError: (e) => toast.error(e.message),
      },
    );
  if (!choices.length) return null;
  if (!open) {
    return (
      <Button size="sm" variant="ghost" className="mt-3" onClick={() => setOpen(true)}>
        <PackageOpen /> Usar fotos do produto
      </Button>
    );
  }
  const label = photos.length && video.length ? "Adicionar fotos e criar vídeo" : video.length ? "Criar vídeo" : "Adicionar fotos";
  return (
    <section className="mt-3 space-y-3 rounded-lg border border-line p-3" aria-label="Fotos do produto">
      <p className="text-sm text-muted">
        O vídeo segue a ordem marcada: 3 s por foto, zoom leve, sem texto nem música.
        {hasVideo && " Substitui o vídeo atual."}
      </p>
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {choices.map((c) => {
          const order = video.indexOf(c.key);
          return (
            <li key={c.key} className="space-y-1.5">
              <div className="relative">
                <img src={c.url} alt="" className="aspect-square w-full rounded-md object-cover" loading="lazy" />
                {order >= 0 && (
                  <span className="nums absolute left-1.5 top-1.5 grid size-6 place-items-center rounded-full bg-primary text-xs font-bold text-on-primary">
                    {order + 1}
                  </span>
                )}
              </div>
              {c.product !== null ? (
                <label className="flex items-center gap-2 text-xs">
                  <input type="checkbox" checked={photos.includes(c.product)} onChange={() => setPhotos(toggle(photos, c.product))} />
                  Nas fotos
                </label>
              ) : (
                <p className="text-xs text-muted">Já está nas fotos</p>
              )}
              <label className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={order >= 0}
                  disabled={order < 0 && video.length >= VIDEO_MAX_PHOTOS}
                  onChange={() => setVideo(toggle(video, c.key))}
                />
                No vídeo
              </label>
            </li>
          );
        })}
      </ul>
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="primary" disabled={make.isPending || (!photos.length && !video.length)} onClick={submit}>
          {make.isPending ? (video.length ? "Criando vídeo…" : "Adicionando…") : label}
        </Button>
        <Button size="sm" variant="ghost" disabled={make.isPending} onClick={() => setOpen(false)}>
          Fechar
        </Button>
      </div>
    </section>
  );
}

export function DraftMediaPanel({ draft, editable }: { draft: Draft; editable: boolean }) {
  const photos = draft.media.filter((m) => m.kind === "image").length;
  const hasVideo = draft.media.some((m) => m.kind === "video");
  return (
    <Tabs defaultValue="photos">
      <TabsList aria-label="Mídia do rascunho" className="mb-3">
        <TabsTrigger value="photos">
          <Images /> Fotos{photos ? <span className="nums text-xs text-muted">{photos}</span> : null}
        </TabsTrigger>
        <TabsTrigger value="video">
          <Film /> Vídeo{hasVideo ? <span className="size-1.5 rounded-full bg-earned" aria-label="tem vídeo" /> : null}
        </TabsTrigger>
      </TabsList>
      <TabsContent value="photos">
        <Photos draft={draft} editable={editable} />
      </TabsContent>
      <TabsContent value="video">
        <VideoPlayer draft={draft} editable={editable} />
      </TabsContent>
      {editable && <FromProduct draft={draft} />}
    </Tabs>
  );
}

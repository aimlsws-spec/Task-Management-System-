import { Download, Pause, Play, Square, Trash2, Upload, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ErrorNote } from "@/components/ui";
import { fmtDay, type VoiceNote } from "@/components/task-ui";
import { api, apiDownload, apiFetchBlobUrl, apiUploadForm } from "@/lib/api";

function fmtSecs(sec: number | null | undefined): string {
  if (sec === null || sec === undefined || !Number.isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

function pickRecorderMime(): { mimeType: string; ext: string } {
  if (typeof MediaRecorder === "undefined") return { mimeType: "", ext: "webm" };
  const candidates = [
    { mimeType: "audio/webm;codecs=opus", ext: "webm" },
    { mimeType: "audio/webm", ext: "webm" },
    { mimeType: "audio/mp4", ext: "m4a" },
    { mimeType: "audio/ogg;codecs=opus", ext: "ogg" },
    { mimeType: "audio/ogg", ext: "ogg" },
  ];
  for (const c of candidates) {
    if (MediaRecorder.isTypeSupported(c.mimeType)) return c;
  }
  return { mimeType: "", ext: "webm" };
}

const PURPOSE_LABEL: Record<string, string> = {
  description: "For description",
  special_note: "For special note",
  general: "Voice brief",
};

export function VoiceNotePlayer({
  note,
  tz,
  canDelete,
  showPurpose,
  onDeleted,
}: {
  note: VoiceNote;
  tz?: string;
  canDelete?: boolean;
  showPurpose?: boolean;
  onDeleted?: (id: number) => void;
}) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const urlRef = useRef<string | null>(null);

  const [src, setSrc] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState<number>(note.duration_seconds ?? 0);
  const [rate, setRate] = useState<1 | 1.5>(1);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setErr(null);
    setPlaying(false);
    setCurrentTime(0);
    setDuration(note.duration_seconds ?? 0);
    apiFetchBlobUrl(`/voice-notes/${note.id}/stream`)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        urlRef.current = url;
        setSrc(url);
      })
      .catch((e) => {
        if (!cancelled) setErr(e instanceof Error ? e.message : "Could not load voice note");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
      if (urlRef.current) {
        URL.revokeObjectURL(urlRef.current);
        urlRef.current = null;
      }
    };
  }, [note.id, note.duration_seconds]);

  const togglePlay = async () => {
    const el = audioRef.current;
    if (!el || !src) return;
    if (el.paused) {
      el.playbackRate = rate;
      try {
        await el.play();
        setPlaying(true);
      } catch {
        setErr("Tap Play again to start audio playback.");
      }
    } else {
      el.pause();
      setPlaying(false);
    }
  };

  const toggleRate = () => {
    const next: 1 | 1.5 = rate === 1 ? 1.5 : 1;
    setRate(next);
    if (audioRef.current) audioRef.current.playbackRate = next;
  };

  const seek = (ratio: number) => {
    const el = audioRef.current;
    if (!el || !Number.isFinite(duration) || duration <= 0) return;
    const target = Math.max(0, Math.min(duration, ratio * duration));
    el.currentTime = target;
    setCurrentTime(target);
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await api(`/voice-notes/${note.id}`, { method: "DELETE" });
      onDeleted?.(note.id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to remove voice note");
    } finally {
      setDeleting(false);
    }
  };

  const pct = duration > 0 ? Math.min(100, Math.max(0, (currentTime / duration) * 100)) : 0;

  return (
    <div className="rounded-xl border border-hairline bg-white p-3 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex min-w-0 items-center gap-2">
          <Volume2 size={14} className="shrink-0 text-indigo-600" />
          <span className="truncate font-semibold text-brand-ink">
            {note.uploaded_by ? `Audio brief · ${note.uploaded_by}` : note.name}
          </span>
          {showPurpose && (
            <span className="rounded-md border border-hairline bg-[#fafbfc] px-1.5 py-0.5 text-[11px] font-medium text-slate-600">
              {PURPOSE_LABEL[note.purpose] ?? "Voice note"}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
          <span>
            {(note.size_bytes / 1024).toFixed(0)} KB
            {tz ? ` · ${fmtDay(note.at, tz)}` : ""}
          </span>
          <button
            type="button"
            onClick={() => apiDownload(`/voice-notes/${note.id}/stream?download=1`, note.name)}
            title="Download audio"
            className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-indigo-600 cursor-pointer"
          >
            <Download size={13} />
          </button>
          {canDelete && onDeleted && (
            <button
              type="button"
              disabled={deleting}
              onClick={handleDelete}
              title="Remove voice note"
              className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-50 cursor-pointer"
            >
              <Trash2 size={13} />
            </button>
          )}
        </div>
      </div>

      <div className="mt-2.5 flex items-center gap-3">
        <button
          type="button"
          disabled={!src || loading}
          onClick={togglePlay}
          aria-label={playing ? "Pause voice note" : "Play voice note"}
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white transition-all hover:bg-indigo-700 active:scale-95 disabled:opacity-50 cursor-pointer"
        >
          {playing ? <Pause size={15} /> : <Play size={15} className="translate-x-[1px]" />}
        </button>

        <div className="min-w-0 flex-1">
          {loading ? (
            <div className="text-xs text-slate-400">Loading audio…</div>
          ) : (
            <>
              <div
                role="slider"
                tabIndex={0}
                aria-label="Audio playback progress"
                aria-valuemin={0}
                aria-valuemax={Math.round(duration || 0)}
                aria-valuenow={Math.round(currentTime)}
                onClick={(e) => {
                  const rect = e.currentTarget.getBoundingClientRect();
                  if (rect.width > 0) seek((e.clientX - rect.left) / rect.width);
                }}
                className="group relative flex h-5 w-full cursor-pointer items-center"
              >
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                  <div className="h-full rounded-full bg-indigo-600 transition-[width] duration-100" style={{ width: `${pct}%` }} />
                </div>
              </div>
              <div className="flex items-center justify-between text-[11px] text-slate-500">
                <span className="tabular font-medium text-slate-700">
                  {fmtSecs(currentTime)} / {duration > 0 ? fmtSecs(duration) : "--:--"}
                </span>
                <span className="truncate max-w-[8.5rem] sm:max-w-[14rem] text-slate-400">{note.name}</span>
              </div>
            </>
          )}
        </div>

        <button
          type="button"
          onClick={toggleRate}
          title="Playback speed"
          className="tabular shrink-0 rounded-lg border border-hairline bg-[#fafbfc] px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
        >
          {rate}x
        </button>
      </div>

      {err && <div className="mt-2 text-xs text-red-600">{err}</div>}
      {src && (
        <audio
          ref={audioRef}
          preload="metadata"
          src={src}
          className="hidden"
          onLoadedMetadata={(e) => {
            const d = e.currentTarget.duration;
            if (Number.isFinite(d) && d > 0) setDuration(d);
          }}
          onDurationChange={(e) => {
            const d = e.currentTarget.duration;
            if (Number.isFinite(d) && d > 0) setDuration(d);
          }}
          onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
          onEnded={() => {
            setPlaying(false);
            setCurrentTime(0);
          }}
          onPause={() => setPlaying(false)}
          onPlay={() => setPlaying(true)}
        />
      )}
    </div>
  );
}

export function VoiceNoteList({
  notes,
  tz,
  canDelete,
  showPurpose,
  onDeleted,
}: {
  notes: VoiceNote[];
  tz?: string;
  canDelete?: boolean;
  showPurpose?: boolean;
  onDeleted?: (id: number) => void;
}) {
  if (!notes.length) return null;
  return (
    <div className="mt-2.5 space-y-2">
      {notes.map((vn) => (
        <VoiceNotePlayer
          key={vn.id}
          note={vn}
          tz={tz}
          canDelete={canDelete}
          showPurpose={showPurpose}
          onDeleted={onDeleted}
        />
      ))}
    </div>
  );
}

/**
 * Unified Voice Note recorder & uploader: renders ONE clear voice-note composer on a form
 * (instead of duplicating separate boxes under Description and Special Note).
 */
export function VoiceNoteInput({
  purpose: defaultPurpose = "description",
  fixedPurpose,
  notes,
  onAdded,
  onRemoved,
  taskId,
  projectId,
  title = "Voice note (optional)",
  description = "Record an audio message or upload a recording so the assignee can listen directly.",
  hideList = false,
}: {
  purpose?: "description" | "special_note" | "general";
  fixedPurpose?: "description" | "special_note" | "general";
  notes: VoiceNote[];
  onAdded: (vn: VoiceNote) => void;
  onRemoved: (id: number) => void;
  taskId?: number;
  projectId?: number;
  title?: string;
  description?: string;
  hideList?: boolean;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);
  const startedAtRef = useRef<number>(0);

  const [selectedPurpose, setSelectedPurpose] = useState<"description" | "special_note">(
    defaultPurpose === "special_note" ? "special_note" : "description",
  );
  const activePurpose = fixedPurpose ?? selectedPurpose;

  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const stopTracks = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) track.stop();
      streamRef.current = null;
    }
  };

  useEffect(() => () => stopTracks(), []);

  const uploadBlob = async (file: File, durationSec?: number) => {
    setError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("purpose", activePurpose);
      if (durationSec !== undefined) form.append("duration_seconds", String(durationSec));
      if (taskId !== undefined) form.append("task_id", String(taskId));
      if (projectId !== undefined) form.append("project_id", String(projectId));
      const vn = await apiUploadForm<VoiceNote>("/voice-notes", form);
      onAdded(vn);
    } catch (e) {
      setError(e);
    } finally {
      setUploading(false);
    }
  };

  const startRecording = async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      const insecureHint = !window.isSecureContext
        ? " Browser blocked microphone because this page is not on HTTPS or localhost. Open the HTTPS tunnel URL instead of a plain HTTP IP."
        : "";
      setError(new Error(`Your browser does not support audio recording here.${insecureHint} Use Upload audio instead.`));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const { mimeType, ext } = pickRecorderMime();
      const rec = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      rec.onstop = () => {
        const dur = Math.max(1, Math.round((Date.now() - startedAtRef.current) / 1000));
        const blobType = rec.mimeType || mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: blobType });
        stopTracks();
        setRecording(false);
        if (blob.size > 0) {
          const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
          const file = new File([blob], `voice-${activePurpose}-${stamp}.${ext}`, { type: blobType });
          void uploadBlob(file, dur);
        }
      };
      recorderRef.current = rec;
      startedAtRef.current = Date.now();
      setElapsed(0);
      setRecording(true);
      rec.start(250);
      timerRef.current = window.setInterval(() => {
        setElapsed(Math.floor((Date.now() - startedAtRef.current) / 1000));
      }, 500);
    } catch (e) {
      stopTracks();
      setRecording(false);
      setError(e instanceof Error ? e : new Error("Microphone permission denied"));
    }
  };

  const stopRecording = () => {
    const rec = recorderRef.current;
    if (rec && rec.state !== "inactive") rec.stop();
  };

  const cancelRecording = () => {
    const rec = recorderRef.current;
    chunksRef.current = [];
    if (rec && rec.state !== "inactive") {
      rec.onstop = () => {
        stopTracks();
        setRecording(false);
      };
      rec.stop();
    } else {
      stopTracks();
      setRecording(false);
    }
  };

  const visibleNotes = hideList ? [] : fixedPurpose ? notes.filter((n) => n.purpose === fixedPurpose) : notes;

  return (
    <div className="rounded-xl border border-hairline bg-[#fafbfc] p-3.5 sm:px-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="text-[13px] font-semibold text-brand-ink">{title}</div>
          <p className="mt-0.5 text-xs text-slate-500">{description}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!fixedPurpose && !recording && (
            <div className="inline-flex rounded-lg border border-hairline bg-white p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setSelectedPurpose("description")}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer ${
                  selectedPurpose === "description" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Description
              </button>
              <button
                type="button"
                onClick={() => setSelectedPurpose("special_note")}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer ${
                  selectedPurpose === "special_note" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Special note
              </button>
            </div>
          )}

          {!recording ? (
            <>
              <button
                type="button"
                disabled={uploading}
                onClick={startRecording}
                className="inline-flex min-h-[38px] items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-brand-ink transition-colors hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
              >
                <span className="h-2.5 w-2.5 rounded-full bg-red-600" />
                Record audio
              </button>
              <input
                ref={fileRef}
                type="file"
                accept="audio/*,.webm,.mp3,.m4a,.mp4,.wav,.ogg,.opus,.aac"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file) void uploadBlob(file);
                }}
              />
              <button
                type="button"
                disabled={uploading}
                onClick={() => fileRef.current?.click()}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
              >
                <Upload size={13} /> {uploading ? "Uploading…" : "Upload audio"}
              </button>
            </>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <span className="tabular inline-flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700">
                <span className="h-2 w-2 rounded-full bg-red-600 animate-pulse" /> Recording {fmtSecs(elapsed)}
              </span>
              <button
                type="button"
                onClick={stopRecording}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700 cursor-pointer"
              >
                <Square size={11} /> Stop &amp; attach
              </button>
              <button
                type="button"
                onClick={cancelRecording}
                className="inline-flex min-h-[38px] items-center rounded-lg border border-hairline bg-white px-2.5 py-1.5 text-xs text-slate-600 hover:bg-slate-50 cursor-pointer"
              >
                Cancel
              </button>
            </div>
          )}
        </div>
      </div>

      {error ? <div className="mt-2.5"><ErrorNote error={error} /></div> : null}
      {visibleNotes.length > 0 && (
        <div className="mt-3">
          <VoiceNoteList notes={visibleNotes} canDelete showPurpose={!fixedPurpose} onDeleted={onRemoved} />
        </div>
      )}
    </div>
  );
}

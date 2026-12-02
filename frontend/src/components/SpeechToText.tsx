import { Check, Loader2, Mic, Square, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import SpeechRecognition, { useSpeechRecognition } from "react-speech-recognition";
import { ErrorNote } from "@/components/ui";
import { api, apiUploadForm } from "@/lib/api";

export type ExtractedVoiceFields = {
  title: string | null;
  description: string | null;
  special_note: string | null;
  expected_result: string | null;
  priority: "critical" | "high" | "medium" | "low" | null;
  due_date: string | null;
};

type ParseTranscriptResponse = {
  transcript: string;
  fields: ExtractedVoiceFields;
};

type TranscribeResponse = {
  text: string;
  language: string;
  engine: string;
  fields: ExtractedVoiceFields | null;
};

function fmtSecs(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

function pickMime(): { mimeType: string; ext: string } {
  if (typeof MediaRecorder === "undefined") return { mimeType: "", ext: "webm" };
  const opts = [
    { mimeType: "audio/webm;codecs=opus", ext: "webm" },
    { mimeType: "audio/webm", ext: "webm" },
    { mimeType: "audio/mp4", ext: "m4a" },
    { mimeType: "audio/ogg;codecs=opus", ext: "ogg" },
    { mimeType: "audio/ogg", ext: "ogg" },
  ];
  for (const o of opts) {
    if (MediaRecorder.isTypeSupported(o.mimeType)) return o;
  }
  return { mimeType: "", ext: "webm" };
}

/**
 * Fallback audio capture for browsers without Web Speech API (e.g. Firefox).
 */
function useAudioFallback({
  targetType,
  companyId,
  onDone,
}: {
  targetType: "task" | "project";
  companyId?: number | string | null;
  onDone: (res: TranscribeResponse) => void;
}) {
  const recRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<number | null>(null);
  const startedRef = useRef(0);

  const [recording, setRecording] = useState(false);
  const [converting, setConverting] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<unknown>(null);

  const cleanup = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      for (const t of streamRef.current.getTracks()) t.stop();
      streamRef.current = null;
    }
  };

  useEffect(() => () => cleanup(), []);

  const start = async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      const insecureHint = !window.isSecureContext
        ? " Browser blocked microphone because this page is not on HTTPS or localhost. Open the HTTPS tunnel URL instead of a plain HTTP IP."
        : "";
      setError(new Error(`Microphone recording is not supported in this browser.${insecureHint}`));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const { mimeType, ext } = pickMime();
      const rec = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      rec.onstop = async () => {
        const blobType = rec.mimeType || mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: blobType });
        cleanup();
        setRecording(false);
        if (!blob.size) return;
        setConverting(true);
        try {
          const form = new FormData();
          form.append("file", new File([blob], `dictation.${ext}`, { type: blobType }));
          form.append("mode", "smart");
          form.append("target_type", targetType);
          if (companyId) form.append("company_id", String(companyId));
          const res = await apiUploadForm<TranscribeResponse>("/ai/transcribe", form);
          onDone(res);
        } catch (err) {
          setError(err);
        } finally {
          setConverting(false);
        }
      };
      recRef.current = rec;
      startedRef.current = Date.now();
      setElapsed(0);
      setRecording(true);
      rec.start(250);
      timerRef.current = window.setInterval(() => {
        setElapsed(Math.floor((Date.now() - startedRef.current) / 1000));
      }, 500);
    } catch (err) {
      cleanup();
      setRecording(false);
      setError(err instanceof Error ? err : new Error("Microphone permission denied."));
    }
  };

  const stop = () => {
    const rec = recRef.current;
    if (rec && rec.state !== "inactive") rec.stop();
  };

  const cancel = () => {
    const rec = recRef.current;
    chunksRef.current = [];
    if (rec && rec.state !== "inactive") {
      rec.onstop = () => {
        cleanup();
        setRecording(false);
      };
      rec.stop();
    } else {
      cleanup();
      setRecording(false);
    }
  };

  return { recording, converting, elapsed, error, start, stop, cancel };
}

/**
 * Single top Mic control on Task/Project forms.
 * Uses `react-speech-recognition` (Web Speech API) for accurate real-time dictation,
 * parses the transcript into structured fields via `/ai/parse-transcript`,
 * and falls back cleanly to MediaRecorder + `/ai/transcribe` on unsupported browsers.
 */
export function SmartVoiceDictationBar({
  targetType,
  companyId,
  onApplyFields,
}: {
  targetType: "task" | "project";
  companyId?: number | string | null;
  onApplyFields: (fields: ExtractedVoiceFields, rawText: string) => void;
}) {
  const {
    transcript,
    interimTranscript,
    listening,
    isMicrophoneAvailable,
    resetTranscript,
    browserSupportsSpeechRecognition,
    browserSupportsContinuousListening,
  } = useSpeechRecognition();

  const [elapsed, setElapsed] = useState(0);
  const [parsing, setParsing] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  const startedAtRef = useRef(0);
  const sessionActiveRef = useRef(false);
  const cancelledRef = useRef(false);
  const wasListeningRef = useRef(false);
  const transcriptRef = useRef("");
  transcriptRef.current = transcript;

  const fallback = useAudioFallback({
    targetType,
    companyId,
    onDone: (res) => {
      if (!res.text) {
        setStatusNote("No speech heard — try speaking closer to your microphone.");
        return;
      }
      if (res.fields) {
        onApplyFields(res.fields, res.text);
      } else {
        onApplyFields(
          { title: res.text.slice(0, 120), description: res.text, special_note: null, expected_result: null, priority: null, due_date: null },
          res.text,
        );
      }
      setStatusNote(`Text filled from voice (${res.engine}). Check the fields below before assigning.`);
    },
  });

  const applyTranscript = useCallback(
    async (spoken: string) => {
      const clean = spoken.trim();
      if (!clean) {
        setStatusNote("No clear speech heard — tap Speak details and try again.");
        return;
      }
      setParsing(true);
      setError(null);
      try {
        const res = await api<ParseTranscriptResponse>("/ai/parse-transcript", {
          method: "POST",
          body: {
            transcript: clean,
            target_type: targetType,
            company_id: companyId ? Number(companyId) : null,
          },
        });
        onApplyFields(res.fields, clean);
        setStatusNote("Text filled from voice. Check the fields below before assigning.");
      } catch (err) {
        // Still apply raw text cleanly so spoken words are never lost even if parsing fails
        onApplyFields(
          { title: clean.slice(0, 120), description: clean, special_note: null, expected_result: null, priority: null, due_date: null },
          clean,
        );
        setStatusNote("Voice converted to text. Review the fields below.");
        setError(err);
      } finally {
        setParsing(false);
      }
    },
    [companyId, onApplyFields, targetType],
  );

  // Elapsed timer while speech recognition is actively listening
  useEffect(() => {
    if (!listening) return;
    startedAtRef.current = Date.now();
    setElapsed(0);
    const id = window.setInterval(() => {
      setElapsed(Math.floor((Date.now() - startedAtRef.current) / 1000));
    }, 500);
    return () => window.clearInterval(id);
  }, [listening]);

  // Finalize once listening transitions from active -> stopped (both manual Stop & Android utterance end)
  useEffect(() => {
    if (listening) {
      wasListeningRef.current = true;
      return;
    }
    if (wasListeningRef.current && sessionActiveRef.current) {
      wasListeningRef.current = false;
      sessionActiveRef.current = false;
      if (!cancelledRef.current) {
        void applyTranscript(transcriptRef.current);
      }
      cancelledRef.current = false;
    }
  }, [listening, applyTranscript]);

  // Stop listening gracefully if user navigates away mid-dictation
  useEffect(() => {
    return () => {
      if (sessionActiveRef.current) {
        cancelledRef.current = true;
        void SpeechRecognition.abortListening();
      }
    };
  }, []);

  const handleStart = async () => {
    setError(null);
    setStatusNote(null);

    if (!window.isSecureContext) {
      setError(
        new Error(
          "Browser blocked microphone because this page is not on HTTPS or localhost. Open the HTTPS tunnel URL instead of a plain HTTP IP.",
        ),
      );
      return;
    }

    if (!browserSupportsSpeechRecognition) {
      await fallback.start();
      return;
    }

    if (!isMicrophoneAvailable) {
      setError(new Error("Microphone permission is blocked or unavailable. Allow microphone access in browser settings and try again."));
      return;
    }

    cancelledRef.current = false;
    wasListeningRef.current = false;
    sessionActiveRef.current = true;
    resetTranscript();

    try {
      const lang = typeof navigator !== "undefined" && navigator.language?.startsWith("en") ? navigator.language : "en-US";
      await SpeechRecognition.startListening({
        continuous: browserSupportsContinuousListening,
        language: lang,
      });
    } catch (err) {
      sessionActiveRef.current = false;
      setError(err instanceof Error ? err : new Error("Could not start voice recognition."));
    }
  };

  const handleStop = async () => {
    if (!browserSupportsSpeechRecognition) {
      fallback.stop();
      return;
    }
    await SpeechRecognition.stopListening();
  };

  const handleCancel = async () => {
    if (!browserSupportsSpeechRecognition) {
      fallback.cancel();
      return;
    }
    cancelledRef.current = true;
    sessionActiveRef.current = false;
    wasListeningRef.current = false;
    await SpeechRecognition.abortListening();
    resetTranscript();
  };

  const isRecording = browserSupportsSpeechRecognition ? listening : fallback.recording;
  const isBusy = parsing || fallback.converting;
  const activeElapsed = browserSupportsSpeechRecognition ? elapsed : fallback.elapsed;
  const activeError = error ?? fallback.error;
  const livePreview = (transcript || interimTranscript).trim();
  const subject = targetType === "task" ? "task" : "project";

  return (
    <div className="mb-5 rounded-xl border border-hairline bg-[#fafbfc] p-3.5 sm:px-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-hairline bg-white text-indigo-600 shadow-2xs">
            <Mic size={16} />
          </span>
          <div>
            <div className="text-[13px] font-semibold text-brand-ink">Speak to fill {subject} details</div>
            <p className="mt-0.5 text-xs text-slate-500">
              One microphone for audio-to-text: state the title, work details, priority, and deadline.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {!isRecording && !isBusy && (
            <button
              type="button"
              onClick={() => void handleStart()}
              className="inline-flex min-h-[40px] w-full sm:w-auto items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition-all hover:bg-indigo-700 active:translate-y-px cursor-pointer"
            >
              <Mic size={14} /> Speak details
            </button>
          )}

          {isRecording && (
            <>
              <span className="tabular inline-flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700">
                <span className="h-2 w-2 rounded-full bg-red-600 animate-pulse" />
                {fmtSecs(activeElapsed)}
              </span>
              <button
                type="button"
                onClick={() => void handleStop()}
                className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-red-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-red-700 cursor-pointer"
              >
                <Square size={11} /> Stop &amp; fill
              </button>
              <button
                type="button"
                onClick={() => void handleCancel()}
                className="inline-flex min-h-[40px] items-center gap-1 rounded-lg border border-hairline bg-white px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 cursor-pointer"
              >
                <X size={13} /> Cancel
              </button>
            </>
          )}

          {isBusy && (
            <span className="inline-flex min-h-[40px] items-center gap-2 rounded-lg border border-hairline bg-white px-3.5 py-2 text-xs font-medium text-slate-700">
              <Loader2 size={14} className="animate-spin text-indigo-600" /> Filling form from speech…
            </span>
          )}
        </div>
      </div>

      {isRecording && livePreview && (
        <p className="mt-3 rounded-lg border border-hairline bg-white px-3 py-2 text-xs text-slate-700">
          “{livePreview}”
        </p>
      )}
      {statusNote && !isRecording && !isBusy && (
        <p className="mt-2.5 flex items-center gap-1.5 text-xs font-medium text-emerald-700">
          <Check size={14} className="shrink-0" /> {statusNote}
        </p>
      )}
      {activeError ? <div className="mt-2.5"><ErrorNote error={activeError} /></div> : null}
    </div>
  );
}

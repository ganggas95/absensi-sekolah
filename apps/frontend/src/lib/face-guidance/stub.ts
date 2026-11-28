import { GUIDANCE_MESSAGES, type GuidanceState } from "./constants";

export type GuidanceStubValue =
  | GuidanceState
  | "loading"
  | "unavailable"
  | "off";

type Listener = (value: GuidanceStubValue) => void;

let current: GuidanceStubValue = "ready";
const listeners = new Set<Listener>();

export const guidanceStubEnabled =
  process.env.NEXT_PUBLIC_FACE_GUIDANCE_STUB === "1" &&
  process.env.NODE_ENV !== "production";

export function isGuidanceStubEnabled(): boolean {
  return guidanceStubEnabled;
}

export function getGuidanceStub(): GuidanceStubValue {
  return current;
}

export function setGuidanceStub(value: GuidanceStubValue): void {
  current = value;
  listeners.forEach((listener) => listener(value));
}

export function subscribeGuidanceStub(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function stubMessage(value: GuidanceStubValue): string {
  if (value === "loading") return "Menyiapkan pendeteksi wajah...";
  if (value === "unavailable") {
    return "Panduan otomatis tidak tersedia. Posisikan wajah di bingkai lalu ambil foto.";
  }
  if (value === "off") return "";
  return GUIDANCE_MESSAGES[value];
}

function install(): void {
  if (typeof window === "undefined" || !guidanceStubEnabled) return;
  (window as unknown as { __faceGuidanceStub?: unknown }).__faceGuidanceStub = {
    set: (value: GuidanceStubValue) => setGuidanceStub(value),
    get: () => getGuidanceStub(),
    reset: () => setGuidanceStub("ready"),
  };
}

install();

declare global {
  interface Window {
    __faceGuidanceStub?: {
      set: (value: GuidanceStubValue) => void;
      get: () => GuidanceStubValue;
      reset: () => void;
    };
  }
}

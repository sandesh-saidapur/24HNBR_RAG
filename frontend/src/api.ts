import type { AskResponse, Car, CarDetail, CircuitSegments, Lap, MediaItem, MomentRow, PhotoHit, TrackOutline } from "./types";

// The public demo has no server: it reads JSON exported by scripts/export_static_demo.py.
// Build it with VITE_STATIC_DEMO=true. The file names must match demo_name() in that script.
const STATIC = import.meta.env.VITE_STATIC_DEMO === "true";

function demoName(path: string): string {
  return `${path.replace(/^\/api\//, "").replace(/[/?&=]/g, "_")}.json`;
}

async function get<T>(path: string): Promise<T> {
  const url = STATIC ? `${import.meta.env.BASE_URL}demo/${demoName(path)}` : path;
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return (await response.json()) as T;
}

export const api = {
  cars: () => get<Car[]>("/api/cars"),
  car: (n: number) => get<CarDetail>(`/api/cars/${n}`),
  laps: (n: number) => get<Lap[]>(`/api/cars/${n}/laps?limit=2000`),
  media: () => get<MediaItem[]>("/api/media"),
  track: () => get<TrackOutline>("/api/track"),
  circuit: () => get<CircuitSegments>("/api/track/circuit"),
  // The demo holds one state per media item, at whole seconds.
  moment: (t: number) => get<MomentRow>(STATIC ? `/api/moment?t=${Math.round(t)}` : `/api/moment?t=${encodeURIComponent(t)}`),
  async searchPhotos(q: string, k = 8): Promise<PhotoHit[]> {
    if (STATIC) throw new Error("Photo search needs the live API.");
    const params = new URLSearchParams({ q, k: String(k) });
    const response = await fetch(`/api/search/photos?${params}`);
    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as { detail?: string };
      throw new Error(body.detail ?? `search failed (${response.status})`);
    }
    return (await response.json()) as PhotoHit[];
  },
  async ask(body: { question: string; car_number?: number; file?: string }): Promise<AskResponse> {
    if (STATIC) {
      let table: Record<string, AskResponse>;
      try {
        table = await get<Record<string, AskResponse>>("/api/answers");
      } catch {
        throw new Error("Prepared answers are not in this build yet.");
      }
      const found = table[body.question];
      if (!found) throw new Error("Only the prepared questions can be answered in the public demo.");
      return found;
    }
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error(`/api/ask: ${response.status}`);
    return (await response.json()) as AskResponse;
  },
};

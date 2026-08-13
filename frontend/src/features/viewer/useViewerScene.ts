import { useEffect, useState } from "react";
import type { ViewerScene } from "../../types/scenarioSpec";

const API_BASE = "http://localhost:8000";

interface UseViewerSceneResult {
  scene: ViewerScene | null;
  loading: boolean;
  error: string | null;
}

export function useViewerScene(scenarioId: string | null): UseViewerSceneResult {
  const [scene, setScene] = useState<ViewerScene | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!scenarioId) {
      setScene(null);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    fetch(`${API_BASE}/scenarios/${scenarioId}/viewer-scene`)
      .then((res) => {
        if (!res.ok) {
          throw new Error(`viewer-scene request failed: ${res.status}`);
        }
        return res.json();
      })
      .then((data: ViewerScene) => {
        if (!cancelled) {
          setScene(data);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : String(err));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [scenarioId]);

  return { scene, loading, error };
}

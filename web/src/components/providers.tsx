"use client";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { AnimateUIProvider } from "@animate-ui/react/provider";
import { ReducedMotionConfig } from "@animate-ui/react/utils/motion";
import { api } from "@/lib/api";
import type {
  DatabaseHealth,
  ResearchHealth,
  ResearchModels,
} from "@/lib/types";
type Connection = {
  state: "checking" | "online" | "offline";
  health: ResearchHealth | null;
  models: ResearchModels | null;
  databaseState: "checking" | "online" | "offline";
  databaseHealth: DatabaseHealth | null;
  refresh: () => Promise<void>;
};
const ResearchContext = createContext<Connection | null>(null);
export function Providers({ children }: { children: ReactNode }) {
  const [state, setState] = useState<Connection["state"]>("checking");
  const [health, setHealth] = useState<ResearchHealth | null>(null);
  const [models, setModels] = useState<ResearchModels | null>(null);
  const [databaseState, setDatabaseState] =
    useState<Connection["databaseState"]>("checking");
  const [databaseHealth, setDatabaseHealth] = useState<DatabaseHealth | null>(
    null,
  );
  const request = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setState("checking");
    setDatabaseState("checking");
    const researchCheck = (async () => {
      try {
        const [nextHealth, nextModels] = await Promise.all([
          api<ResearchHealth>("/health", { signal: controller.signal }),
          api<ResearchModels>("/research", { signal: controller.signal }),
        ]);
        if (controller.signal.aborted) return;
        setHealth(nextHealth);
        setModels(nextModels);
        setState("online");
      } catch {
        if (!controller.signal.aborted) {
          setHealth(null);
          setModels(null);
          setState("offline");
        }
      }
    })();
    const databaseCheck = (async () => {
      try {
        const next = await api<DatabaseHealth>("/database/health", {
          signal: controller.signal,
        });
        if (!controller.signal.aborted) {
          setDatabaseHealth(next);
          setDatabaseState("online");
        }
      } catch {
        if (!controller.signal.aborted) {
          setDatabaseHealth(null);
          setDatabaseState("offline");
        }
      }
    })();
    await Promise.all([researchCheck, databaseCheck]);
  }, []);
  useEffect(() => {
    void refresh();
    return () => request.current?.abort();
  }, [refresh]);
  return (
    <AnimateUIProvider tempo={0.85}>
      <ReducedMotionConfig>
        <ResearchContext.Provider
          value={{
            state,
            health,
            models,
            databaseState,
            databaseHealth,
            refresh,
          }}
        >
          {children}
        </ResearchContext.Provider>
      </ReducedMotionConfig>
    </AnimateUIProvider>
  );
}
export function useResearch() {
  const context = useContext(ResearchContext);
  if (!context) throw new Error("Research provider is missing.");
  return context;
}

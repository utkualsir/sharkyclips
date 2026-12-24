import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { easyApi, type EasySettings, type UiMode } from "./api";

// Easy mode (default) or Pro mode (every tool). Remembered on the server (config ui_mode) and in
// this browser for the first paint, so the right screen shows without a flash.
const KEY = "sc-ui-mode";
const BIG = "sc-big"; // 1.2.119 Easy mode: big letters and buttons, fewer things on each screen (config ui_big)

function stored(): UiMode {
  try {
    return localStorage.getItem(KEY) === "pro" ? "pro" : "easy";
  } catch {
    return "easy";
  }
}

interface Ctx {
  mode: UiMode;
  settings: EasySettings | null;
  setMode: (m: UiMode) => void;
  update: (s: Partial<Omit<EasySettings, "downloads">>) => Promise<void>;
}

const UiCtx = createContext<Ctx>({ mode: "easy", settings: null, setMode: () => {}, update: async () => {} });

export function UiModeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<UiMode>(stored);
  const [settings, setSettings] = useState<EasySettings | null>(null);
  // 1.2.129: one save after the other. Two at once ("Open all tools", then "Back" right away) could reach the server
  // the other way round: the older choice won, and its late answer switched the screen back too.
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const last = useRef(0);

  const apply = useCallback((s: EasySettings) => {
    setSettings(s);
    setModeState(s.mode);
    try {
      localStorage.setItem(KEY, s.mode);
      localStorage.setItem(BIG, s.big ? "1" : "0");
    } catch {
      /* private mode */
    }
  }, []);

  useEffect(() => {
    easyApi.settings().then((s) => last.current === 0 && apply(s)).catch(() => {}); // (a choice made meanwhile is newer)
  }, [apply]);

  useEffect(() => {
    document.documentElement.dataset.ui = mode;
    if (!settings) return; // index.html set it from the last visit
    if (settings.big && mode === "easy") document.documentElement.dataset.big = "on";
    else delete document.documentElement.dataset.big;
  }, [mode, settings]);

  const update = useCallback(
    async (s: Partial<Omit<EasySettings, "downloads">>) => {
      if (s.mode) setModeState(s.mode);
      setSettings((cur) => (cur ? { ...cur, ...s } : cur));
      const my = ++last.current;
      const before = Promise.race([line.current, new Promise((f) => window.setTimeout(f, 10000))]); // (one that hangs never holds the rest)
      const sent = before.then(() => easyApi.saveSettings(s));
      line.current = sent.catch(() => {});
      try {
        const now = await sent;
        if (my === last.current) apply(now); // the newest answer knows every save before it
      } catch {
        /* offline: the local choice stays for this session */
      }
    },
    [apply],
  );

  const setMode = useCallback((m: UiMode) => void update({ mode: m }), [update]);
  return <UiCtx.Provider value={{ mode, settings, setMode, update }}>{children}</UiCtx.Provider>;
}

export const useUiMode = () => useContext(UiCtx);

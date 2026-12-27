// The small "..." menu: the board's "More" (1.2.102) and every clip card's own (1.2.137). The whole menu works from the
// keyboard: Enter opens it on its first line, the arrows walk through it, Escape goes back to its button.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "./Icons";

export interface MenuItem {
  icon: string;
  label: string;
  run: () => void;
  testid?: string;
  title?: string;
  /** a small number at the end of the line */
  n?: string;
  disabled?: boolean;
}

export function ActionMenu({
  items,
  label,
  className = "",
  button = "btn",
  testid,
  busy = false,
  children,
}: {
  items: (MenuItem | null | false | undefined)[];
  /** what a screen reader hears (the button may show only dots) */
  label: string;
  className?: string;
  button?: string;
  testid: string;
  busy?: boolean;
  /** the button's content (default: the dots) */
  children?: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const byKey = useRef(false);
  const own = () => box.current?.querySelector<HTMLButtonElement>(".sh-more-btn");
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    const lines = () => [...(box.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not(:disabled)') ?? [])];
    const key = (e: KeyboardEvent) => {
      if (e.key === "Tab") return setOpen(false);
      const all = lines();
      const at = all.indexOf(document.activeElement as HTMLButtonElement);
      const to =
        e.key === "ArrowDown" ? (at + 1) % all.length
        : e.key === "ArrowUp" ? (at <= 0 ? all.length : at) - 1
        : e.key === "Home" ? 0
        : e.key === "End" ? all.length - 1
        : null;
      if (to === null && e.key !== "Escape") return;
      e.preventDefault();
      if (to !== null) return all[to]?.focus();
      setOpen(false);
      own()?.focus();
    };
    if (byKey.current) lines()[0]?.focus();
    window.addEventListener("mousedown", close);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("mousedown", close);
      window.removeEventListener("keydown", key);
    };
  }, [open]);
  const shown = items.filter((x): x is MenuItem => !!x);
  if (!shown.length) return null;
  return (
    <div className={`sh-more ${className}${open ? " is-open" : ""}`} ref={box}>
      <button
        type="button"
        className={`${button} sh-more-btn`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={children ? undefined : label}
        title={children ? undefined : label}
        aria-busy={busy || undefined}
        onClick={(e) => {
          byKey.current = e.detail === 0; // Enter / Space, not the mouse
          setOpen((v) => !v);
        }}
        onKeyDown={(e) => {
          if (open || e.key !== "ArrowDown") return;
          e.stopPropagation(); // (the open menu listens on the window: this press would move on to the second line)
          e.preventDefault();
          byKey.current = true;
          setOpen(true);
        }}
        data-testid={testid}
      >
        {busy ? <span className="spinner" /> : children ?? <Icon name="more" />}
      </button>
      {open && (
        <div className="sh-more-pop" role="menu" aria-label={label}>
          {shown.map((x) => (
            <button
              key={x.testid ?? x.label}
              type="button"
              role="menuitem"
              data-testid={x.testid}
              title={x.title}
              disabled={x.disabled}
              onClick={() => {
                // the chosen line goes away: its button takes the focus, so a window it opens gives it back there when it closes
                own()?.focus();
                setOpen(false);
                x.run();
              }}
            >
              <Icon name={x.icon} size={15} /> <span>{x.label}</span>
              {x.n && <span className="share-pick-n mono">{x.n}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

import { useEffect, useRef } from "react";

let seq = 0;

/** 1.2.125: while a dialog is open, Back (the browser's, the mouse's, Alt+Left) closes the dialog instead of leaving the
 * page. The dialog gets its own step in the history with the same address, so the router never sees a change. */
export function useBackCloses(onClose: () => void): void {
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const me = ++seq;
    // (React's strict mode opens every effect twice: the step that is still ours is used again)
    if (typeof history.state?.dialog === "number") history.replaceState({ ...history.state, dialog: me }, "");
    else history.pushState({ dialog: me }, "");
    const back = () => {
      if (history.state?.dialog !== me) close.current();
    };
    window.addEventListener("popstate", back);
    return () => {
      window.removeEventListener("popstate", back);
      // closed another way: our step goes away too, unless a link already led to another page or a new dialog took it over
      window.setTimeout(() => {
        if (history.state?.dialog === me) history.back();
      }, 0);
    };
  }, []);
}

import { useEffect, useRef } from "react";

let seq = 0;

/** Takes the dialog's own step out of the history. The browser does that a moment later: a page somebody opened in
 * that moment would be undone by it, so that page is opened once more. */
function dropStep(): void {
  const here = location.hash;
  let went = "";
  const end = () => {
    window.clearTimeout(timer);
    window.removeEventListener("hashchange", moved);
    window.removeEventListener("popstate", landed);
  };
  const moved = (e: HashChangeEvent) => {
    const to = new URL(e.newURL).hash;
    if (to !== here) went = to;
    else if (went) {
      end();
      location.hash = went;
    }
  };
  // 1.2.127: on a busy PC both steps are over before the first "hashchange" is told (that one always comes later);
  // "popstate" is told at once, for the page somebody opened too
  const landed = () => {
    if (location.hash !== here) went = location.hash;
    else {
      end();
      if (went) location.hash = went;
    }
  };
  const timer = window.setTimeout(end, 1500);
  window.addEventListener("hashchange", moved);
  window.addEventListener("popstate", landed);
  history.back();
}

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
        if (history.state?.dialog === me) dropStep();
      }, 0);
    };
  }, []);
}

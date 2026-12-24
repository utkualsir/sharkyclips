// 1.2.125 The sample project is never shared: every Share button on it says so in one sentence and offers the next step.
import { useRef } from "react";
import { useI18n } from "../i18n";
import { handOverDrop } from "../importFlow";
import { go, href } from "../router";
import { Icon } from "./Icons";
import { Modal } from "./ui";

export function SampleNote({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  const file = useRef<HTMLInputElement>(null);
  return (
    <Modal title={t("sample.share_title")} onClose={onClose}>
      <div data-testid="sample-note" style={{ display: "grid", gap: 18, justifyItems: "start" }}>
        <p style={{ margin: 0 }}>{t("sample.share_body")}</p>
        <button type="button" className="btn btn-primary btn-lg" data-autofocus data-testid="sample-own" onClick={() => file.current?.click()}>
          <Icon name="upload" /> {t("sample.pick_own")}
        </button>
        <input
          ref={file}
          type="file"
          accept="video/*,.mkv,.flv,.ts"
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (!f) return;
            onClose();
            handOverDrop(f); // the create screen starts with it
            go(href.library);
          }}
        />
      </div>
    </Modal>
  );
}

// 1.2.125: the local AI that writes the titles isn't installed: one slim line on the clip board, once. "Install" opens
// the app's own download step (SetupDownloads) in a window; the x closes the line for good.
import { useState } from "react";
import { fmtBytes } from "../format";
import { useI18n } from "../i18n";
import { shareApi } from "../share";
import { Icon } from "./Icons";
import { SetupDownloads } from "./SetupDownloads";
import { Modal } from "./ui";

export function TitleHelper({ size, onChanged }: { size: number; onChanged: () => void }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [gone, setGone] = useState(false);
  if (gone) return null;
  return (
    <>
      <div className="notice setup-banner" role="note" data-testid="title-helper" style={{ margin: "0 0 14px" }}>
        <Icon name="sparkles" size={16} />
        <span>{t("th.line", { size: fmtBytes(size * 1024 * 1024) })}</span>
        <button type="button" className="btn btn-sm" onClick={() => setOpen(true)} data-testid="title-helper-install">
          {t("th.install")}
        </button>
        <button
          type="button"
          className="btn btn-sm btn-ghost icon-btn"
          aria-label={t("common.close")}
          data-testid="title-helper-close"
          onClick={() => {
            setGone(true);
            shareApi.closeTitleHelper().catch(() => {});
          }}
        >
          <Icon name="x" size={14} />
        </button>
      </div>
      {open && (
        <Modal title={t("th.title")} onClose={() => (setOpen(false), onChanged())} wide>
          <SetupDownloads onReady={onChanged} />
        </Modal>
      )}
    </>
  );
}

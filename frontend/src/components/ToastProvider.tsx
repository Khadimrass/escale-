import { type ReactNode, useCallback, useEffect, useState } from "react";
import { type Toast, ToastContext } from "../lib/toastContext";
import { DrawnCheck } from "./ActionButton";
import { Icon } from "./Icon";
import { t } from "../lib/langue";

/** Petit message en haut de l'écran : confirme une action, avec « Annuler » quand c'est possible. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<(Toast & { id: number }) | null>(null);
  const show = useCallback((next: Toast) => setToast({ ...next, id: Date.now() }), []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), toast.undo ? 7000 : 3500);
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <ToastContext value={show}>
      {children}
      <div role="status" className="no-print pointer-events-none fixed inset-x-4 top-4 z-50 flex justify-center">
        {toast && (
          <div key={toast.id} className="toast pointer-events-auto flex min-h-12 max-w-[440px] items-center gap-3.25 rounded-2xl bg-ink py-1.25 pr-2 pl-5.25 text-[15px] font-semibold text-white shadow-xl">
            <span className={`toast-icon flex size-7 flex-none items-center justify-center rounded-full ${toast.tone === "error" ? "bg-[#f2c14e] text-ink" : "bg-mint text-petrol"}`}>
              {toast.tone === "error" ? <Icon name="alert" size={16} stroke={2.4} /> : <DrawnCheck size={16} />}
            </span>
            <span className="min-w-0 py-2 pr-2">{toast.text}</span>
            {toast.undo && (
              <button
                type="button"
                className="act min-h-11 flex-none rounded-xl px-3.25 font-semibold text-mint hover:bg-white/10"
                onClick={() => {
                  toast.undo?.();
                  setToast(null);
                }}
              >
                {t("Annuler", "Undo")}
              </button>
            )}
          </div>
        )}
      </div>
    </ToastContext>
  );
}

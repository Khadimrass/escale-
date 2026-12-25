import { createContext, useContext } from "react";

export type Toast = { text: string; tone?: "ok" | "error"; undo?: () => void };

export const ToastContext = createContext<(t: Toast) => void>(() => {});

/** const toast = useToast(); toast({ text: "Profil enregistré" }) */
export const useToast = () => useContext(ToastContext);

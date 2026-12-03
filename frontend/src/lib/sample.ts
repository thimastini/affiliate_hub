import { useState } from "react";
import { useSettings } from "../api/hooks";

const KEY = "sampleData";

/** "Mostrar dados de exemplo" (Ajustes → Publicação): sample commissions in Resultados and Publicados. Only for an
 *  account without Shopee keys: once it has keys, sample data never shows. */
export function useSampleData(): [boolean, (on: boolean) => void] {
  const { data } = useSettings();
  const [on, setOn] = useState(() => localStorage.getItem(KEY) === "1");
  const set = (next: boolean) => {
    localStorage.setItem(KEY, next ? "1" : "0");
    setOn(next);
  };
  return [data?.connectors.shopee === "fixture" && on, set];
}

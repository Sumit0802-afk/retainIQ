import type { ImportChoices, ImportKind, ImportOverview, ImportPreview, ImportResult, TrainingState } from "@/types";
import { request } from "./client";

/** Sample mode has no company to import into, so its page never calls these. */
const noSample = (): never => {
  throw new Error("Importing needs the API. Set NEXT_PUBLIC_DATA_SOURCE to api.");
};

function toForm(file: File, { mapping, plans, dateOrder }: ImportChoices) {
  const form = new FormData();
  form.append("file", file);
  if (mapping) form.append("mapping", JSON.stringify(mapping));
  if (plans) form.append("plans", JSON.stringify(plans));
  if (dateOrder) form.append("date_order", dateOrder);
  return form;
}

export const getImportOverview = () => request<ImportOverview>({ path: "/imports", mock: noSample });

/** Checks a file. Nothing is saved. */
export const previewImport = (kind: ImportKind, file: File, choices: ImportChoices) =>
  request<ImportPreview>({ path: `/imports/${kind}/preview`, method: "POST", body: toForm(file, choices), mock: noSample });

export const saveImport = (kind: ImportKind, file: File, choices: ImportChoices) =>
  request<ImportResult>({ path: `/imports/${kind}`, method: "POST", body: toForm(file, choices), mock: noSample });

export const deleteImportedData = () => request<void>({ path: "/imports", method: "DELETE", mock: noSample });

export const trainModels = () => request<TrainingState>({ path: "/models/train", method: "POST", mock: noSample });

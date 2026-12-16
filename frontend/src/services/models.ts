import type { ModelInfo } from "@/types";
import { models } from "@/mocks/models";
import { request } from "./client";

export const getModels = () => request<ModelInfo[]>({ path: "/models", mock: () => models });

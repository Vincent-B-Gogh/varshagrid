import { env } from "../config/env";
import {
  MonsoonApiError,
  createMonsoonClient,
  type MonsoonRequestOptions,
} from "./monsoonClient";
import type {
  MonsoonEventDetail,
  MonsoonFootprintCollection,
  MonsoonTimelineItem,
} from "../types/domain";

const defaultClient = createMonsoonClient({ baseUrl: env.apiBaseUrl });

export { MonsoonApiError };
export type { MonsoonRequestOptions };

export function fetchMonsoonTimeline(
  options?: MonsoonRequestOptions
): Promise<MonsoonTimelineItem[]> {
  return defaultClient.fetchMonsoonTimeline(options);
}

export function fetchMonsoonEventDetail(
  referenceCode: string,
  options?: MonsoonRequestOptions
): Promise<MonsoonEventDetail> {
  return defaultClient.fetchMonsoonEventDetail(referenceCode, options);
}

export function fetchMonsoonEventFootprints(
  referenceCode: string,
  options?: MonsoonRequestOptions
): Promise<MonsoonFootprintCollection> {
  return defaultClient.fetchMonsoonEventFootprints(referenceCode, options);
}

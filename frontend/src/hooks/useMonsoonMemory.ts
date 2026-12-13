import { useCallback, useEffect, useRef, useState } from "react";
import {
  MonsoonApiError,
  fetchMonsoonEventDetail,
  fetchMonsoonEventFootprints,
  fetchMonsoonTimeline,
} from "../services/monsoonService";
import type {
  MonsoonEventDetail,
  MonsoonFootprintCollection,
  MonsoonTimelineItem,
} from "../types/domain";
import { isSelectionResultCurrent } from "../utils/monsoonFormat";

export { isSelectionResultCurrent };

export function useMonsoonMemory() {
  const [timelineItems, setTimelineItems] = useState<MonsoonTimelineItem[]>([]);
  const [timelineLoading, setTimelineLoading] = useState<boolean>(true);
  const [timelineError, setTimelineError] = useState<string | null>(null);

  const [selectedEventRef, setSelectedEventRef] = useState<string | null>(null);
  const [eventDetail, setEventDetail] = useState<MonsoonEventDetail | null>(null);
  const [eventDetailLoading, setEventDetailLoading] = useState<boolean>(false);
  const [eventDetailError, setEventDetailError] = useState<string | null>(null);

  const [eventFootprints, setEventFootprints] =
    useState<MonsoonFootprintCollection | null>(null);
  const [footprintsLoading, setFootprintsLoading] = useState<boolean>(false);
  const [footprintsError, setFootprintsError] = useState<string | null>(null);

  const timelineAbortRef = useRef<AbortController | null>(null);
  const selectionAbortRef = useRef<AbortController | null>(null);
  const selectionSeqRef = useRef<number>(0);

  const loadTimeline = useCallback(async () => {
    timelineAbortRef.current?.abort();
    const controller = new AbortController();
    timelineAbortRef.current = controller;

    setTimelineLoading(true);
    setTimelineError(null);

    try {
      const items = await fetchMonsoonTimeline({ signal: controller.signal });
      if (controller.signal.aborted) return;
      setTimelineItems(items);
    } catch (err) {
      if (
        controller.signal.aborted ||
        (err instanceof MonsoonApiError && err.isAbort)
      ) {
        return;
      }
      setTimelineError(
        err instanceof Error
          ? err.message
          : "Unable to load Monsoon Memory timeline."
      );
    } finally {
      if (!controller.signal.aborted) {
        setTimelineLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadTimeline();
    return () => {
      timelineAbortRef.current?.abort();
      selectionAbortRef.current?.abort();
    };
  }, [loadTimeline]);

  const loadSelectedEvent = useCallback(async (referenceCode: string) => {
    selectionAbortRef.current?.abort();
    const controller = new AbortController();
    selectionAbortRef.current = controller;

    const requestSeq = ++selectionSeqRef.current;

    setSelectedEventRef(referenceCode);
    setEventDetail(null);
    setEventDetailError(null);
    setEventDetailLoading(true);

    setEventFootprints(null);
    setFootprintsError(null);
    setFootprintsLoading(true);

    const detailPromise = fetchMonsoonEventDetail(referenceCode, {
      signal: controller.signal,
    }).then(
      (detail) => {
        if (
          !isSelectionResultCurrent(
            selectionSeqRef.current,
            requestSeq,
            controller.signal.aborted
          )
        ) {
          return;
        }
        setEventDetail(detail);
        setEventDetailLoading(false);
      },
      (err) => {
        if (
          !isSelectionResultCurrent(
            selectionSeqRef.current,
            requestSeq,
            controller.signal.aborted
          ) ||
          (err instanceof MonsoonApiError && err.isAbort)
        ) {
          return;
        }
        setEventDetailError(
          err instanceof Error
            ? err.message
            : "Unable to load historical event record."
        );
        setEventDetailLoading(false);
      }
    );

    const footprintsPromise = fetchMonsoonEventFootprints(referenceCode, {
      signal: controller.signal,
    }).then(
      (collection) => {
        if (
          !isSelectionResultCurrent(
            selectionSeqRef.current,
            requestSeq,
            controller.signal.aborted
          )
        ) {
          return;
        }
        setEventFootprints(collection);
        setFootprintsLoading(false);
      },
      (err) => {
        if (
          !isSelectionResultCurrent(
            selectionSeqRef.current,
            requestSeq,
            controller.signal.aborted
          ) ||
          (err instanceof MonsoonApiError && err.isAbort)
        ) {
          return;
        }
        setFootprintsError(
          err instanceof Error
            ? err.message
            : "Unable to load historical flood footprints."
        );
        setFootprintsLoading(false);
      }
    );

    await Promise.all([detailPromise, footprintsPromise]);
  }, []);

  const selectEvent = useCallback(
    (referenceCode: string | null) => {
      if (!referenceCode) {
        selectionAbortRef.current?.abort();
        selectionSeqRef.current += 1;
        setSelectedEventRef(null);
        setEventDetail(null);
        setEventDetailError(null);
        setEventDetailLoading(false);
        setEventFootprints(null);
        setFootprintsError(null);
        setFootprintsLoading(false);
        return;
      }
      void loadSelectedEvent(referenceCode);
    },
    [loadSelectedEvent]
  );

  const retrySelectedEvent = useCallback(() => {
    if (selectedEventRef) {
      void loadSelectedEvent(selectedEventRef);
    }
  }, [loadSelectedEvent, selectedEventRef]);

  return {
    timelineItems,
    timelineLoading,
    timelineError,
    retryTimeline: loadTimeline,
    selectedEventRef,
    eventDetail,
    eventDetailLoading,
    eventDetailError,
    eventFootprints,
    footprintsLoading,
    footprintsError,
    selectEvent,
    retrySelectedEvent,
  };
}

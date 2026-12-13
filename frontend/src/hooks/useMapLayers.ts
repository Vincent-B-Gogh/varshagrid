import { useCallback, useState } from "react";
import { INITIAL_LAYER_CONFIG } from "../config/mapConfig";
import type { HazardFilter, SourceAvailability } from "../types/domain";
import type { LayerId, MapLayerConfig } from "../types/map";

export function useMapLayers() {
  const [layers, setLayers] = useState<MapLayerConfig[]>(INITIAL_LAYER_CONFIG);
  const [hazardFilter, setHazardFilter] = useState<HazardFilter>("all");

  const toggleLayer = useCallback((id: LayerId) => {
    setLayers((prev) =>
      prev.map((layer) =>
        layer.id === id ? { ...layer, visible: !layer.visible } : layer
      )
    );
  }, []);

  const setLayerOpacity = useCallback((id: LayerId, opacity: number) => {
    setLayers((prev) =>
      prev.map((layer) => (layer.id === id ? { ...layer, opacity } : layer))
    );
  }, []);

  const updateLayerStatus = useCallback(
    (id: LayerId, availability: SourceAvailability, statusReason: string) => {
      setLayers((prev) =>
        prev.map((layer) =>
          layer.id === id ? { ...layer, availability, statusReason } : layer
        )
      );
    },
    []
  );

  const isLayerEffectiveVisible = useCallback(
    (layer: MapLayerConfig): boolean => {
      if (!layer.visible) return false;
      if (layer.hazardType && hazardFilter !== "all") {
        return layer.hazardType === hazardFilter;
      }
      return true;
    },
    [hazardFilter]
  );

  return {
    layers,
    hazardFilter,
    setHazardFilter,
    toggleLayer,
    setLayerOpacity,
    updateLayerStatus,
    isLayerEffectiveVisible,
  };
}

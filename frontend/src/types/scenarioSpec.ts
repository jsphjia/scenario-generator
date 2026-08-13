// Hand-written TS types mirroring the backend's viewer scene JSON shape
// (see backend/app/generators/viewer_json.py). Kept intentionally narrow --
// this is only what the Phase 3 viewer needs, not the full ScenarioSpec.

export type CatalogType = "car" | "truck" | "motorcycle" | "pedestrian" | "cyclist";

export interface LaneCenterline {
  road_id: number;
  lane_id: number;
  centerline: [number, number, number][];
  width: number;
}

export interface ViewerRoad {
  lanes: LaneCenterline[];
}

export interface BoundingBox {
  width: number;
  length: number;
  height: number;
}

export interface ViewerEntity {
  id: string;
  catalog_type: CatalogType;
  bbox: BoundingBox;
  color: string | null;
}

export interface EntityPose {
  entity_id: string;
  x: number;
  y: number;
  z: number;
  heading_rad: number;
}

export interface ViewerFrame {
  t: number;
  poses: EntityPose[];
}

export interface ViewerScene {
  road: ViewerRoad;
  entities: ViewerEntity[];
  frames: ViewerFrame[];
}

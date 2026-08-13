import type { CatalogType, ViewerEntity } from "../../types/scenarioSpec";
import { worldToThree } from "./coords";

const DEFAULT_COLORS: Record<CatalogType, string> = {
  car: "#b0b0b0",
  truck: "#c0392b",
  motorcycle: "#8e44ad",
  pedestrian: "#f1c40f",
  cyclist: "#27ae60",
};

const EGO_COLOR = "#2980b9";

function colorFor(entity: ViewerEntity): string {
  if (entity.color) {
    return entity.color;
  }
  if (entity.id === "ego") {
    return EGO_COLOR;
  }
  return DEFAULT_COLORS[entity.catalog_type];
}

interface EntityActorProps {
  entity: ViewerEntity;
  x: number;
  y: number;
  z: number;
  headingRad: number;
}

// Renders one entity as a box sized to its bbox, at the given (interpolated,
// backend-world) pose. `bbox.length` runs along the entity's local +X axis,
// so after mapping into Three.js scene coordinates (see coords.ts) a plain
// `rotation.y = headingRad` points the box the right way -- no extra sign
// flip needed, since the mapping z=-worldY was chosen specifically to make
// this true (see coords.ts for the derivation).
export function EntityActor({ entity, x, y, z, headingRad }: EntityActorProps) {
  const [tx, ty, tz] = worldToThree(x, y, z);
  const { width, length, height } = entity.bbox;

  return (
    <mesh position={[tx, ty + height / 2, tz]} rotation={[0, headingRad, 0]} castShadow>
      <boxGeometry args={[length, height, width]} />
      <meshStandardMaterial color={colorFor(entity)} />
    </mesh>
  );
}

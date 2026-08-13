// Shared backend-world -> Three.js-scene coordinate mapping. The backend's
// road_geometry/timeline_sim produce a flat (x, y) top-down layout with
// z always 0 and heading measured as a standard atan2-style angle from the
// +x axis. Three.js's ground plane is XZ (Y is up), so we map:
//   three.x = world.x
//   three.y = world.z (elevation, always 0 for this phase)
//   three.z = -world.y
// This mapping is used consistently by RoadMesh and EntityActor so roads
// and entities line up, and it makes `rotation.y = heading_rad` (with an
// entity's local forward axis = +X) point the right way -- see
// EntityActor.tsx for the rotation derivation.
export function worldToThree(x: number, y: number, z = 0): [number, number, number] {
  return [x, z, -y];
}

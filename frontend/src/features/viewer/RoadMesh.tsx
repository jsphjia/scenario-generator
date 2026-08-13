import { useMemo } from "react";
import * as THREE from "three";
import type { LaneCenterline } from "../../types/scenarioSpec";
import { worldToThree } from "./coords";

// Builds a flat width-wide ribbon strip along a lane's centerline: for each
// point, offset left/right by half the lane width along the local
// perpendicular (in the XZ ground plane), then triangulate the resulting
// strip.
function buildLaneRibbonGeometry(lane: LaneCenterline): THREE.BufferGeometry {
  const points = lane.centerline.map(([x, y, z]) => worldToThree(x, y, z));
  const halfWidth = lane.width / 2;

  const positions: number[] = [];
  const n = points.length;

  for (let i = 0; i < n; i++) {
    const [x, y, z] = points[i];
    const [px, , pz] =
      i < n - 1
        ? points[i + 1]
        : points[i - 1 >= 0 ? i - 1 : i];
    const [bx, , bz] = i < n - 1 ? points[i] : points[i - 1 >= 0 ? i - 1 : i];

    let tx = px - bx;
    let tz = pz - bz;
    const len = Math.hypot(tx, tz) || 1;
    tx /= len;
    tz /= len;

    // Perpendicular to tangent (tx, tz) in the XZ plane.
    const nx = -tz;
    const nz = tx;

    positions.push(x + nx * halfWidth, y, z + nz * halfWidth);
    positions.push(x - nx * halfWidth, y, z - nz * halfWidth);
  }

  const indices: number[] = [];
  for (let i = 0; i < n - 1; i++) {
    const left0 = i * 2;
    const right0 = i * 2 + 1;
    const left1 = (i + 1) * 2;
    const right1 = (i + 1) * 2 + 1;
    indices.push(left0, right0, left1);
    indices.push(right0, right1, left1);
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

interface RoadMeshProps {
  lanes: LaneCenterline[];
}

export function RoadMesh({ lanes }: RoadMeshProps) {
  const geometries = useMemo(() => lanes.map(buildLaneRibbonGeometry), [lanes]);

  return (
    <group>
      {/* Ground plane for visual context beneath the road. */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.05, 0]} receiveShadow>
        <planeGeometry args={[4000, 4000]} />
        <meshStandardMaterial color="#3a3f33" />
      </mesh>

      {geometries.map((geometry, i) => (
        <mesh key={`${lanes[i].road_id}-${lanes[i].lane_id}`} geometry={geometry} receiveShadow>
          <meshStandardMaterial color="#4a4a4a" side={THREE.DoubleSide} />
        </mesh>
      ))}
    </group>
  );
}

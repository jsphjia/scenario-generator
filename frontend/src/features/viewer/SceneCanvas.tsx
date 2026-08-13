import { Canvas } from "@react-three/fiber";
import { OrbitControls, PerspectiveCamera } from "@react-three/drei";
import { useMemo } from "react";
import type { ViewerScene } from "../../types/scenarioSpec";
import { RoadMesh } from "./RoadMesh";
import { EntityActor } from "./EntityActor";
import { interpolatePoses } from "./interpolate";
import { worldToThree } from "./coords";

interface SceneCanvasProps {
  scene: ViewerScene;
  currentTime: number;
}

const DIRECTIONAL_LIGHT_POSITION: [number, number, number] = [80, 120, 40];
const FALLBACK_EXTENT = 60;

// Fit the camera to the road's full extent instead of a fixed position --
// generated roads vary widely in length (a 500m highway vs. a tight
// intersection), and a fixed camera only frames a small fraction of longer
// roads. Only depends on `scene` (not `currentTime`), so this stays stable
// across playback re-renders -- see the note in the git history about
// React's "Maximum update depth exceeded" from unstable array literals.
function useFramingCamera(scene: ViewerScene) {
  return useMemo(() => {
    let minX = Infinity;
    let maxX = -Infinity;
    let minZ = Infinity;
    let maxZ = -Infinity;
    for (const lane of scene.road.lanes) {
      for (const [x, y] of lane.centerline) {
        const [tx, , tz] = worldToThree(x, y);
        if (tx < minX) minX = tx;
        if (tx > maxX) maxX = tx;
        if (tz < minZ) minZ = tz;
        if (tz > maxZ) maxZ = tz;
      }
    }
    if (!Number.isFinite(minX)) {
      minX = -FALLBACK_EXTENT;
      maxX = FALLBACK_EXTENT;
      minZ = -FALLBACK_EXTENT;
      maxZ = FALLBACK_EXTENT;
    }

    const centerX = (minX + maxX) / 2;
    const centerZ = (minZ + maxZ) / 2;
    const extent = Math.max(maxX - minX, maxZ - minZ, FALLBACK_EXTENT);

    const orbitTarget: [number, number, number] = [centerX, 0, centerZ];
    const cameraPosition: [number, number, number] = [
      centerX,
      extent * 0.6,
      centerZ + extent * 0.75,
    ];
    return { orbitTarget, cameraPosition };
  }, [scene]);
}

export function SceneCanvas({ scene, currentTime }: SceneCanvasProps) {
  const poses = useMemo(
    () => interpolatePoses(scene.frames, currentTime),
    [scene.frames, currentTime]
  );
  const { cameraPosition, orbitTarget } = useFramingCamera(scene);

  return (
    <div style={{ width: "100%", height: "560px" }}>
      <Canvas shadows>
        <PerspectiveCamera makeDefault position={cameraPosition} fov={50} />
        <OrbitControls target={orbitTarget} />

        <ambientLight intensity={0.6} />
        <directionalLight
          position={DIRECTIONAL_LIGHT_POSITION}
          intensity={1.0}
          castShadow
          shadow-mapSize-width={1024}
          shadow-mapSize-height={1024}
        />

        <RoadMesh lanes={scene.road.lanes} />

        {scene.entities.map((entity) => {
          const pose = poses[entity.id];
          if (!pose) {
            return null;
          }
          return (
            <EntityActor
              key={entity.id}
              entity={entity}
              x={pose.x}
              y={pose.y}
              z={pose.z}
              headingRad={pose.heading_rad}
            />
          );
        })}
      </Canvas>
    </div>
  );
}

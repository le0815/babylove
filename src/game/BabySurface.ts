import {
  Mesh,
  MeshBasicMaterial,
  Raycaster,
  SphereGeometry,
  Vector2,
  Vector3,
  Object3D,
} from 'three';
import { babySurface } from '../config/hygiene';
import { tripoRig } from '../config/rigTripo';
import { bathRegion, type BathRegion } from '../core/bathCoverage';
import { StageSpace, type Point } from './StageSpace';

export function addCareColliders(
  root: Object3D,
  colliders: ReadonlyMap<string, Mesh>,
) {
  const care = new Map(colliders);
  const geometry = new SphereGeometry(1, 8, 6);
  function attach(
    name: string,
    role: string,
    definition: { radius: number; offset: readonly [number, number, number] },
    end?: string,
  ) {
    const bone = root.getObjectByName(tripoRig[role]);
    if (!bone) return;
    const center = bone.getWorldPosition(new Vector3());
    if (end) {
      const joint = root.getObjectByName(tripoRig[end]);
      if (joint) center.lerp(joint.getWorldPosition(new Vector3()), 0.5);
    }
    center.add(new Vector3(...definition.offset));
    const mesh = new Mesh(geometry, new MeshBasicMaterial());
    mesh.name = name;
    mesh.position.copy(bone.worldToLocal(center));
    mesh.scale.setScalar(definition.radius);
    mesh.visible = false;
    bone.add(mesh);
    care.set(name, mesh);
  }
  attach('hit_face', 'head', babySurface.face);
  for (const side of ['L', 'R']) {
    attach(
      'hit_arm_' + side,
      'forearm_' + side,
      babySurface.arm,
      'hand_' + side,
    );
    attach('hit_leg_' + side, 'thigh_' + side, babySurface.leg, 'shin_' + side);
  }
  babySurface.dirt.forEach(({ collider, offset }, index) => {
    const proxy = colliders.get(collider);
    if (!proxy?.parent) return;
    const spot = new Object3D();
    spot.name = 'dirt_' + index;
    spot.position.copy(
      proxy.parent.worldToLocal(
        proxy.getWorldPosition(new Vector3()).add(new Vector3(...offset)),
      ),
    );
    proxy.parent.add(spot);
  });
  return care;
}

export type SurfaceHit = { region: BathRegion; bone: Object3D; point: Vector3 };

export class BabySurface {
  private readonly ray = new Raycaster();
  private readonly ndc = new Vector2();
  private readonly projected = new Vector3();
  private readonly targets: Mesh[];
  private readonly rig: Object3D[];

  constructor(
    root: Object3D,
    readonly colliders: ReadonlyMap<string, Mesh>,
    private readonly space: StageSpace,
  ) {
    this.targets = [...colliders.values()];
    this.rig = Object.values(tripoRig)
      .filter((role) => !/Index|Mid|Ring|Pinky|Thumb/.test(role))
      .flatMap((role) => root.getObjectByName(role) ?? []);
  }

  hit(point: Point): SurfaceHit | null {
    const { camera } = this.space;
    camera.updateWorldMatrix(true, false);
    const ndc = this.space.toNdc(point, 0, this.projected);
    this.ray.setFromCamera(this.ndc.set(ndc.x, ndc.y), camera);
    // Proxies follow the current pose, including between render frames.
    for (const target of this.targets) target.updateWorldMatrix(true, false);
    let best: ReturnType<Raycaster['intersectObjects']>[number] | undefined;
    let bestRegion: BathRegion | null = null;
    let distance = Infinity;
    for (const hit of this.ray.intersectObjects(this.targets, false)) {
      const region = bathRegion(hit.object.name);
      if (!region) continue;
      const center = hit.object
        .getWorldPosition(this.projected)
        .project(camera);
      const at = this.space.fromNdc(center);
      const d = Math.hypot(at.x - point.x, at.y - point.y);
      if (d >= distance) continue;
      best = hit;
      bestRegion = region;
      distance = d;
    }
    if (!best || !bestRegion || !best.object.parent) return null;
    const surface = best.point.addScaledVector(
      this.ray.ray.direction,
      babySurface.surfaceOffset,
    );
    let bone = best.object.parent;
    let nearest = Infinity;
    for (const joint of this.rig) {
      const d = joint
        .getWorldPosition(this.projected)
        .distanceToSquared(surface);
      if (d >= nearest) continue;
      nearest = d;
      bone = joint;
    }
    return { region: bestRegion, point: surface, bone };
  }
}

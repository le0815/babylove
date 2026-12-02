import {
  Bone,
  CylinderGeometry,
  MathUtils,
  Mesh,
  MeshStandardMaterial,
  Quaternion,
  Vector3,
} from 'three';
import { CHARACTER } from '../../config/character';
import { digits } from '../../config/rigTripo';

const cfg = CHARACTER.tripo;
const point = (b: Bone) => b.getWorldPosition(new Vector3());
const direction = (a: Bone, b: Bone) => point(b).sub(point(a)).normalize();
const rad = MathUtils.degToRad;
function turn(b: Bone, axis: Vector3, degrees: number) {
  const local = axis
    .clone()
    .applyQuaternion(b.getWorldQuaternion(new Quaternion()).invert());
  b.rotateOnAxis(local.normalize(), rad(degrees));
}
function aim(b: Bone, child: Bone, target: Vector3) {
  const inv = b.getWorldQuaternion(new Quaternion()).invert();
  b.quaternion.multiply(
    new Quaternion().setFromUnitVectors(
      direction(b, child).applyQuaternion(inv),
      target.clone().normalize().applyQuaternion(inv),
    ),
  );
}

// Bake local rotations once, in the exported rig's anatomical frame. Interpolation
// then remains independent of bone roll and never accumulates frame to frame.
export function prepareTripoPose(get: (role: string) => Bone) {
  const hands = (['L', 'R'] as const).map((side) => {
    const sign = side === 'L' ? 1 : -1;
    const bone = (role: string) => get(role + '_' + side);
    const axis = new Vector3(1, 0, 0);
    turn(bone('thigh'), axis, cfg.hip);
    turn(bone('shin'), axis, cfg.knee);
    turn(bone('foot'), axis, cfg.ankle);
    const arm = bone('upperarm'),
      fore = bone('forearm'),
      hand = bone('hand');
    const mid = bone('finger_middle1');
    aim(arm, fore, new Vector3(0.35 * sign, -0.82, 0.45));
    const target = point(get('waist'))
      .lerp(point(get('spine')), 0.5)
      .add(new Vector3(0.018 * sign, 0.015, 0.085));
    const reach = target.sub(point(fore));
    aim(fore, hand, reach);
    aim(hand, mid, reach);
    const across = direction(bone('finger_index1'), bone('finger_pinky1'));
    const normal = direction(mid, bone('finger_middle2'))
      .cross(across)
      .normalize();
    if (normal.dot(direction(bone('finger_thumb1'), bone('finger_thumb3'))) < 0)
      normal.negate();
    const prop = new Mesh(
      new CylinderGeometry(cfg.radius, cfg.radius, cfg.length, 16),
      new MeshStandardMaterial({ color: 0xedb99d }),
    );
    prop.name = 'player_finger_' + side;
    const center = point(mid).addScaledVector(normal, cfg.radius);
    prop.position.copy(hand.worldToLocal(center));
    prop.quaternion.setFromUnitVectors(
      new Vector3(0, 1, 0),
      across
        .clone()
        .applyQuaternion(hand.getWorldQuaternion(new Quaternion()).invert()),
    );
    prop.scale.divide(hand.getWorldScale(new Vector3()));
    hand.add(prop);
    prop.visible = false;
    const curls = [];
    for (const digit of digits) {
      const thumb = digit === 'thumb';
      const first = bone('finger_' + digit + '1');
      const second = bone('finger_' + digit + '2');
      const curlAxis = direction(first, second)
        .cross(thumb ? direction(first, mid) : normal)
        .normalize();
      for (const j of [1, 2, 3]) {
        const joint = bone('finger_' + digit + j);
        const open = joint.quaternion.clone();
        turn(joint, curlAxis, (thumb ? cfg.thumb : cfg.curl)[j - 1]);
        curls.push({ joint, open, closed: joint.quaternion.clone() });
      }
    }
    for (const { joint, open } of curls) joint.quaternion.copy(open);
    const arms = [arm, fore].map((joint) => ({
      joint,
      rest: joint.quaternion.clone(),
      raised: new Quaternion(),
    }));
    const angle = rad(cfg.wave);
    aim(arm, fore, new Vector3(sign * Math.sin(angle), Math.cos(angle), 0.15));
    aim(fore, hand, new Vector3(sign * Math.sin(angle), Math.cos(angle), 0.25));
    const swayAxis = new Vector3(0, 0, sign).applyQuaternion(
      arm.getWorldQuaternion(new Quaternion()).invert(),
    );
    for (const part of arms) {
      part.raised.copy(part.joint.quaternion);
      part.joint.quaternion.copy(part.rest);
    }
    return { arms, curls, prop, side, swayAxis, arm };
  });
  return (wave: number, grip: number, side?: string, sway = 0) => {
    for (const hand of hands) {
      for (const { joint, rest, raised } of hand.arms)
        joint.quaternion.slerpQuaternions(rest, raised, wave);
      if (wave)
        hand.arm.rotateOnAxis(hand.swayAxis, rad(cfg.waveSwing) * wave * sway);
      const amount = !side || hand.side === side ? grip : 0;
      for (const { joint, open, closed } of hand.curls)
        joint.quaternion.slerpQuaternions(open, closed, amount);
      hand.prop.visible = amount > 0;
    }
  };
}

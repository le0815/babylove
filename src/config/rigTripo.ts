// Logical roles used by the controller. Tripo has no separate neck joint.
export const tripoRig: Record<string, string> = {
  hips: 'Pelvis',
  waist: 'Waist',
  spine: 'Spine01',
  chest: 'Spine02',
  head: 'Head',
};
const digitNames = {
  index: 'Index',
  middle: 'Mid',
  ring: 'Ring',
  pinky: 'Pinky',
  thumb: 'Thumb',
};
export const digits = Object.keys(digitNames);
for (const side of ['L', 'R']) {
  for (const [role, name] of Object.entries({
    shoulder: 'Clavicle',
    upperarm: 'Upperarm',
    forearm: 'Forearm',
    hand: 'Hand',
    thigh: 'Thigh',
    shin: 'Calf',
    foot: 'Foot',
    toe: 'ToeBase',
  }))
    tripoRig[role + '_' + side] = side + '_' + name;
  for (const [digit, name] of Object.entries(digitNames)) {
    for (const joint of [1, 2, 3])
      tripoRig[`finger_${digit}${joint}_${side}`] = side + '_' + name + joint;
  }
}

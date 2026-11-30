import {
  DirectionalLight,
  HemisphereLight,
  Mesh,
  MeshLambertMaterial,
  PlaneGeometry,
  Scene,
  SphereGeometry,
} from 'three';
import { RENDER } from '../config/render';

export function createPlaceholderScene(): Scene {
  const { floor, shape, hemisphere, directional } = RENDER.placeholder;
  const scene = new Scene();
  const floorMesh = new Mesh(
    new PlaneGeometry(floor.size, floor.size),
    new MeshLambertMaterial({ color: floor.color }),
  );
  floorMesh.rotation.x = floor.rotationX;

  const roundedShape = new Mesh(
    new SphereGeometry(shape.radius, shape.segments, shape.rings),
    new MeshLambertMaterial({ color: shape.color }),
  );
  roundedShape.name = shape.name;
  roundedShape.position.y = shape.height;

  const sky = new HemisphereLight(
    hemisphere.skyColor,
    hemisphere.groundColor,
    hemisphere.intensity,
  );
  const key = new DirectionalLight(directional.color, directional.intensity);
  key.position.set(...directional.position);

  scene.add(floorMesh, roundedShape, sky, key);
  return scene;
}

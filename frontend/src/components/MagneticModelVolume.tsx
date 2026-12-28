import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { color } from "../science";

export type MagneticVolumeCell = {
  index: number;
  x0: number; y0: number; z0: number;
  wx: number; wy: number; wz: number;
  chi: number;
};

/** Render the exported active cells at their physical dimensions in an ENU frame. */
export function MagneticModelVolume({ cells, range, angle, es, resolution = false, sensitivity = false }: {
  cells: MagneticVolumeCell[];
  range: [number, number];
  angle: number;
  es: boolean;
  resolution?: boolean;
  sensitivity?: boolean;
}) {
  const host = useRef<HTMLDivElement>(null);
  const pose = useRef<{ camera: THREE.PerspectiveCamera; controls: OrbitControls; angle: number; render: () => void } | null>(null);
  const latestAngle = useRef(angle);
  latestAngle.current = angle;
  const [error, setError] = useState("");

  useEffect(() => {
    const element = host.current;
    if (!element || !cells.length) return;
    let renderer: THREE.WebGLRenderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" }); }
    catch { setError(es ? "WebGL no está disponible; use el corte XY y la tabla de celdas." : "WebGL is unavailable; use the XY slice and cell table."); return; }
    setError("");
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.setClearColor(0x000000, 0);
    element.replaceChildren(renderer.domElement);
    renderer.domElement.setAttribute("role", "img");
    renderer.domElement.setAttribute("aria-label", sensitivity ? (es ? "Volumen de sensibilidad" : "Sensitivity volume") : resolution ? (es ? "Volumen de respuesta local" : "Local resolution response volume") : (es ? "Volumen 3D orbitable de susceptibilidad magnética" : "Orbitable 3D magnetic susceptibility volume"));
    renderer.domElement.tabIndex = 0;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, 1, 0.001, 100);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = false;
    controls.listenToKeyEvents(renderer.domElement);
    controls.minDistance = 0.12;
    controls.maxDistance = 20;

    const lower = ["x0", "z0", "y0"].map(axis => Math.min(...cells.map(cell => axis === "x0" ? cell.x0 : axis === "z0" ? -cell.y0 - cell.wy : cell.z0)));
    const upper = ["x0", "z0", "y0"].map(axis => Math.max(...cells.map(cell => axis === "x0" ? cell.x0 + cell.wx : axis === "z0" ? -cell.y0 : cell.z0 + cell.wz)));
    const spans = upper.map((value, axis) => value - lower[axis]);
    const physicalScale = Math.max(...spans, 1e-9);
    const centre = lower.map((value, axis) => (value + upper[axis]) / 2);

    const positions: number[] = [], colors: number[] = [], triangles: number[] = [], edgePositions: number[] = [];
    const corners = [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]];
    const faces = [[0, 1, 2, 0, 2, 3], [4, 6, 5, 4, 7, 6], [0, 4, 5, 0, 5, 1], [1, 5, 6, 1, 6, 2], [2, 6, 7, 2, 7, 3], [3, 7, 4, 3, 4, 0]];
    const cellEdges = [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]];
    cells.forEach((cell, index) => {
      // Three.js uses Y-up: map geophysical ENU (E,N,U) to (E,U,-N).
      const centreCell = [(cell.x0 + cell.wx / 2 - centre[0]) / physicalScale,
        (cell.z0 + cell.wz / 2 - centre[2]) / physicalScale,
        -(cell.y0 + cell.wy / 2 + centre[1]) / physicalScale];
      const half = [cell.wx / (2 * physicalScale), cell.wz / (2 * physicalScale), cell.wy / (2 * physicalScale)];
      const base = index * 8;
      const mappedColor = new THREE.Color(color(cell.chi, range, "earth"));
      for (const [dx, dy, dz] of corners) {
        positions.push(centreCell[0] + dx * half[0], centreCell[1] + dy * half[1], centreCell[2] + dz * half[2]);
        colors.push(mappedColor.r, mappedColor.g, mappedColor.b);
      }
      faces.flat().forEach(vertex => triangles.push(base + vertex));
      for (const [a, b] of cellEdges) {
        const av = base + a, bv = base + b;
        edgePositions.push(positions[av * 3], positions[av * 3 + 1], positions[av * 3 + 2], positions[bv * 3], positions[bv * 3 + 1], positions[bv * 3 + 2]);
      }
    });
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    geometry.setIndex(triangles);
    const material = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.88, depthWrite: false, side: THREE.DoubleSide });
    scene.add(new THREE.Mesh(geometry, material));
    const edgeGeometry = new THREE.BufferGeometry();
    edgeGeometry.setAttribute("position", new THREE.Float32BufferAttribute(edgePositions, 3));
    const themeColors = () => {
      const tokens = getComputedStyle(element);
      return {
        border: tokens.getPropertyValue("--color-border").trim() || "#738489",
        foreground: tokens.getPropertyValue("--color-fg-subtle").trim() || "#53646a",
      };
    };
    const { border, foreground } = themeColors();
    const edgeMaterial = new THREE.LineBasicMaterial({ color: new THREE.Color(foreground), transparent: true, opacity: 0.64 });
    const edges = new THREE.LineSegments(edgeGeometry, edgeMaterial);
    scene.add(edges);

    const extent = Math.max(...spans.map(value => value / physicalScale), 0.1);
    const grid = new THREE.GridHelper(extent * 1.12, 12, new THREE.Color(border), new THREE.Color(foreground));
    grid.position.y = (lower[2] - centre[2]) / physicalScale - 0.006;
    scene.add(grid);
    const target = new THREE.Vector3(0, 0, 0);
    camera.position.set(extent * 1.65, extent * 1.15, extent * 1.75);
    controls.target.copy(target); controls.update(); camera.lookAt(target);
    const render = () => renderer.render(scene, camera);
    controls.addEventListener("change", render);
    pose.current = { camera, controls, angle: latestAngle.current, render };
    const updateTheme = () => {
      const current = themeColors();
      edgeMaterial.color.set(current.foreground);
      const gridMaterials = Array.isArray(grid.material) ? grid.material : [grid.material];
      gridMaterials[0]?.color.set(current.border);
      gridMaterials[1]?.color.set(current.foreground);
      render();
    };
    const themeObserver = new MutationObserver(updateTheme);
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const resize = new ResizeObserver(() => {
      if (!element.clientWidth || !element.clientHeight) return;
      camera.aspect = element.clientWidth / element.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(element.clientWidth, element.clientHeight, false);
      render();
    });
    resize.observe(element);
    if (element.clientWidth && element.clientHeight) {
      camera.aspect = element.clientWidth / element.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(element.clientWidth, element.clientHeight, false);
    }
    render();
    return () => {
      resize.disconnect(); themeObserver.disconnect(); controls.removeEventListener("change", render); controls.dispose();
      pose.current = null;
      geometry.dispose(); material.dispose(); edgeGeometry.dispose(); edgeMaterial.dispose();
      grid.geometry.dispose(); (grid.material as THREE.Material).dispose();
      renderer.dispose(); renderer.domElement.remove();
    };
  }, [cells, range, es, resolution, sensitivity]);

  useEffect(() => {
    const current = pose.current;
    if (!current || current.angle === angle) return;
    const delta = (angle - current.angle) * Math.PI / 180;
    const offset = current.camera.position.clone().sub(current.controls.target).applyAxisAngle(new THREE.Vector3(0, 1, 0), delta);
    current.camera.position.copy(current.controls.target).add(offset);
    current.angle = angle;
    current.controls.update(); current.render();
  }, [angle]);

  return <div ref={host} className="magnetic-model-volume" data-testid="m04-physical-3d-volume" data-angle={angle} aria-label={sensitivity ? (es ? "Volumen de sensibilidad" : "Sensitivity volume") : resolution ? (es ? "Volumen de respuesta local" : "Local resolution response volume") : (es ? "Volumen 3D de susceptibilidad" : "3D susceptibility volume")} style={{ width: "100%", height: "min(65vh, 620px)", minHeight: 380 }}>
    {error && <p role="status" className="plot-note">{error}</p>}
  </div>;
}

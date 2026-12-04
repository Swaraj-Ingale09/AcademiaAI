import { useRef, useMemo, useState, useEffect } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Sparkles, Grid } from "@react-three/drei";
import { EffectComposer, Bloom, FXAA } from "@react-three/postprocessing";
import * as THREE from "three";
import { cinematic } from "@/lib/cinematic";

/* ── Palette (Living Manuscript) ── */
const ACCENT = "#3d7bff";  // luminous azure
const SIGNAL = "#f2b33d";  // scholar gold
const HOT = "#c97b5a";     // clay
const PAPER = "#f0e9da";   // parchment sheets

/* ── Camera keyframes: wide establish → dolly in → lateral track → crane out ── */
type Key = { t: number; pos: [number, number, number]; look: [number, number, number]; fov: number };
const KEYS: Key[] = [
  { t: 0.0, pos: [0, 1.9, 7.2], look: [0, 1.4, 0], fov: 54 },
  { t: 0.35, pos: [-1.6, 1.4, 5.0], look: [0.3, 1.2, -0.5], fov: 50 },
  { t: 0.68, pos: [2.1, 2.1, 4.4], look: [-0.3, 1.8, -1.2], fov: 52 },
  { t: 1.0, pos: [0, 3.6, 7.8], look: [0, 1.3, -1.5], fov: 58 },
];

const smoothstep = (local: number) => local * local * (3 - 2 * local);

function sampleCamera(p: number) {
  const t = Math.min(Math.max(p, 0), 1);
  let a = KEYS[0], b = KEYS[KEYS.length - 1];
  for (let i = 0; i < KEYS.length - 1; i++) {
    if (t >= KEYS[i].t && t <= KEYS[i + 1].t) { a = KEYS[i]; b = KEYS[i + 1]; break; }
  }
  const span = b.t - a.t || 1;
  const e = smoothstep((t - a.t) / span);
  const lerp3 = (x: [number, number, number], y: [number, number, number]): [number, number, number] => [
    x[0] + (y[0] - x[0]) * e,
    x[1] + (y[1] - x[1]) * e,
    x[2] + (y[2] - x[2]) * e,
  ];
  return { pos: lerp3(a.pos, b.pos), look: lerp3(a.look, b.look), fov: a.fov + (b.fov - a.fov) * e };
}

function CameraRig() {
  const { camera } = useThree();
  const target = useMemo(() => ({ pos: new THREE.Vector3(), look: new THREE.Vector3() }), []);

  useFrame((state, d) => {
    const s = sampleCamera(cinematic.progress);
    target.pos.set(s.pos[0], s.pos[1], s.pos[2]);
    target.look.set(s.look[0], s.look[1], s.look[2]);

    // Pointer parallax + handheld micro-drift ("filmed, not rendered")
    const t = state.clock.elapsedTime;
    target.pos.x += cinematic.pointer.x * 0.55;
    target.pos.y += cinematic.pointer.y * 0.25;
    target.pos.x += Math.sin(t * 0.31) * 0.045;
    target.pos.y += Math.sin(t * 0.23) * 0.03;

    const dt = Math.min(d, 0.1);
    camera.position.x = THREE.MathUtils.damp(camera.position.x, target.pos.x, 3.2, dt);
    camera.position.y = THREE.MathUtils.damp(camera.position.y, target.pos.y, 3.2, dt);
    camera.position.z = THREE.MathUtils.damp(camera.position.z, target.pos.z, 3.2, dt);
    camera.lookAt(target.look);

    const cam = camera as THREE.PerspectiveCamera;
    cam.fov = THREE.MathUtils.damp(cam.fov, s.fov, 3, dt);
    cam.updateProjectionMatrix();
    // Tiny roll during lateral moves
    cam.rotation.z += Math.sin(t * 0.4) * 0.004;
  });

  return null;
}

/* ── Floating document sheets ── */
function PaperSheet({ base }: { base: [number, number, number] }) {
  const ref = useRef<THREE.Mesh>(null);
  const phase = useMemo(() => Math.random() * Math.PI * 2, []);
  const speed = useMemo(() => 0.25 + Math.random() * 0.3, []);
  const rot = useMemo(
    () => [Math.random() * 0.5 - 0.25, Math.random() * Math.PI, Math.random() * 0.4 - 0.2] as const,
    []
  );

  useFrame((state) => {
    const t = state.clock.elapsedTime;
    if (!ref.current) return;
    ref.current.position.y = base[1] + Math.sin(t * speed + phase) * 0.35;
    ref.current.rotation.y = rot[1] + Math.sin(t * 0.2 + phase) * 0.18;
    ref.current.rotation.x = rot[0] + Math.cos(t * 0.17 + phase) * 0.08;
  });

  return (
    <mesh ref={ref} position={base} rotation={rot as unknown as [number, number, number]}>
      <boxGeometry args={[0.85, 0.006, 1.15]} />
      <meshStandardMaterial
        color={PAPER}
        roughness={0.55}
        metalness={0.05}
        emissive={ACCENT}
        emissiveIntensity={0.05}
      />
    </mesh>
  );
}

/* ── Knowledge core: glowing icosahedron + orbiting citation nodes ── */
function KnowledgeCore() {
  const group = useRef<THREE.Group>(null);
  const core = useRef<THREE.Mesh>(null);
  const nodes = useMemo(
    () =>
      Array.from({ length: 7 }, (_, i) => ({
        angle: (i / 7) * Math.PI * 2,
        radius: 1.7 + (i % 3) * 0.35,
        y: 1.3 + Math.sin(i * 1.7) * 0.55,
        color: i % 3 === 0 ? SIGNAL : i % 3 === 1 ? ACCENT : HOT,
      })),
    []
  );

  useFrame((state, d) => {
    const t = state.clock.elapsedTime;
    if (group.current) group.current.rotation.y += d * 0.12;
    if (core.current) {
      core.current.rotation.x = t * 0.3;
      core.current.rotation.y = t * 0.2;
      const s = 1 + Math.sin(t * 1.6) * 0.05;
      core.current.scale.setScalar(s);
    }
  });

  return (
    <group ref={group} position={[0, 1.35, -0.6]}>
      {/* Wireframe shell */}
      <mesh>
        <icosahedronGeometry args={[0.95, 1]} />
        <meshBasicMaterial color={ACCENT} wireframe transparent opacity={0.5} />
      </mesh>
      {/* Emissive heart */}
      <mesh ref={core}>
        <icosahedronGeometry args={[0.42, 2]} />
        <meshStandardMaterial
          color={ACCENT}
          emissive={ACCENT}
          emissiveIntensity={2.4}
          roughness={0.25}
        />
      </mesh>
      {/* Orbiting nodes */}
      {nodes.map((n, i) => (
        <OrbitNode key={i} {...n} />
      ))}
    </group>
  );
}

function OrbitNode({
  angle,
  radius,
  y,
  color,
}: {
  angle: number;
  radius: number;
  y: number;
  color: string;
}) {
  const ref = useRef<THREE.Mesh>(null);
  useFrame((state) => {
    const t = state.clock.elapsedTime;
    if (!ref.current) return;
    const a = angle + t * 0.28;
    ref.current.position.set(Math.cos(a) * radius, y + Math.sin(t * 0.7 + angle) * 0.15, Math.sin(a) * radius);
  });
  return (
    <mesh ref={ref}>
      <sphereGeometry args={[0.055, 16, 16]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2} />
    </mesh>
  );
}

/* ── Rising data motes ── */
function DataMotes() {
  const ref = useRef<THREE.Points>(null);
  const count = 220;
  const { positions, speeds } = useMemo(() => {
    const positions = new Float32Array(count * 3);
    const speeds = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      positions[i * 3] = (Math.random() - 0.5) * 16;
      positions[i * 3 + 1] = Math.random() * 7;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 12 - 1;
      speeds[i] = 0.12 + Math.random() * 0.3;
    }
    return { positions, speeds };
  }, []);

  useFrame((_, d) => {
    if (!ref.current) return;
    const attr = ref.current.geometry.attributes.position as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    for (let i = 0; i < count; i++) {
      arr[i * 3 + 1] += speeds[i] * d;
      if (arr[i * 3 + 1] > 7) arr[i * 3 + 1] = -0.5;
    }
    attr.needsUpdate = true;
  });

  return (
    <points ref={ref}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        size={0.035}
        color={ACCENT}
        transparent
        opacity={0.75}
        sizeAttenuation
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}

/* ── Fake volumetric light beams ── */
function Beam({ position, color, rot = 0 }: { position: [number, number, number]; color: string; rot?: number }) {
  return (
    <mesh position={position} rotation={[0, rot, 0]}>
      <coneGeometry args={[1.5, 6, 24, 1, true]} />
      <meshBasicMaterial
        color={color}
        transparent
        opacity={0.05}
        side={THREE.DoubleSide}
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </mesh>
  );
}

function Scene() {
  const papers = useMemo<[number, number, number][]>(
    () =>
      Array.from({ length: 12 }, () => [
        (Math.random() - 0.5) * 11,
        0.6 + Math.random() * 3.6,
        (Math.random() - 0.5) * 8 - 1.5,
      ]),
    []
  );

  return (
    <>
      <CameraRig />

      {/* Lighting: cool ambient + warm practicals + accent gels */}
      <ambientLight intensity={0.35} />
      <directionalLight position={[4, 8, 5]} intensity={0.7} color="#fff5e0" />
      <pointLight position={[-5, 3, 2]} intensity={18} color={ACCENT} distance={14} />
      <pointLight position={[5, 2, -3]} intensity={10} color={SIGNAL} distance={12} />
      <pointLight position={[0, 5, 4]} intensity={6} color="#fff0d8" distance={12} />

      {/* Reflective-dark grid floor */}
      <Grid
        position={[0, -0.6, 0]}
        args={[40, 40]}
        cellSize={0.7}
        cellThickness={0.6}
        cellColor="#2a3048"
        sectionSize={3.5}
        sectionThickness={1}
        sectionColor={ACCENT}
        fadeDistance={26}
        infiniteGrid
      />

      <KnowledgeCore />
      {papers.map((p, i) => (
        <PaperSheet key={i} base={p} />
      ))}
      <DataMotes />

      <Beam position={[-4.5, 2.5, -3]} color={ACCENT} rot={0.4} />
      <Beam position={[4.5, 2.5, -4]} color={SIGNAL} rot={-0.5} />

      <Sparkles count={70} scale={[14, 6, 10]} position={[0, 2.5, 0]} size={1.6} speed={0.35} opacity={0.45} color="#fff0d8" />

      <fog attach="fog" args={["#0b0e18", 9, 24]} />
    </>
  );
}

/**
 * HeroCanvas — targeted 3D for the landing hero only.
 * Pauses when scrolled out of view (IntersectionObserver → frameloop switch).
 */
export default function HeroScene() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  const [dpr, setDpr] = useState(1.6);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.05 });
    io.observe(el);
    const url = new URLSearchParams(window.location.search);
    if (url.get("dpr") === "1") setDpr(1);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={wrapRef} className="absolute inset-0" aria-hidden="true">
      <Canvas
        dpr={[1, dpr]}
        frameloop={visible ? "always" : "never"}
        camera={{ position: [0, 1.9, 7.2], fov: 54, near: 0.1, far: 60 }}
        gl={{ antialias: false, alpha: true, powerPreference: "high-performance" }}
      >
        <Scene />
        <EffectComposer multisampling={0}>
          <Bloom intensity={0.85} luminanceThreshold={0.55} luminanceSmoothing={0.2} mipmapBlur />
          <FXAA />
        </EffectComposer>
      </Canvas>
      {/* CSS vignette instead of a shader pass */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse 90% 80% at 50% 45%, transparent 55%, rgba(15,14,18,0.55) 100%)",
        }}
      />
    </div>
  );
}

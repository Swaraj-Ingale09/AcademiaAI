import { useRef, useMemo, useState, useEffect } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Sparkles, Grid } from "@react-three/drei";
import { EffectComposer, Bloom, FXAA } from "@react-three/postprocessing";
import * as THREE from "three";
import { cinematic } from "@/lib/cinematic";

/* ── Palette (Living Manuscript) ──
   Mirrors the `.ink-chapter` tokens in cinematic.css so the scene and the
   DOM can never drift apart. Azure is reserved for the focal core; warm
   parchment/gold carry the rest, which is what keeps the frame reading as
   "midnight ink + scholar gold" rather than a generic blue tech demo. */
const ACCENT = "#3d7bff";  // --c-accent — azure
const SIGNAL = "#f2b33d";  // --c-gold   — scholar gold
const HOT = "#c97b5a";     // --c-clay
const PAPER = "#f6f1e6";   // ivory — the parchment chapters' background
/* Additive materials over a blue-black base: the base already carries
   ~0.09 in blue, so a *pale* warm tint spends its alpha lifting blue too
   and cancels to neutral grey. Saturation is what out-runs the base —
   hence a fully-saturated warm and a moderately cool one. */
const BEAM_COOL = "#7fa5ff"; // azure
const BEAM_WARM = "#ffab60"; // gold pushed toward amber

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
    // Tighter damp: the scroll timeline already smooths (scrub 0.4), so a
    // lazy 3.2 stacked a second lag on top and the camera felt like it was
    // chasing the scrollbar. 5.5 tracks the scrub while still killing jitter.
    camera.position.x = THREE.MathUtils.damp(camera.position.x, target.pos.x, 5.5, dt);
    camera.position.y = THREE.MathUtils.damp(camera.position.y, target.pos.y, 5.5, dt);
    camera.position.z = THREE.MathUtils.damp(camera.position.z, target.pos.z, 5.5, dt);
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
        roughness={0.6}
        metalness={0.04}
        emissive="#c9b48a"
        emissiveIntensity={0.14}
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
        color="#a9c2ff"
        transparent
        opacity={0.7}
        sizeAttenuation
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}

/* ── Fake volumetric light beams ──
   Each beam carries its own opacity: additive light only reads as *light*
   once it lifts the blue-black base by a visible amount. At a flat 0.035
   the warm shaft accumulated into a grey-taupe slab instead of a warm glow,
   so the warm side runs stronger than the cool side. */
function Beam({
  position,
  color,
  rot = 0,
  opacity = 0.045,
  radius = 0.95,
}: {
  position: [number, number, number];
  color: string;
  rot?: number;
  opacity?: number;
  radius?: number;
}) {
  return (
    <mesh position={position} rotation={[0, rot, 0]}>
      <coneGeometry args={[radius, 6, 24, 1, true]} />
      <meshBasicMaterial
        color={color}
        transparent
        opacity={opacity}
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

      {/* Lighting: cool ambient + warm practicals + accent gels.
          The azure gel used to run at intensity 18 and bleached the
          parchment sheets grey-blue; the warm sources now carry them. */}
      <ambientLight intensity={0.45} />
      <directionalLight position={[4, 8, 5]} intensity={0.9} color="#fff5e0" />
      <pointLight position={[-5, 3, 2]} intensity={9} color={ACCENT} distance={14} />
      <pointLight position={[5, 2, -3]} intensity={13} color={SIGNAL} distance={12} />
      <pointLight position={[0, 5, 4]} intensity={9} color="#fff0d8" distance={12} />

      {/* Reflective-dark grid floor — cell lines are the border token, the
          section lines are azure pulled toward it so the floor reads as an
          instrument rule rather than a neon web. */}
      <Grid
        position={[0, -0.6, 0]}
        args={[40, 40]}
        cellSize={0.7}
        cellThickness={0.6}
        cellColor="#2a3048"
        sectionSize={3.5}
        sectionThickness={0.7}
        sectionColor="#2f4f96"
        fadeDistance={26}
        infiniteGrid
      />

      <KnowledgeCore />
      {papers.map((p, i) => (
        <PaperSheet key={i} base={p} />
      ))}
      <DataMotes />

      <Beam position={[-4.5, 2.5, -3]} color={BEAM_COOL} rot={0.4} opacity={0.13} />
      <Beam position={[4.5, 2.5, -4]} color={BEAM_WARM} rot={-0.5} opacity={0.22} />

      <Sparkles count={70} scale={[14, 6, 10]} position={[0, 2.5, 0]} size={1.6} speed={0.35} opacity={0.45} color="#fff0d8" />

      <fog attach="fog" args={["#0b0e18", 9, 24]} />
    </>
  );
}

/* Adaptive quality: tier 0 = full (dpr 1.25 + Bloom + FXAA),
   tier 1 = dpr 1.0 + Bloom + FXAA — weak/integrated GPUs keep the look and
             give up resolution instead, which measured as the real cost;
   tier 2 = dpr 0.85 + FXAA only (software rasterisers — Bloom must go). */
const TIER_DPR = [1.25, 1.0, 0.85] as const;

/**
 * Start where the hardware actually belongs.
 *
 * <Governor> only reacts *after* ~0.75s of sustained sub-42fps, so a weak GPU
 * pays for the full tier through the entire entrance choreography — measured
 * at 80fps (vs 240fps for the rest of the page) on Intel UHD, because it was
 * shading 1944×1215 plus a mipmap Bloom chain every frame. Reading the
 * renderer string once up front removes that whole warm-up penalty.
 */
function detectTier(): number {
  if (typeof document === "undefined") return 0;
  try {
    const c = document.createElement("canvas");
    const gl = (c.getContext("webgl2", { powerPreference: "high-performance" }) ||
      c.getContext("webgl")) as WebGLRenderingContext | null;
    if (!gl) return 2;
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = ext
      ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL))
      : String(gl.getParameter(gl.RENDERER));
    /* Free the probe context immediately — holding it would compete with the
       real scene for the GPU's context/memory budget. */
    gl.getExtension("WEBGL_lose_context")?.loseContext();

    if (/swiftshader|software|basic render|llvmpipe/i.test(renderer)) return 2;
    if (/uhd graphics|hd graphics/i.test(renderer)) return 1;
    return 0;
  } catch {
    return 0;
  }
}

/** Measures real frame times; steps quality down only when genuinely slow. */
function Governor({ onDown }: { onDown: () => void }) {
  const warm = useRef(0);
  const sum = useRef(0);
  const n = useRef(0);
  const rest = useRef(0);
  useFrame((_, delta) => {
    /* Ignore mount/shader-compile/resume spikes — only steady-state counts */
    if (!(delta > 0) || delta > 0.1) return;
    if (warm.current < 20) { warm.current++; return; }
    sum.current += delta;
    n.current++;
    if (n.current < 30) return;
    const avg = sum.current / n.current;
    sum.current = 0;
    n.current = 0;
    if (rest.current > 0) { rest.current--; return; }
    /* < ~42fps sustained → step down, with a cooldown between steps.
       20+30 frames ≈ 0.75s to the first downgrade, so a weak GPU stops
       stuttering before the entrance choreography is even finished. */
    if (avg > 1 / 42) { rest.current = 1; onDown(); }
  });
  return null;
}

/**
 * HeroCanvas — targeted 3D for the landing hero only.
 * Pauses when scrolled out of view (IntersectionObserver → frameloop switch).
 * Auto-degrades GPU quality on weak hardware via <Governor>.
 */
export default function HeroScene() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  const [tier, setTier] = useState(detectTier);
  /* Bumped to remount the scene if a lost WebGL context is never restored */
  const [ctxKey, setCtxKey] = useState(0);

  const downgrade = () => setTier((t) => Math.min(t + 1, TIER_DPR.length - 1));
  const restoreTimer = useRef<number | undefined>(undefined);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.05 });
    io.observe(el);
    const url = new URLSearchParams(window.location.search);
    if (url.get("dpr") === "1") setTier(1);
    return () => {
      io.disconnect();
      window.clearTimeout(restoreTimer.current);
    };
  }, []);

  /**
   * Hardening for integrated GPUs: they drop WebGL contexts under memory
   * pressure far more often than discrete cards. Without `preventDefault()`
   * the browser never restores the context and the hero goes permanently
   * black — so allow the automatic restore, and remount the whole scene if
   * it doesn't come back within 3s.
   */
  const onCreated = ({ gl }: { gl: THREE.WebGLRenderer }) => {
    const el = gl.domElement;
    el.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      window.clearTimeout(restoreTimer.current);
      restoreTimer.current = window.setTimeout(() => setCtxKey((k) => k + 1), 3000);
    });
    el.addEventListener("webglcontextrestored", () => window.clearTimeout(restoreTimer.current));
  };

  const dpr = TIER_DPR[tier];

  return (
    <div ref={wrapRef} className="absolute inset-0" aria-hidden="true">
      <Canvas
        key={ctxKey}
        dpr={[1, dpr]}
        frameloop={visible ? "always" : "never"}
        camera={{ position: [0, 1.9, 7.2], fov: 54, near: 0.1, far: 60 }}
        gl={{ antialias: false, alpha: true, powerPreference: "high-performance" }}
        onCreated={onCreated}
      >
        <Scene />
        <Governor onDown={downgrade} />
        {/* Bloom survives down to tier 1 (separate composers: EffectComposer
            types its children as ReactElement, no conditional false). It is
            dropped only at tier 2, where there is no fill-rate to spare. */}
        {tier < 2 ? (
          <EffectComposer multisampling={0}>
            {/* Gentle, high-threshold bloom: only true highlights (core,
                motes, sparkles) glow — never the beams/grid slabs. */}
            <Bloom intensity={0.55} luminanceThreshold={0.72} luminanceSmoothing={0.25} mipmapBlur />
            <FXAA />
          </EffectComposer>
        ) : (
          <EffectComposer multisampling={0}>
            <FXAA />
          </EffectComposer>
        )}
      </Canvas>
      {/* CSS vignette instead of a shader pass */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse 90% 80% at 50% 45%, transparent 55%, rgba(11,14,24,0.62) 100%)",
        }}
      />
    </div>
  );
}

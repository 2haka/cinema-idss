/**
 * 3D "view from the seat" panel.
 *
 * Lazy-loaded by SeatsPage so the Three.js bundle doesn't block the seat map.
 * Uses seat geometry returned by /showtimes/{id}/seats, which already includes
 * x (lateral), y (depth from screen face), z (height from row-A floor),
 * ha_deg, va_deg, d (distance to screen centre).
 *
 * Three.js coordinate mapping:
 *   scene.x = seat.x  (lateral, right = +x)
 *   scene.y = seat.z  (height; floor = 0)
 *   scene.z = seat.y  (depth from screen; screen face = z=0, audience = +z)
 */

import {
  useRef,
  useEffect,
  useState,
  useCallback,
  Suspense,
} from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'
import type { Seat, HallConfig } from '../api'
import { ErrorBoundary } from './ErrorBoundary'

/** True if this browser can create a WebGL context (hardware acceleration may be off). */
function webglAvailable(): boolean {
  try {
    const canvas = document.createElement('canvas')
    const gl = canvas.getContext('webgl2') ?? canvas.getContext('webgl')
    gl?.getExtension('WEBGL_lose_context')?.loseContext()
    return gl !== null
  } catch {
    return false
  }
}

function NoWebGL() {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 px-8 text-center">
      <p className="text-cream/80 text-sm font-medium">The 3D view needs graphics acceleration.</p>
      <p className="text-cream/50 text-xs max-w-md">
        In Chrome: Settings → System → turn on "Use graphics acceleration when available",
        then relaunch. The seat facts and price on the right are unaffected.
      </p>
    </div>
  )
}

export interface SeatView3DProps {
  hallType: string
  hallConfig: HallConfig
  seats: Seat[]
  focusedSeatId: string
  backdropUrl: string | null
  onClose: () => void
}

interface SeatFacts {
  d: number
  ha_deg: number
  va_deg: number
  screen_fill_pct: number
  zone: string
  price: number
}

// ── geometry helpers ──────────────────────────────────────────────────────────

function seatScenePos(seat: Seat, eyeH = 1.1): THREE.Vector3 {
  // seat.x=lateral, seat.y=depth, seat.z=floor height
  return new THREE.Vector3(seat.x, (seat.z ?? 0) + eyeH, seat.y)
}

function screenCenterPos(hc: HallConfig): THREE.Vector3 {
  return new THREE.Vector3(0, hc.screen_bottom_height_m + hc.screen_height_m / 2, 0)
}

function computeScreenFill(seat: Seat, hc: HallConfig, fovDeg = 55): number {
  const eyeZ = (seat.z ?? 0) + 1.1
  const sc_y = hc.screen_bottom_height_m + hc.screen_height_m / 2
  const depth = seat.y  // scene.z = seat.y
  if (depth <= 0) return 0
  // angular half-width of screen from this seat
  const halfW = Math.atan2(hc.screen_width_m / 2, depth)
  const halfH = Math.atan2(hc.screen_height_m / 2, Math.sqrt(depth * depth + (sc_y - eyeZ) ** 2))
  const screenAngle = 2 * Math.max(halfW, halfH) * (180 / Math.PI)
  return Math.min(100, Math.round((screenAngle / fovDeg) * 100))
}

// ── scene objects ─────────────────────────────────────────────────────────────

function ScreenMesh({ hc, backdropUrl }: { hc: HallConfig; backdropUrl: string | null }) {
  const meshRef = useRef<THREE.Mesh>(null)
  const [texture, setTexture] = useState<THREE.Texture | null>(null)

  useEffect(() => {
    if (!backdropUrl) return
    const loader = new THREE.TextureLoader()
    loader.load(
      backdropUrl,
      tex => { tex.colorSpace = THREE.SRGBColorSpace; setTexture(tex) },
      undefined,
      () => setTexture(null),
    )
    return () => { texture?.dispose() }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [backdropUrl])

  const cy = hc.screen_bottom_height_m + hc.screen_height_m / 2
  return (
    <group>
      {/* Screen surface */}
      <mesh ref={meshRef} position={[0, cy, -0.02]}>
        <planeGeometry args={[hc.screen_width_m, hc.screen_height_m]} />
        <meshStandardMaterial
          map={texture ?? undefined}
          color={texture ? '#ffffff' : '#d4d4aa'}
          emissive={texture ? '#111100' : '#1a1a0a'}
          emissiveIntensity={0.4}
        />
      </mesh>
      {/* Screen frame */}
      <mesh position={[0, cy, -0.03]}>
        <planeGeometry args={[hc.screen_width_m + 0.6, hc.screen_height_m + 0.4]} />
        <meshStandardMaterial color='#111111' />
      </mesh>
      {/* Screen glow */}
      <pointLight position={[0, cy, 0.5]} intensity={3} color='#fffde0' distance={12} decay={2} />
    </group>
  )
}

function HallStructure({ hc }: { hc: HallConfig }) {
  // Compute hall bounds
  const totalDepth = hc.screen_distance_m + hc.rows * hc.row_pitch_m + 2
  const totalWidth = hc.seats_per_row * hc.seat_width_m +
    hc.aisle_after_seat.length * hc.aisle_width_m + 2
  const maxHeight = hc.rows * hc.rake_m_per_row + 4.5

  const floorColor = '#2a2a2a'
  const wallColor = '#1e1e2a'
  const ceilColor = '#141418'

  return (
    <group>
      {/* Floor */}
      <mesh position={[0, -0.05, totalDepth / 2]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[totalWidth, totalDepth]} />
        <meshStandardMaterial color={floorColor} roughness={0.9} />
      </mesh>
      {/* Back wall */}
      <mesh position={[0, maxHeight / 2, totalDepth]}>
        <planeGeometry args={[totalWidth, maxHeight]} />
        <meshStandardMaterial color={wallColor} roughness={0.95} />
      </mesh>
      {/* Left wall */}
      <mesh position={[-totalWidth / 2, maxHeight / 2, totalDepth / 2]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[totalDepth, maxHeight]} />
        <meshStandardMaterial color={wallColor} roughness={0.95} />
      </mesh>
      {/* Right wall */}
      <mesh position={[totalWidth / 2, maxHeight / 2, totalDepth / 2]} rotation={[0, -Math.PI / 2, 0]}>
        <planeGeometry args={[totalDepth, maxHeight]} />
        <meshStandardMaterial color={wallColor} roughness={0.95} />
      </mesh>
      {/* Ceiling */}
      <mesh position={[0, maxHeight, totalDepth / 2]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[totalWidth, totalDepth]} />
        <meshStandardMaterial color={ceilColor} roughness={1.0} />
      </mesh>
      {/* Front wall (behind screen) */}
      <mesh position={[0, maxHeight / 2, -0.5]}>
        <planeGeometry args={[totalWidth, maxHeight]} />
        <meshStandardMaterial color='#111' roughness={1} side={THREE.BackSide} />
      </mesh>
    </group>
  )
}

function SeatInstances({
  hc,
  seats,
  focusedSeatId,
}: {
  hc: HallConfig
  seats: Seat[]
  focusedSeatId: string
}) {
  const instancedRef = useRef<THREE.InstancedMesh>(null)

  const isVip = hc.seat_depth_m >= 1.5
  const seatW = hc.seat_width_m * 0.78
  const seatH = 0.80
  const seatD = isVip ? 0.6 : 0.42

  useEffect(() => {
    if (!instancedRef.current) return
    const mesh = instancedRef.current
    const dummy = new THREE.Object3D()

    seats.forEach((seat, i) => {
      const baseY = (seat.z ?? 0)
      dummy.position.set(seat.x, baseY + seatH / 2, seat.y)
      dummy.scale.set(1, 1, 1)
      dummy.updateMatrix()
      mesh.setMatrixAt(i, dummy.matrix)

      const isFocused = seat.seat_id === focusedSeatId
      const isBooked = seat.is_booked
      const color = isFocused
        ? new THREE.Color('#C9A227')
        : isBooked
        ? new THREE.Color('#3a3a4a')
        : seat.zone === 'Prime'
        ? new THREE.Color('#5a3a1a')
        : seat.zone === 'Side'
        ? new THREE.Color('#1a3a5a')
        : seat.zone === 'Front'
        ? new THREE.Color('#2a2a3a')
        : new THREE.Color('#4a1a2a')
      mesh.setColorAt(i, color)
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  }, [seats, focusedSeatId, seatH])

  if (seats.length === 0) return null

  return (
    <instancedMesh ref={instancedRef} args={[undefined, undefined, seats.length]} castShadow>
      <boxGeometry args={[seatW, seatH, seatD]} />
      <meshStandardMaterial roughness={0.8} metalness={0.1} vertexColors />
    </instancedMesh>
  )
}

// ── camera controller ──────────────────────────────────────────────────────────

interface CameraControllerProps {
  target: THREE.Vector3
  lookAt: THREE.Vector3
  overview: boolean
  dragDelta: { yaw: number; pitch: number }
}

function CameraController({ target, lookAt, overview, dragDelta }: CameraControllerProps) {
  const { camera, gl } = useThree()
  const lerpFactor = useRef(0)
  const prevTarget = useRef(target.clone())
  const prevLookAt = useRef(lookAt.clone())

  useEffect(() => {
    lerpFactor.current = 0
  }, [target, overview])

  useFrame(() => {
    if (overview) return  // OrbitControls handles overview
    lerpFactor.current = Math.min(1, lerpFactor.current + 0.06)
    const t = lerpFactor.current

    const pos = prevTarget.current.clone().lerp(target, t)
    camera.position.copy(pos)
    prevTarget.current = pos.clone()

    // Build look direction: base toward screen, then apply drag yaw/pitch
    const base = lookAt.clone().sub(pos).normalize()
    const right = new THREE.Vector3().crossVectors(base, new THREE.Vector3(0, 1, 0)).normalize()

    const yawQ = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -dragDelta.yaw)
    const pitchQ = new THREE.Quaternion().setFromAxisAngle(right, -dragDelta.pitch)
    const dir = base.clone().applyQuaternion(yawQ).applyQuaternion(pitchQ)

    camera.lookAt(pos.clone().add(dir))
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = 55
      camera.updateProjectionMatrix()
    }
    prevLookAt.current = lookAt.clone()

    gl.render // keep frame hot
  })

  return null
}

// ── main component ─────────────────────────────────────────────────────────────

const EYE_H = 1.1
const FOV_DEG = 55
const MAX_YAW = (35 * Math.PI) / 180
const MAX_PITCH = (15 * Math.PI) / 180

export default function SeatView3D({
  hallType,
  hallConfig: hc,
  seats,
  focusedSeatId,
  backdropUrl,
  onClose,
}: SeatView3DProps) {
  const [overview, setOverview] = useState(false)
  const [canRender3D] = useState(webglAvailable)
  const [dragDelta, setDragDelta] = useState({ yaw: 0, pitch: 0 })
  const dragStart = useRef<{ x: number; y: number; yaw: number; pitch: number } | null>(null)
  const canvasRef = useRef<HTMLDivElement>(null)

  const focusedSeat = seats.find(s => s.seat_id === focusedSeatId)

  // Facts for the focused seat
  const facts: SeatFacts | null = focusedSeat
    ? {
        d: focusedSeat.d ?? 0,
        ha_deg: focusedSeat.ha_deg ?? 0,
        va_deg: focusedSeat.va_deg ?? 0,
        screen_fill_pct: computeScreenFill(focusedSeat, hc, FOV_DEG),
        zone: focusedSeat.zone,
        price: focusedSeat.price,
      }
    : null

  // Camera position: eye at focused seat
  const camPos = focusedSeat
    ? seatScenePos(focusedSeat, EYE_H)
    : new THREE.Vector3(0, 2, hc.screen_distance_m + hc.rows * hc.row_pitch_m / 2)

  const screenCenter = screenCenterPos(hc)

  // Drag handling for look-around
  const onPointerDown = useCallback((e: React.PointerEvent) => {
    if (overview) return
    dragStart.current = {
      x: e.clientX,
      y: e.clientY,
      yaw: dragDelta.yaw,
      pitch: dragDelta.pitch,
    }
    ;(e.target as HTMLElement).setPointerCapture(e.pointerId)
  }, [overview, dragDelta])

  const onPointerMove = useCallback((e: React.PointerEvent) => {
    if (!dragStart.current || overview) return
    const dx = (e.clientX - dragStart.current.x) / 400
    const dy = (e.clientY - dragStart.current.y) / 400
    setDragDelta({
      yaw: Math.max(-MAX_YAW, Math.min(MAX_YAW, dragStart.current.yaw + dx)),
      pitch: Math.max(-MAX_PITCH, Math.min(MAX_PITCH, dragStart.current.pitch + dy)),
    })
  }, [overview])

  const onPointerUp = useCallback(() => {
    dragStart.current = null
  }, [])

  // Reset drag when switching seats or modes
  useEffect(() => {
    setDragDelta({ yaw: 0, pitch: 0 })
  }, [focusedSeatId, overview])

  const zoneColors: Record<string, string> = {
    Prime: 'text-yellow-400',
    Standard: 'text-green-400',
    Side: 'text-blue-400',
    Front: 'text-gray-400',
  }

  const hallLabel = hallType.charAt(0).toUpperCase() + hallType.slice(1)

  return (
    <div className="bg-charcoal rounded-2xl overflow-hidden" style={{ minHeight: 320 }}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 bg-black/30">
        <div className="flex items-center gap-3">
          <span className="text-cream/70 text-xs font-mono uppercase tracking-wider">
            {hallLabel} Hall · 3D View · {focusedSeatId}
          </span>
        </div>
        <div className="flex items-center gap-2">
          {/* Toggle */}
          <div className="flex rounded-lg overflow-hidden border border-white/10">
            <button
              onClick={() => setOverview(false)}
              className={`px-3 py-1 text-xs font-medium transition-colors ${!overview ? 'bg-gold text-charcoal' : 'text-cream/60 hover:text-cream'}`}
            >
              From Seat
            </button>
            <button
              onClick={() => setOverview(true)}
              className={`px-3 py-1 text-xs font-medium transition-colors ${overview ? 'bg-gold text-charcoal' : 'text-cream/60 hover:text-cream'}`}
            >
              Hall View
            </button>
          </div>
          <button
            onClick={onClose}
            className="text-cream/40 hover:text-cream text-lg leading-none px-1"
            aria-label="Close 3D view"
          >
            ×
          </button>
        </div>
      </div>

      <div className="flex flex-col lg:flex-row">
        {/* 3D canvas */}
        <div
          ref={canvasRef}
          className="flex-1 relative cursor-crosshair select-none"
          style={{ height: 300 }}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerLeave={onPointerUp}
        >
          {!overview && (
            <p className="absolute bottom-2 left-1/2 -translate-x-1/2 text-cream/30 text-[10px] pointer-events-none z-10">
              Drag to look around
            </p>
          )}
          {!canRender3D ? <NoWebGL /> : (
          <ErrorBoundary fallback={<NoWebGL />}>
          <Canvas
            gl={{ antialias: true, powerPreference: 'high-performance' }}
            camera={{ fov: FOV_DEG, near: 0.1, far: 200, position: [camPos.x, camPos.y, camPos.z] }}
            dpr={Math.min(window.devicePixelRatio, 2)}
          >
            <ambientLight intensity={0.15} />
            <spotLight
              position={[0, 8, 5]}
              intensity={0.3}
              angle={0.6}
              penumbra={0.8}
              color='#ffffff'
            />

            <Suspense fallback={null}>
              <ScreenMesh hc={hc} backdropUrl={backdropUrl} />
            </Suspense>

            <HallStructure hc={hc} />

            <SeatInstances hc={hc} seats={seats} focusedSeatId={focusedSeatId} />

            {/* Focused seat highlight marker */}
            {focusedSeat && (
              <mesh
                position={[focusedSeat.x, (focusedSeat.z ?? 0) + 1.65, focusedSeat.y]}
              >
                <sphereGeometry args={[0.08, 8, 8]} />
                <meshBasicMaterial color='#C9A227' />
              </mesh>
            )}

            <CameraController
              target={camPos}
              lookAt={screenCenter}
              overview={overview}
              dragDelta={dragDelta}
            />

            {overview && <OverviewCamera hc={hc} focusedSeat={focusedSeat ?? null} />}
          </Canvas>
          </ErrorBoundary>
          )}
        </div>

        {/* Facts panel */}
        {facts && (
          <div className="lg:w-52 p-4 border-t lg:border-t-0 lg:border-l border-white/10 flex flex-col gap-3">
            <div>
              <p className="text-cream/40 text-[10px] uppercase tracking-wider mb-2">Seat Facts</p>
              <div className="space-y-2">
                <FactRow label="Zone" value={
                  <span className={`font-semibold ${zoneColors[facts.zone] ?? 'text-cream'}`}>
                    {facts.zone}
                  </span>
                } />
                <FactRow label="Distance" value={`${facts.d.toFixed(1)} m`} />
                <FactRow label="Horiz. angle" value={`${facts.ha_deg.toFixed(1)}°`} />
                <FactRow label="Vert. angle" value={`${facts.va_deg.toFixed(1)}°`} />
                <FactRow label="Screen fill" value={`${facts.screen_fill_pct}%`} />
                <FactRow label="Price" value={
                  <span className="font-bold text-gold">SAR {facts.price}</span>
                } />
              </div>
            </div>
            <div className="mt-auto pt-3 border-t border-white/10">
              <p className="text-cream/25 text-[9px] leading-relaxed">
                Zone from geometry. Front: vert. &gt;35°. Side: horiz. &gt;30°.
                Prime: dist. 50–110% of optimal (2.5× screen width).
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function FactRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between items-center">
      <span className="text-cream/50 text-xs">{label}</span>
      <span className="text-cream text-xs font-medium">{value}</span>
    </div>
  )
}

function OverviewCamera({ hc }: { hc: HallConfig; focusedSeat: Seat | null }) {
  const { camera } = useThree()

  useEffect(() => {
    const totalDepth = hc.screen_distance_m + hc.rows * hc.row_pitch_m
    const cx = 0
    const cy = totalDepth * 0.3
    const cz = totalDepth * 0.5
    camera.position.set(cx, cy, cz)
    const target = new THREE.Vector3(0, 2, totalDepth * 0.3)
    camera.lookAt(target)
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = 65
      camera.updateProjectionMatrix()
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return null
}

import { deliveryVan, evidenceLayer } from './Journey'
import { district } from './District'
import { Chinese } from './language'
import { useContext, useEffect, useRef, type RefObject } from 'react'
import * as T from 'three'
import type { StrategyDecision, EvidenceGraph } from '../types/contracts'

export default function RetailScene({
  progress,
  graph,
  s,
}: {
  graph: EvidenceGraph
  progress: RefObject<number>
  s: StrategyDecision
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const zh = useContext(Chinese)
  useEffect(() => {
    const canvas = ref.current!,
      host = canvas.parentElement!
    const gl = canvas.getContext('webgl2', { alpha: true, antialias: true })
    if (!gl) return
    let renderer: T.WebGLRenderer
    try {
      renderer = new T.WebGLRenderer({ canvas, context: gl, alpha: true })
    } catch {
      return
    }
    const scene = new T.Scene(),
      camera = new T.PerspectiveCamera(34, 1, 0.1, 100)
    const mobile = innerWidth < 800
    const cube = new T.BoxGeometry(),
      base = new T.MeshStandardMaterial({ roughness: 0.36, metalness: 0.32 })
    const blocks = new T.InstancedMesh(cube, base, 6500)
    const matrix = new T.Matrix4(),
      textures: T.Texture[] = []
    let count = 0
    function box(
      x: number,
      y: number,
      z: number,
      w: number,
      h: number,
      d: number,
      color: string,
    ) {
      matrix.makeScale(w, h, d).setPosition(x, y, z)
      blocks.setMatrixAt(count, matrix)
      blocks.setColorAt(count++, new T.Color(color))
    }
    const produce = district(scene, box)
    scene.fog = new T.FogExp2(0x061629, 0.015)
    renderer.shadowMap.enabled = true
    renderer.shadowMap.type = T.PCFShadowMap
    renderer.shadowMap.autoUpdate = false
    renderer.shadowMap.needsUpdate = true
    blocks.castShadow = blocks.receiveShadow = true
    const navy = '#162d49',
      steel = '#457093',
      ice = '#b6deee'
    function shop(x: number, z: number, id: number, accent: string) {
      function b(
        dx: number,
        y: number,
        dz: number,
        w: number,
        h: number,
        d: number,
        c: string,
      ) {
        box(x + dx, y, z + dz, w, h, d, c)
      }
      b(0, -0.27, 0, 6, 0.48, 4.6, navy)
      b(0, -0.04, 0, 5.94, 0.045, 4.54, accent)
      b(0, 0.03, 0, 5.76, 0.1, 4.4, steel)
      for (let i = -3; i <= 3; i++)
        for (let j = -2; j <= 2; j++)
          b(i * 0.8, 0.1, j * 0.84, 0.78, 0.06, 0.82, '#29435a')
      b(0, 1.47, -2, 5.65, 2.8, 0.16, navy)
      for (const sign of [-1, 1]) {
        b(sign * 2.76, 1.45, 0, 0.12, 2.8, 4.15, navy)
        for (let i = 0; i < 12; i++)
          b(sign * 2.84, 1.46, -1.92 + i * 0.34, 0.055, 2.65, 0.11, steel)
        b(sign * 2.7, 1.5, 2, 0.15, 2.9, 0.18, ice)
        b(sign * 2.7, 2.94, 0, 0.23, 0.14, 4.3, accent)
      }
      for (let i = -2; i <= 2; i++) {
        b(i * 1.06, 1.44, -1.8, 1, 2.4, 0.26, '#0a192b')
        for (let j = 0; j < 4; j++) {
          b(i * 1.06, 0.38 + j * 0.52, -1.48, 1, 0.06, 0.59, ice)
          for (let k = -2; k <= 2; k++)
            b(
              i * 1.06 + k * 0.18,
              0.59 + j * 0.52,
              -1.43,
              0.14,
              0.34,
              0.3,
              [accent, '#ffb36b', '#75b880', '#fff0bf', '#81ccea'][
                (i + j + 4) % 5
              ],
            )
        }
      }
      for (const side of [-1, 1])
        for (let j = 0; j < 3; j++) {
          const dx = side * 1.55,
            dz = -0.55 + j * 0.84
          b(dx, 0.53, dz, 1.48, 0.77, 0.78, navy)
          b(dx, 0.93, dz, 1.51, 0.13, 0.8, '#c39161')
          for (const edge of [-1, 1]) {
            b(dx + edge * 0.72, 1.065, dz, 0.055, 0.23, 0.79, '#c79056')
            b(dx, 1.04, dz + edge * 0.37, 1.48, 0.15, 0.046, '#c79056')
          }
          b(dx, 0.87, dz + 0.407, 0.39, 0.15, 0.025, '#eae1c7')
          for (let l = -2; l <= 2; l++)
            b(dx + l * 0.26, 1.012, dz, 0.19, 0.035, 0.65, '#724529')
          if (id === s.receiving_store && side === -1 && j > 0) continue
          for (let i = 0; i < 6; i++)
            for (let k = 0; k < 3; k++) {
              const px = x + dx - 0.59 + i * 0.238,
                pz = z + dz - 0.24 + k * 0.24
              produce.round(
                px,
                1.155 + 0.025 * Math.sin(i * 7 + k),
                pz,
                0.131,
                ['#fa8033', '#9ab94d', '#d53924', '#389457'][
                  j + (side > 0 ? 1 : 0)
                ],
                j === 2 ? 1.14 : 0.96,
              )
              if (k === 1 && i < 5)
                produce.round(
                  px + 0.11,
                  1.33,
                  pz,
                  0.125,
                  ['#ffb049', '#b9d558', '#e64828', '#68b947'][
                    j + (side > 0 ? 1 : 0)
                  ],
                )
            }
        }
      for (const side of [-1, 1]) {
        b(side * 2.49, 1.48, 0.2, 0.09, 2.7, 0.09, steel)
        b(side * 2.49, 2.73, 0.04, 0.12, 0.06, 3.42, '#fff3d4')
        b(side * 2.22, 0.33, 1.96, 0.78, 0.4, 0.35, navy)
        b(side * 2.22, 0.59, 1.96, 0.86, 0.12, 0.43, ice)
        b(side * 2.22, 0.8, 1.92, 0.05, 0.35, 0.05, steel)
        b(side * 2.22, 1, 1.92, 0.38, 0.23, 0.046, '#071829')
        b(side * 2.22, 1, 1.95, 0.33, 0.18, 0.012, accent)
      }
      b(0, 2.86, 2, 5.83, 0.58, 0.36, navy)
      b(0, 2.54, 2, 5.84, 0.06, 0.42, accent)
      b(0, 3.19, 2, 5.84, 0.07, 0.42, steel)
      for (let i = -2; i <= 2; i++)
        b(i * 1.21, 0.19, 2.17, 1.14, 0.09, 0.09, accent)
      const label = document.createElement('canvas')
      label.width = 1024
      label.height = 112
      const ctx = label.getContext('2d')!
      ctx.fillStyle = accent
      ctx.font = 'bold 78px sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText((zh ? 'N / 门店      ' : 'N / MARKET      ') + id, 512, 84)
      const map = new T.CanvasTexture(label)
      map.colorSpace = T.SRGBColorSpace
      textures.push(map)
      const sign = new T.Mesh(
        new T.PlaneGeometry(5.3, 0.56),
        new T.MeshBasicMaterial({ map, transparent: true }),
      )
      sign.position.set(x, 2.87, z + 2.19)
      scene.add(sign)
      const lamp = new T.PointLight(accent, 19, 6)
      lamp.position.set(x, 3, z + 0.6)
      scene.add(lamp)
    }
    shop(-3.5, 2, s.source_store, '#ffc188')
    shop(3.5, -2, s.receiving_store, '#65ffed')
    produce.finish()
    blocks.count = count
    scene.add(blocks)
    scene.add(new T.HemisphereLight(0xcce6ff, 0x355885, 1.05))
    const sun = new T.DirectionalLight(0xffebd7, 2.5)
    sun.position.set(-5, 12, 6)
    sun.castShadow = true
    sun.shadow.mapSize.setScalar(mobile ? 1024 : 2048)
    Object.assign(sun.shadow.camera, {
      left: -10,
      right: 10,
      top: 9,
      bottom: -9,
      near: 0.1,
      far: 36,
    })
    sun.shadow.normalBias = 0.025
    const rim = new T.DirectionalLight(0x529dff, 2.45)
    rim.position.set(2, 4, -6)
    scene.add(rim)
    scene.add(sun)
    const floor = new T.Mesh(
      new T.PlaneGeometry(90, 90),
      new T.ShaderMaterial({
        uniforms: { time: { value: 0 } },
        vertexShader: `varying vec2 v;void main(){v=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
        fragmentShader: `varying vec2 v;uniform float time;
 void main(){vec2 p=v*.6;float w=sin(p.y+sin(p.x*.73+time)*.83+sin(p.y*.61+p.x*.36));
 float shine=pow(.5+.5*w,10.);float halo=exp(-.021*dot(v,v));
 vec2 g=abs(fract(v*.65)-.5)/fwidth(v*.65);
 float grid=1.-min(min(g.x,g.y),1.);
 gl_FragColor=vec4(vec3(.017,.034,.068)+vec3(.025,.135,.29)*(halo*(.65+shine)+.19*grid+.14*shine),1.);}`,
      }),
    )
    floor.rotation.x = -Math.PI / 2
    floor.position.y = -0.54
    scene.add(floor)
    const contact = new T.Mesh(
      new T.PlaneGeometry(40, 40),
      new T.ShadowMaterial({ opacity: 0.67 }),
    )
    contact.rotation.x = -Math.PI / 2
    contact.position.y = -0.536
    contact.receiveShadow = true
    scene.add(contact)
    const path = new T.CatmullRomCurve3(
      [
        [-3.5, -0.49, 5.64],
        [-1.7, -0.49, 5.95],
        [0.15, -0.49, 5.62],
        [0.02, -0.49, 2.16],
        [0.34, -0.49, 1.6],
        [3.5, -0.49, 1.64],
      ].map((p) => new T.Vector3(...p)),
    )
    const rail = new T.Mesh(
      new T.TubeGeometry(path, 90, 0.041, 8, false),
      new T.MeshBasicMaterial({ color: 0x78fff2 }),
    )
    scene.add(rail)
    const glow = new T.Mesh(
      new T.TubeGeometry(path, 90, 0.17, 8, false),
      new T.MeshBasicMaterial({
        color: 0x19cfee,
        transparent: true,
        opacity: 0.17,
        blending: T.AdditiveBlending,
        depthWrite: false,
      }),
    )
    scene.add(glow)
    const van = deliveryVan(),
      network = evidenceLayer(graph, host)
    scene.add(van, network.group)
    const shadow = new T.Mesh(
      new T.PlaneGeometry(1.8, 0.94),
      new T.MeshBasicMaterial({
        color: 0x010710,
        transparent: true,
        opacity: 0.75,
      }),
    )
    shadow.rotation.x = -Math.PI / 2
    scene.add(shadow)
    const centers = [
      [0, 0.6, 1.15],
      [3.25, 1, -1.68],
      [-3.5, 1, 2],
      [0.46, 0.3, 3.5],
      [0, 2.1, 0.5],
    ].map((a) => new T.Vector3(...a))
    const eyes = [
      [6.8, 14.3, 21.8],
      [-2.2, 8.1, 4.2],
      [4.2, 8.9, 6.2],
      [5.3, 13.5, 16.4],
      [1, 26, 10],
    ].map((a) => new T.Vector3(...a))
    const focus = new T.Vector3(),
      eye = new T.Vector3()
    const light = new T.PointLight(0x39ffff, 7, 3)
    scene.add(light)
    const cursor = new T.Vector2(),
      aim = new T.Vector2()
    let width = 1,
      height = 1,
      visible = false,
      lost = false,
      frame = 0,
      last = 0,
      time = 0
    function draw(now: number) {
      frame = requestAnimationFrame(draw)
      if (now - last < (mobile ? 40 : 32)) return
      time += Math.min(60, now - last) * 0.001
      last = now
      cursor.lerp(aim, 0.06)
      const p = progress.current,
        segment = Math.min(3, Math.floor(p))
      const blend = T.MathUtils.smootherstep(p, segment, segment + 1)

      const decision =
        T.MathUtils.smoothstep(p, 2.1, 2.75) -
        T.MathUtils.smoothstep(p, 3.48, 4)
      const back = T.MathUtils.smoothstep(p, 3.4, 4)
      const portrait = width / height < 1.04
      focus.lerpVectors(centers[segment], centers[segment + 1], blend)
      eye.lerpVectors(eyes[segment], eyes[segment + 1], blend)
      if (segment === 1) eye.y += Math.sin(Math.PI * blend) * 6
      const aspect = width / height
      camera.fov = 34
      const scale = portrait
        ? Math.max(1, 0.99 / aspect)
        : Math.max(1, 1.66 / aspect)
      camera.setViewOffset(
        width,
        height,
        -width * (portrait ? 0 : 0.17),
        height * (portrait ? -0.126 - 0.071 * Math.min(1, p, 4 - p) : -0.012),
        width,
        height,
      )
      camera.position.copy(eye).multiplyScalar(scale).add(focus)
      camera.position.x += cursor.x * 0.72
      camera.position.y += cursor.y * 0.55
      camera.lookAt(focus)
      floor.material.uniforms.time.value = time * 0.23

      glow.material.opacity = 0.08 + 0.3 * decision
      const travel = T.MathUtils.clamp((p - 2.43) / 1.15, 0, 1)
      const position = path.getPointAt(travel),
        direction = path.getTangentAt(travel)
      van.visible = shadow.visible = p > 2.25 && p < 3.8
      van.position.copy(position)
      van.rotation.y = -Math.atan2(direction.z, direction.x)
      shadow.position.copy(position)
      shadow.position.y = -0.514
      shadow.rotation.z = van.rotation.y
      light.position.copy(position)
      light.position.y = 0.7
      light.intensity = decision * 6
      network.update(camera, back)
      sun.intensity = 2.5 - back * 2
      rim.intensity = 2.45 - back * 2
      renderer.render(scene, camera)
      canvas.style.opacity = '1'
    }
    function sync() {
      cancelAnimationFrame(frame)
      if (visible && !document.hidden && !lost)
        frame = requestAnimationFrame(draw)
    }
    const observer = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting
      sync()
    })
    observer.observe(host)
    const resize = new ResizeObserver(() => {
      width = host.clientWidth
      height = host.clientHeight
      renderer.setPixelRatio(
        Math.min(devicePixelRatio, mobile ? 1 : 1.5, 1800 / width),
      )
      renderer.setSize(width, height, false)
    })
    resize.observe(host)
    function move(e: PointerEvent) {
      aim.set(e.clientX / innerWidth - 0.5, e.clientY / innerHeight - 0.5)
    }
    function loss(e: Event) {
      e.preventDefault()
      lost = true
      canvas.style.opacity = '0'
      sync()
    }
    function restore() {
      lost = false
      renderer.shadowMap.needsUpdate = true
      sync()
    }
    window.addEventListener('pointermove', move)
    document.addEventListener('visibilitychange', sync)
    canvas.addEventListener('webglcontextlost', loss)
    canvas.addEventListener('webglcontextrestored', restore)
    return () => {
      observer.disconnect()
      resize.disconnect()
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', move)
      document.removeEventListener('visibilitychange', sync)
      canvas.removeEventListener('webglcontextlost', loss)
      canvas.removeEventListener('webglcontextrestored', restore)
      scene.traverse((o) => {
        if (o instanceof T.Mesh || o instanceof T.Points) {
          o.geometry.dispose()
          o.material.dispose()
        }
      })
      produce.dispose()
      sun.shadow.dispose()
      blocks.dispose()
      textures.forEach((t) => t.dispose())
      renderer.dispose()
    }
  }, [progress, s, graph, zh])
  return <canvas ref={ref} aria-hidden="true" />
}

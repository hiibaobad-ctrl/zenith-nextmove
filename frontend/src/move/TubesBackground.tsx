import { useEffect, useRef } from 'react'
import {
  CylinderGeometry,
  Mesh,
  OrthographicCamera,
  Scene,
  ShaderMaterial,
  Vector2,
  WebGLRenderer,
} from 'three'

// Bend the cylinder rings in the vertex shader, keeping all mesh buffers static.
const vertexShader = `
uniform float clock, strand;
uniform vec2 pointer;
varying vec3 n;
varying float phase;
void main(){
 float u=position.y;
 float t=clock*.18;
 float k=strand*.16;
 float f=exp(-3.*pow(abs(u-pointer.x),2.));
 float wave=3.2*u+t+k;
 float y=-.54+.42*sin(wave)+.16*sin(5.*u-t+k)+.078*strand;
 y+=f*(pointer.y*.22+.1*sin(t+k));
 float slope=1.344*cos(wave)+.8*cos(5.*u-t+k);
 vec2 side=normalize(vec2(slope,-1.));
 vec2 xy=vec2(u,y)+side*position.x;
 n=vec3(side*normal.x,normal.z);
 phase=k+u*3.-t;
 gl_Position=projectionMatrix*modelViewMatrix*vec4(xy,.28*cos(wave)+position.z,1.);
}`
const fragmentShader = `
uniform float strand;
varying vec3 n;
varying float phase;
void main(){
 vec3 base=strand==2.?vec3(1.,.682,.502):mix(vec3(.14,.34,.52),vec3(.412,.851,.761),.5+.5*cos(phase));
 float light=max(0.,dot(normalize(n),normalize(vec3(-.25,.85,.48))));
 gl_FragColor=vec4(base*(.14+.56*light+.3*pow(light,14.)),1.);
}`
export default function TubesBackground() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current!
    const parent = canvas.parentElement!.parentElement!
    const gl = canvas.getContext('webgl2', { alpha: true, antialias: false })
    if (!gl) return
    let renderer: WebGLRenderer
    try {
      renderer = new WebGLRenderer({ canvas, context: gl, alpha: true })
    } catch {
      return
    }
    const scene = new Scene(),
      camera = new OrthographicCamera(-1, 1, 1, -1, 0.1, 10)
    camera.position.z = 3
    const mobile = parent.clientWidth < 760
    const geometry = new CylinderGeometry(
      0.027,
      0.027,
      2.6,
      mobile ? 8 : 16,
      mobile ? 64 : 144,
      true,
    )
    const target = new Vector2(),
      pointer = new Vector2()
    const clock = { value: 0 }
    const materials = (mobile ? [-2, 0, 2] : [-3, -2, -1, 0, 1, 2, 3]).map(
      (strand) => {
        const material = new ShaderMaterial({
          vertexShader,
          fragmentShader,
          uniforms: {
            strand: { value: strand },
            pointer: { value: pointer },
            clock,
          },
        })
        scene.add(new Mesh(geometry, material))
        return material
      },
    )
    let visible = false,
      lost = false,
      frame = 0,
      last = 0
    function draw(now: number) {
      frame = requestAnimationFrame(draw)
      if (now - last < (mobile ? 40 : 32)) return
      clock.value += Math.min(now - last, 60) / 1000
      last = now
      pointer.lerp(target, 0.075)
      renderer.render(scene, camera)
    }
    function sync() {
      cancelAnimationFrame(frame)
      if (visible && !document.hidden && !lost)
        frame = requestAnimationFrame(draw)
    }
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      sync()
    })
    observer.observe(parent)
    const resize = new ResizeObserver(() => {
      renderer.setPixelRatio(
        Math.min(
          window.devicePixelRatio,
          mobile ? 1 : 1.35,
          1800 / parent.clientWidth,
        ),
      )
      renderer.setSize(parent.clientWidth, parent.clientHeight, false)
    })
    resize.observe(parent)
    function move(e: PointerEvent) {
      const box = parent.getBoundingClientRect()
      target.set(
        ((e.clientX - box.left) / box.width) * 2 - 1,
        1 - ((e.clientY - box.top) / box.height) * 2,
      )
    }
    function loss(e: Event) {
      e.preventDefault()
      lost = true
      sync()
    }
    function restore() {
      lost = false
      sync()
    }
    canvas.addEventListener('webglcontextlost', loss)
    canvas.addEventListener('webglcontextrestored', restore)
    document.addEventListener('visibilitychange', sync)
    parent.addEventListener('pointermove', move)
    return () => {
      observer.disconnect()
      resize.disconnect()
      cancelAnimationFrame(frame)
      parent.removeEventListener('pointermove', move)
      document.removeEventListener('visibilitychange', sync)
      canvas.removeEventListener('webglcontextlost', loss)
      canvas.removeEventListener('webglcontextrestored', restore)
      geometry.dispose()
      materials.forEach((m) => m.dispose())
      renderer.dispose()
    }
  }, [])
  return <canvas ref={ref} aria-hidden="true" />
}

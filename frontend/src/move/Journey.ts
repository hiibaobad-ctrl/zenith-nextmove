import * as T from 'three'
import type { EvidenceGraph } from '../types/contracts'

export function deliveryVan() {
  const van = new T.Group()
  const cube = new T.BoxGeometry()
  function part(
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    color: number,
  ) {
    const mesh = new T.Mesh(
      cube,
      new T.MeshStandardMaterial({ color, roughness: 0.3 }),
    )
    mesh.scale.set(w, h, d)
    mesh.position.set(x, y, z)
    van.add(mesh)
  }
  part(0, 0.19, 0, 1.55, 0.17, 0.72, 0x102538)
  part(-0.25, 0.57, 0, 1.02, 0.77, 0.75, 0xf2ede0)
  part(0.54, 0.37, 0, 0.56, 0.35, 0.71, 0x129c9d)
  part(0.49, 0.65, 0, 0.43, 0.32, 0.68, 0x09223a)
  part(0.47, 0.84, 0, 0.51, 0.08, 0.74, 0x68e6df)
  for (const side of [-1, 1]) {
    part(-0.25, 0.4, side * 0.379, 1, 0.115, 0.015, 0xd98c38)
    part(0.83, 0.36, side * 0.24, 0.04, 0.09, 0.14, 0xffedba)
    part(-0.765, 0.36, side * 0.28, 0.025, 0.13, 0.1, 0xff5622)
    for (const x of [-0.5, 0.5]) {
      const tire = new T.Mesh(
        new T.CylinderGeometry(0.17, 0.17, 0.12, 16),
        new T.MeshStandardMaterial({ color: 0x09121e }),
      )
      tire.rotation.x = Math.PI / 2
      tire.position.set(x, 0.16, side * 0.35)
      van.add(tire)
      const hub = new T.Mesh(
        new T.CylinderGeometry(0.085, 0.085, 0.13, 16),
        new T.MeshStandardMaterial({ color: 0x839bb2 }),
      )
      hub.rotation.x = Math.PI / 2
      hub.position.copy(tire.position)
      van.add(hub)
    }
  }
  return van
}
const layout: Record<string, number[]> = {
  historical: [-5, 4, -4],
  model: [0, 4, -5],
  assumptions: [5, 4, -4],
  receiver_forecast: [-4, 4, -1.6],
  source_forecast: [0, 4, -2],
  receiver_uncertainty: [-5, 4, 1],
  source_uncertainty: [-1, 4, 0.4],
  scenarios: [2, 4, 0.4],
  strategies: [5, 4, 1],
  objective: [5, 4, 4],
  verification: [2, 4, 4],
  decision: [-1, 4, 4],
  review: [-5, 4, 5],
}
export function evidenceLayer(graph: EvidenceGraph, host: HTMLElement) {
  const group = new T.Group()
  const dots = new Map<string, T.Mesh>()
  const buttons = Array.from(host.querySelectorAll<HTMLElement>('[data-node]'))
  for (const node of graph.nodes) {
    const xyz = layout[node.id]
    if (!xyz) continue
    const dot = new T.Mesh(
      new T.SphereGeometry(0.14, 16, 12),
      new T.MeshBasicMaterial({
        color: node.id === 'review' ? 0xffbb72 : 0x86ffff,
      }),
    )
    dot.position.fromArray(xyz)
    dots.set(node.id, dot)
    group.add(dot)
  }
  for (const edge of graph.edges) {
    const a = dots.get(edge.source),
      b = dots.get(edge.target)
    if (!a || !b) continue
    const middle = a.position.clone().lerp(b.position, 0.5)
    middle.y += a.position.distanceTo(b.position) * 0.22
    const line = new T.Mesh(
      new T.TubeGeometry(
        new T.QuadraticBezierCurve3(a.position, middle, b.position),
        24,
        0.022,
        5,
        false,
      ),
      new T.MeshBasicMaterial({
        color: 0x5befff,
        transparent: true,
        opacity: 0.86,
      }),
    )
    group.add(line)
  }
  const screen = new T.Vector3()
  return {
    group,
    update(camera: T.Camera, amount: number) {
      group.visible = amount > 0.01
      group.position.y = (amount - 1) * 5
      if (!group.visible) return
      group.updateMatrixWorld()
      camera.updateMatrixWorld()
      for (const button of buttons) {
        const dot = dots.get(button.dataset.node!)
        if (!dot) continue
        dot.getWorldPosition(screen).project(camera)
        button.style.left = (screen.x + 1) * 50 + '%'
        button.style.top = (1 - screen.y) * 50 + '%'
      }
    },
  }
}

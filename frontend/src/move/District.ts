import * as T from 'three'
type Box = (
  x: number,
  y: number,
  z: number,
  w: number,
  h: number,
  d: number,
  color: string,
) => void
// Architectural context only. The buildings and merchandise do not encode quantities.
export function district(scene: T.Scene, box: Box) {
  const stone = '#21354e',
    trim = '#415872'
  const orbs = new T.InstancedMesh(
    new T.IcosahedronGeometry(1, 1),
    new T.MeshStandardMaterial({ roughness: 0.54 }),
    900,
  )
  const m = new T.Matrix4()
  let index = 0
  function round(
    x: number,
    y: number,
    z: number,
    r: number,
    color: string,
    h = 1,
  ) {
    orbs.setMatrixAt(index, m.makeScale(r, r * h, r).setPosition(x, y, z))
    orbs.setColorAt(index++, new T.Color(color))
  }
  for (const [x, z] of [
    [-3.5, 2],
    [3.5, -2],
  ]) {
    box(x, -0.44, z + 0.28, 6.65, 0.24, 5.55, stone)
    for (let i = -5; i <= 5; i++) {
      box(x + i * 0.58, -0.304, z + 2.65, 0.56, 0.04, 0.68, trim)
      box(x + i * 0.58, -0.29, z + 3.03, 0.56, 0.06, 0.07, '#71869b')
    }
    for (const side of [-1, 1]) {
      const a = x + side * 3.08
      for (const k of [-1.7, 1.68]) {
        box(a, 0.72, z + k, 0.045, 2.1, 0.045, trim)
        box(a, 1.82, z + k, 0.24, 0.09, 0.24, '#98edff')
      }
      for (let j = 0; j < 3; j++) {
        box(a, -0.12, z - 0.86 + j * 0.82, 0.4, 0.36, 0.72, stone)
        round(a, 0.19, z - 0.86 + j * 0.82, 0.31, '#21675e', 1.35)
      }
    }
    for (let j = 0; j < 5; j++)
      box(x - 1.16 + j * 0.58, -0.525, z + 3.87, 0.32, 0.02, 1.14, '#627995')
  }
  for (let i = -18; i <= 18; i++) {
    box(i, -0.527, 6.96, 0.51, 0.014, 0.04, '#839aba')
    box(i, -0.527, -5.85, 0.54, 0.014, 0.04, '#6985a6')
    box(7.67, -0.527, i, 0.04, 0.014, 0.5, '#7297be')
  }
  for (let j = 0; j < 3; j++)
    for (let i = -8; i <= 8; i++) {
      const x = i * 3.6,
        z = -9 - j * 3.3,
        h = 1.1 + Math.abs(Math.sin(i * 23 + j * 8)) * 3.6 + j
      box(x, h / 2 - 0.54, z, 3.27, h, 2.98, '#0e203a')
      box(x, h - 0.5, z, 3.35, 0.08, 3, '#193450')
      box(x - 0.5, h - 0.26, z, 1, 0.42, 0.78, '#142b44')
      for (let k = 0; k < Math.floor(h); k++)
        for (let l = -2; l <= 2; l++)
          if ((i + k + l + j) % 3 !== 0)
            box(
              x + l * 0.56,
              k + 0.13,
              z + 1.5,
              0.35,
              0.115,
              0.035,
              (k + i + l) % 7 === 0 ? '#947350' : '#264d76',
            )
    }
  for (const side of [-1, 1])
    for (let i = -3; i < 5; i++) {
      const x = side * 10.6,
        z = i * 3.35,
        h = 1.65 + Math.sin(i) * 0.9
      box(x, h / 2 - 0.54, z, 3.6, h, 3.12, '#0d2139')
      box(x, h - 0.54, z, 3.66, 0.06, 3.16, '#204060')
      for (let k = -2; k <= 2; k++)
        box(
          x - side * 1.81,
          h - 0.94,
          z + k * 0.53,
          0.04,
          0.15,
          0.34,
          '#2b5477',
        )
    }
  orbs.castShadow = orbs.receiveShadow = true
  scene.add(orbs)
  return {
    round,
    finish: () => {
      orbs.count = index
    },
    dispose: () => orbs.dispose(),
  }
}

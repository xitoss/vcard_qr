# Alive profile: where the 3D files come from

## Characters: `chars/*.glb`

- **Pack:** Mini Characters by Kenney, https://kenney.nl/assets/mini-characters
- **Licence:** Creative Commons Zero (CC0 1.0), https://creativecommons.org/publicdomain/zero/1.0/
  Free to use and change, also commercially. No credit is needed, but we give it anyway.
- **Models:** the 12 characters, `male_a` to `male_f` and `female_a` to `female_f`.
- **Changes:** the texture colours are baked into the vertices (`COLOR_0`), and `_CELL` keeps which
  colour area of the texture each vertex came from, so areas can be recoloured in code. Only 6
  moves are kept: idle, walk, sit, emote-yes, holding-both and wheelchair-sit. Textures are removed.

Props, hats, the hijab, the wheelchair and the contact card are made in code from simple shapes
(`assets/js/alive-3d.js`).

## 3D library: `../vendor/three/`

three.js 0.180.0, MIT licence. See `../vendor/three/SOURCE.txt`.

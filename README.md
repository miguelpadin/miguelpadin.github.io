# miguelpadin.github.io

Personal portfolio — [miguelpadin.github.io](https://miguelpadin.github.io/)

## Stack

- [Astro](https://astro.build) v6 + TypeScript
- Tailwind CSS v4
- Native WebGL2 shaders for the interactive hero typography
- Multi-language: EN / ES / GL
- Deployed via GitHub Actions → GitHub Pages on release publish

## Release flow

1. Conventional commits land on `main` via PR
2. release-please opens a version-bump PR (`chore(main): release X.Y.Z`)
3. Merging that PR publishes the GitHub Release, which triggers the Pages deploy

> Releases are created with a PAT (`RELEASE_PLEASE_TOKEN`): releases created
> with the built-in token do not emit the `release:published` event, so the
> deploy would never fire.


## Dev

```sh
pnpm install
pnpm dev          # localhost:4321
pnpm build        # build to ./dist
pnpm preview      # preview build locally
pnpm exec tsc --noEmit  # check TypeScript modules
```

## Hero animation

The name assembles from horizontal ink strokes, responds to pointer movement
with a localized elastic distortion, and breaks into lines on scroll. A small,
deferred WebGL2 shader draws the effect without a 3D library. Textures follow the
HTML glyph positions, line wrapping, and colors, including late-loading fonts.
Pointer-local bevel lighting, a moving specular highlight, and a cool/warm
refracted rim add depth while leaving the resting typography unchanged.

The real HTML name reappears when the pointer effect settles. It is also the
fallback without JavaScript, with reduced motion, or when WebGL fails. The
biography and links never enter the canvas. Reduced-motion changes immediately
restore the text, and touch pointers do not trigger the distortion.

Rendering stops after movement settles, outside the hero, and while the tab is
hidden. Pixel ratio is capped at 1.5. Client navigation releases the shaders,
texture, program, observers, and event listeners.

## Motion across sections

- **Experience:** an accent trace progresses down the career timeline as the
  visitor scrolls, without moving or hiding the job descriptions.
- **Skills:** the active group's rule and background respond to pointer position
  and keyboard focus. Links retain their positions and destinations.
- **Contact:** scrolling fills the outlined heading.
  Pointer movement shifts only link labels, never their hit targets; keyboard
  focus also reveals the arrows.

Section effects use isolated, on-demand clocks and stop outside the viewport or
when the tab is hidden. Live reduced-motion changes remove their listeners and
restore the static presentation. Touch does not trigger pointer distortions.

Browser checks use the existing Python Playwright environment with Chromium:

```sh
pnpm dev --host 127.0.0.1 --port 4329
# In another terminal:
python3 tests/hero-scene.test.py
python3 tests/site-motion.test.py
python3 tests/skills-layout.test.py
node --test tests/hotjar-consent.test.mjs
```

Set `SKILLS_BASE_URL` to test another local server, including `pnpm preview`.
Check mobile, reduced motion, font loading, and client navigation when changing
the effect. Automated visibility tests exercise events; real tab backgrounding
also merits a manual check because headless browsers may keep every tab visible.

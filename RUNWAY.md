# MATTER — The Material Series

MATTER is a fictional digital atelier. Its first runway is a collection of nine material studies: Smoke, Salt, Lacquer, Silk, Chrome, Clay, Glass, Ash, and Velvet.

## Run the site

```sh
npm ci
npm run dev
```

`npm run build` produces a static site in `dist/`. The artwork and fonts are served locally; the site does not need a backend or an external asset service.

Use the runway arrows, look markers, keyboard arrow keys, or a horizontal touch swipe to change looks. On desktop, vertical scrolling moves the Material Index horizontally. On touch devices and with reduced motion enabled, the index becomes a native horizontal list. The motion control pauses the model independently of look selection.

## Rebuild the artwork (optional)

The production WebP files are checked in. They were made in Blender from matching camera passes: a room containing extruded lettering, and a transparent walking sequence. The packing script produces the room, composite poster, thumbnail, and walk atlas for each material. To regenerate them, install Blender 4.x, Pillow, and NumPy:

```sh
export MATTER_WORK=/tmp/matter
mkdir -p "$MATTER_WORK"
curl -fL https://raw.githubusercontent.com/google/fonts/main/ofl/barlowcondensed/BarlowCondensed-Bold.ttf -o "$MATTER_WORK/display.ttf"
curl -fL https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/3dobjs/base.obj -o "$MATTER_WORK/base.obj"
blender -b -P tools/render.py -- room
blender -b -P tools/render.py -- model
python tools/pack.py
```

Add material names after `room`, `model`, or `tools/pack.py` to rebuild only those looks. Set `MATTER_DENOISE=1` for a Blender build with integrated denoising, or set `MATTER_OIDN` to the path of the standalone `oidnDenoise` executable when packing the images.

**Artwork credits:** Scenes, material shaders, wardrobe geometry, and walk cycles were created for MATTER. The model’s head/neck mesh is derived from the [MakeHuman base mesh](https://github.com/makehumancommunity/makehuman/blob/master/makehuman/data/3dobjs/base.obj) (CC0). The extruded lettering uses [Barlow Condensed Bold](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) (SIL Open Font License). The interface uses Inter and IBM Plex Mono via Fontsource.

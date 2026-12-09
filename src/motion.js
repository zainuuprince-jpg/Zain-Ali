import { media } from './materials.js';

const images = new Map();
export function loadImage(url) {
  if (!images.has(url)) {
    const image = new Image();
    image.src = url;
    images.set(url, image.decode().then(() => image, (error) => {
      images.delete(url);
      throw error;
    }));
  }
  return images.get(url);
}

// Each atlas is a transparent sequence from the same camera as its photographed set.
const columns = 4;
const gate = { width: .20, height: .54 };
const stride = 1.04;
const clamp = (value) => Math.min(Math.max(value, 0), 1);

export function createWalker(frame, photo, material, isRunning, startDelay = 0) {
  let layer, sprite, motionFrame, still;
  let disposed = false;
  let preparing = false;
  let elapsed = -startDelay;
  let lastTime;
  let lastStep = -1;
  const count = material.key === 'smoke' ? 16 : 12;
  const rows = count / columns;

  function paint() {
    const time = Math.max(0, elapsed);
    const travel = (.28 + time * .078) % .58 - .28;
    const opacity = clamp((travel + .28) / .07) * clamp((.30 - travel) / .09);
    const step = Math.floor(time / stride * count) % count;
    layer.style.transform = `translate3d(${travel / gate.width * 100}%, ${travel * .09 / gate.height * 100}%, 0)`;
    layer.style.opacity = opacity;
    if (step !== lastStep) {
      const x = (step % columns) / (columns - 1) * 100;
      const y = Math.floor(step / columns) / (rows - 1) * 100;
      sprite.style.backgroundPosition = `${x}% ${y}%`;
      lastStep = step;
    }
  }

  function tick(now) {
    if (lastTime !== undefined) elapsed += Math.min((now - lastTime) / 1000, .065);
    lastTime = now;
    if (elapsed >= 0) paint();
    motionFrame = requestAnimationFrame(tick);
  }

  function refresh() {
    if (disposed) return;
    const shouldWalk = isRunning();
    if (!layer) {
      if (shouldWalk && !preparing) prepare();
      return;
    }
    // When paused before playback, keep the composed poster on screen.
    // After playback has begun, leave the model frozen at its current pose.
    if (shouldWalk && motionFrame === undefined) {
      if (layer.hidden) {
        paint();
        photo.src = still.src;
        layer.hidden = false;
      }
      lastTime = undefined;
      motionFrame = requestAnimationFrame(tick);
    } else if (!shouldWalk && motionFrame !== undefined) {
      cancelAnimationFrame(motionFrame);
      motionFrame = undefined;
    }
  }

  async function prepare() {
    preparing = true;
    try {
      const [room, atlas] = await Promise.all([loadImage(media(material)), loadImage(media(material, 'walk'))]);
      if (disposed) return;
      still = room;
      layer = document.createElement('div');
      layer.className = 'walker';
      layer.hidden = true;
      layer.style.width = `${gate.width * 100}%`;
      layer.style.height = `${gate.height * 100}%`;
      sprite = document.createElement('div');
      sprite.className = 'walker-sprite';
      sprite.style.backgroundImage = `url("${atlas.src}")`;
      sprite.style.backgroundSize = `${columns * 100}% ${rows * 100}%`;
      layer.append(sprite);
      frame.append(layer);
      refresh();
    } catch {
      // Keep the poster visible if motion assets are unavailable.
    } finally {
      preparing = false;
    }
  }

  refresh();

  return { refresh, dispose() {
    disposed = true;
    if (motionFrame !== undefined) cancelAnimationFrame(motionFrame);
  } };
}

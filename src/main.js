import '@fontsource-variable/inter';
import '@fontsource/ibm-plex-mono/latin-400.css';
import './style.css';
import { materials, lookNumber, media } from './materials.js';
import { createWalker, loadImage } from './motion.js';

const $ = (selector, root = document) => root.querySelector(selector);
const runway = $('#runway');
const archive = $('#material-index');
const stage = $('.stage');
const glass = $('.glass');
const status = $('.look');
const progress = $('.look-progress');
const track = $('.archive-track');
const motion = $('.motion-button');
const navLinks = [...document.querySelectorAll('.site-nav a')];
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
const arrow = (symbol) => `<svg aria-hidden="true"><use href="#${symbol}" /></svg>`;

let active = 0;
let requested = 0;
let changing = false;
let isVisible = true;
let playing = !reduceMotion.matches;
let currentSet = $('.set', stage);
let walker;

const progressButtons = materials.map((material, index) => {
  const button = document.createElement('button');
  button.type = 'button';
  button.setAttribute('aria-label', `Look ${lookNumber(index)}: ${material.name}`);
  button.addEventListener('click', () => selectLook(index));
  progress.append(button);
  return button;
});

const cards = materials.map((material, index) => {
  const li = document.createElement('li');
  li.innerHTML = `<button class="material-card" type="button" style="--card-tint:${material.ambient}" aria-label="View look ${lookNumber(index)}: ${material.name}">
    <span class="card-image"><img src="${media(material, 'thumb')}" alt="" width="560" height="280" loading="lazy" decoding="async" /><span class="card-num mono">${lookNumber(index)}</span></span>
    <span class="card-label"><span>${material.name}</span>${arrow('diagonal')}</span>
  </button>`;
  const button = $('.material-card', li);
  button.addEventListener('click', () => {
    goTo(runway);
    selectLook(index);
  });
  track.append(li);
  return button;
});

function updateLook() {
  const material = materials[active];
  $('#look-current').textContent = lookNumber(active);
  $('#look-name').textContent = material.name;
  $('#look-description').textContent = material.description;
  for (const group of [progressButtons, cards]) {
    group.forEach((element, index) => {
      if (index === active) element.setAttribute('aria-current', 'true');
      else element.removeAttribute('aria-current');
    });
  }
}

const allowMotion = () => playing && isVisible && !document.hidden;

function updateMotion() {
  const label = playing ? 'Pause' : 'Play';
  motion.setAttribute('aria-label', `${label} motion`);
  $('span', motion).textContent = `${label} motion`;
  $('use', motion).setAttribute('href', playing ? '#pause' : '#play');
  walker?.refresh();
}

function mountWalker(delay) {
  walker?.dispose();
  const photo = $('.set-image', currentSet);
  currentSet.style.setProperty('--poster', `url("${photo.src}")`);
  walker = createWalker($('.set-frame', currentSet), photo, materials[active], allowMotion, delay);
}

function createSet(material, image) {
  const set = document.createElement('div');
  set.className = 'set';
  set.style.setProperty('--ambient', material.ambient);
  set.style.setProperty('--poster', `url("${image.src}")`);
  set.innerHTML = '<div class="set-bleed"></div><div class="set-frame"></div>';
  image.className = 'set-image';
  image.alt = '';
  $('.set-frame', set).append(image);
  return set;
}

async function wipeTo(nextSet, forward) {
  stage.insertBefore(nextSet, glass);
  if (reduceMotion.matches || !isVisible || !glass.animate) return;
  glass.classList.toggle('is-reversed', !forward);
  glass.hidden = false;
  const width = stage.clientWidth;
  const paneWidth = glass.offsetWidth;
  const direction = forward ? 1 : -1;
  const edge = forward ? 0 : 100;
  const options = { duration: 950, easing: 'cubic-bezier(.72,.02,.25,1)', fill: 'both' };
  const clip = (top, bottom) => ({
    clipPath: `polygon(${edge}% 0, ${edge + direction * top}% 0, ${edge + direction * bottom}% 100%, ${edge}% 100%)`,
  });
  const panePosition = (x) => ({ transform: `translateX(${direction * x}px) scaleX(${direction}) skewX(-8deg)` });
  const wipe = nextSet.animate([clip(-8, -15), clip(116, 109)], options);
  const pane = glass.animate([panePosition(-paneWidth - width * .115), panePosition(-paneWidth + width * 1.125)], options);
  const fade = status.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 390, delay: 135, easing: 'ease', fill: 'forwards' });
  try {
    await Promise.all([wipe.finished, pane.finished]);
  } catch (error) {
    nextSet.remove();
    throw error;
  } finally {
    glass.hidden = true;
    wipe.cancel();
    pane.cancel();
    fade.cancel();
  }
}

function warmNeighbors(index) {
  for (const nearby of [(index + 1) % materials.length, (index + materials.length - 1) % materials.length]) {
    loadImage(media(materials[nearby], 'cover')).catch(() => {});
  }
}

async function selectLook(index) {
  requested = (index + materials.length) % materials.length;
  if (changing || requested === active) return;
  changing = true;
  try {
    while (requested !== active) {
      const next = requested;
      // Decode before the reveal so an uncached room never flashes empty.
      const poster = await loadImage(media(materials[next], 'cover'));
      if (next !== requested) continue;
      const nextSet = createSet(materials[next], poster.cloneNode());
      const forward = (next - active + materials.length) % materials.length <= materials.length / 2;
      await wipeTo(nextSet, forward);
      currentSet.remove();
      currentSet = nextSet;
      active = next;
      updateLook();
      if (!reduceMotion.matches && isVisible) status.animate([{ opacity: 0, transform: 'translateY(3px)' }, { opacity: 1, transform: 'none' }], { duration: 270, easing: 'ease-out' });
      mountWalker(.32);
      warmNeighbors(active);
    }
  } catch {
    // Retain the last intact set; the controls can retry on the next request.
    requested = active;
  } finally {
    changing = false;
  }
}

function goTo(section) {
  if (location.hash !== `#${section.id}`) history.pushState(null, '', `#${section.id}`);
  section.focus({ preventScroll: true });
  section.scrollIntoView({ behavior: reduceMotion.matches ? 'instant' : 'smooth' });
}

for (const link of document.querySelectorAll('a[href="#runway"], a[href="#material-index"]')) {
  link.addEventListener('click', (event) => {
    if (event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    goTo(link.hash === '#runway' ? runway : archive);
  });
}

$('.previous').addEventListener('click', () => selectLook(requested - 1));
$('.next').addEventListener('click', () => selectLook(requested + 1));
motion.addEventListener('click', () => { playing = !playing; updateMotion(); });
reduceMotion.addEventListener('change', (event) => { playing = !event.matches; updateMotion(); });
document.addEventListener('visibilitychange', updateMotion);
document.addEventListener('keydown', (event) => {
  if (!isVisible || event.defaultPrevented || event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || event.target.closest?.('#material-index, input, textarea, [contenteditable]')) return;
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
  event.preventDefault();
  selectLook(requested + (event.key === 'ArrowRight' ? 1 : -1));
});

let swipe;
runway.addEventListener('pointerdown', (event) => {
  if (event.pointerType !== 'touch' || !event.isPrimary || event.target.closest('a, button')) return;
  swipe = { id: event.pointerId, x: event.clientX, y: event.clientY };
});
runway.addEventListener('pointerup', (event) => {
  if (swipe?.id !== event.pointerId) return;
  const dx = event.clientX - swipe.x;
  const dy = event.clientY - swipe.y;
  if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.35) selectLook(requested + (dx < 0 ? 1 : -1));
  swipe = undefined;
});
runway.addEventListener('pointercancel', () => { swipe = undefined; });

new IntersectionObserver(([entry]) => {
  isVisible = entry.isIntersecting;
  walker?.refresh();
}, { threshold: .15 }).observe(runway);

updateLook();
updateMotion();
mountWalker(1.35);
if (document.readyState === 'complete') warmNeighbors(active);
else window.addEventListener('load', () => warmNeighbors(active), { once: true });

// Desktop scrolling trucks the lineup sideways; touch and reduced-motion screens
// use the same, naturally scrollable list without the pinned section.
const panel = $('.archive-panel');
const viewport = $('.archive-viewport');
const meter = $('.archive-meter');
const indexBack = $('.archive-prev');
const indexForward = $('.archive-next');
const stickyViewport = matchMedia('(min-width: 951px) and (min-height: 590px) and (hover: hover) and (prefers-reduced-motion: no-preference)');
let pinned = false;
let distance = 0;
let pinStart = 0;
let archiveOffset = 0;
let meterTravel = 0;
let archiveCurrent = false;
let scrollFrame;

function updateIndex() {
  scrollFrame = undefined;
  if (pinned) viewport.scrollLeft = Math.max(0, Math.min(distance, window.scrollY - pinStart));
  const x = viewport.scrollLeft;
  indexBack.disabled = x < 2;
  indexForward.disabled = x >= distance - 2;
  meter.style.setProperty('--meter-offset', `${distance ? x / distance * meterTravel : 0}px`);
  const inArchive = window.scrollY > archiveOffset - innerHeight * .51;
  if (inArchive !== archiveCurrent) {
    navLinks[Number(archiveCurrent)].removeAttribute('aria-current');
    navLinks[Number(inArchive)].setAttribute('aria-current', 'location');
    archiveCurrent = inArchive;
  }
}

function measureIndex() {
  distance = Math.max(0, viewport.scrollWidth - viewport.clientWidth);
  const header = $('.site-header').offsetHeight;
  pinned = stickyViewport.matches && distance > 0 && panel.offsetHeight < innerHeight - header;
  const top = pinned ? Math.max(header, Math.round((innerHeight - panel.offsetHeight) / 2)) : header;
  archive.classList.toggle('is-sticky', pinned);
  archive.style.setProperty('--archive-top', `${top}px`);
  archive.style.height = pinned ? `${panel.offsetHeight + distance + 1}px` : '';
  archiveOffset = archive.getBoundingClientRect().top + window.scrollY;
  pinStart = Math.round(archiveOffset - top);
  const ruler = meter.clientWidth - 2 * parseFloat(getComputedStyle(meter).paddingLeft);
  const size = Math.max(.065, viewport.clientWidth / viewport.scrollWidth) * ruler;
  meterTravel = ruler - size;
  meter.style.setProperty('--meter-size', `${size}px`);
  scheduleIndex();
}

function scheduleIndex() {
  if (scrollFrame === undefined) scrollFrame = requestAnimationFrame(updateIndex);
}

function browseTo(x, behavior = reduceMotion.matches ? 'instant' : 'smooth') {
  x = Math.max(0, Math.min(distance, x));
  if (pinned) window.scrollTo({ top: pinStart + x, behavior });
  else viewport.scrollTo({ left: x, behavior });
}

function browseStep(direction) {
  const cardWidth = track.firstElementChild.getBoundingClientRect().width;
  const step = cardWidth + parseFloat(getComputedStyle(track).gap);
  browseTo((Math.round(viewport.scrollLeft / step) + direction) * step);
}

indexBack.addEventListener('click', () => browseStep(-1));
indexForward.addEventListener('click', () => browseStep(1));
viewport.addEventListener('focusin', (event) => {
  if (!pinned || !event.target.matches(':focus-visible')) return;
  const card = event.target.closest('.material-card');
  if (!card) return;
  const bounds = card.getBoundingClientRect();
  const inset = parseFloat(getComputedStyle(track).paddingLeft);
  const x = window.scrollY - pinStart;
  // Focusing an overflowed element can scroll its viewport automatically. Keep
  // that native focus position aligned with the pinned vertical scroll range.
  if (Math.abs(x - viewport.scrollLeft) > 2 || bounds.left < 0 || bounds.right > innerWidth) {
    browseTo(card.parentElement.offsetLeft - inset, 'instant');
  }
});

window.addEventListener('scroll', scheduleIndex, { passive: true });
window.addEventListener('resize', measureIndex, { passive: true });
viewport.addEventListener('scroll', () => { if (!pinned) scheduleIndex(); }, { passive: true });
stickyViewport.addEventListener('change', measureIndex);
new ResizeObserver(measureIndex).observe(panel);
measureIndex();

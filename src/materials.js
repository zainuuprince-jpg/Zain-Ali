export const materials = [
  { key: 'smoke', name: 'Smoke', description: 'A study in the shape of air.', ambient: '#241739' },
  { key: 'salt', name: 'Salt', description: 'Crystalline edges. A trace of the sea.', ambient: '#29343c' },
  { key: 'lacquer', name: 'Lacquer', description: 'Colour sealed under a polished skin.', ambient: '#350d19' },
  { key: 'silk', name: 'Silk', description: 'Light, folded into cloth.', ambient: '#392819' },
  { key: 'chrome', name: 'Chrome', description: 'A surface that wears its surroundings.', ambient: '#172532' },
  { key: 'clay', name: 'Clay', description: 'Earth, pressed into form.', ambient: '#402219' },
  { key: 'glass', name: 'Glass', description: 'An edge between presence and absence.', ambient: '#12392d' },
  { key: 'ash', name: 'Ash', description: 'The quiet residue of heat.', ambient: '#222632' },
  { key: 'velvet', name: 'Velvet', description: 'A depth of colour you can almost touch.', ambient: '#34162b' },
];

export const lookNumber = (index) => String(index + 1).padStart(2, '0');
export const media = (material, type = '') => `${import.meta.env.BASE_URL}media/${material.key}${type ? `-${type}` : ''}.webp`;

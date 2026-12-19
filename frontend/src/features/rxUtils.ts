import { DoseSlot } from '../types/api';

export type SlotName = DoseSlot['slot'];
export const SLOTS: SlotName[] = ['morning', 'afternoon', 'evening', 'night'];
export const FOOD_OPTIONS = ['after_food', 'before_food', 'with_food', 'empty_stomach', 'any'] as const;

/** Patient-facing dose time label key, e.g. afternoon -> "After lunch". */
export const doseKey = (slot: string) => `dose_${slot}`;

/** Indian prescription notation: 1-0-1 (three slots) or 1-1-0-1 when an evening dose is used. */
export const dosePattern = (slots: string[] | null | undefined): string => {
  const s = new Set(slots || []);
  if (s.has('evening')) return SLOTS.map((x) => (s.has(x) ? '1' : '0')).join('-');
  return ['morning', 'afternoon', 'night'].map((x) => (s.has(x) ? '1' : '0')).join('-');
};

/** The browser's calendar date as YYYY-MM-DD (not UTC). */
export const localISODate = (d: Date = new Date()): string => {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
};

/** Milliseconds until the next local midnight (plus a small margin). */
export const msUntilMidnight = (now: Date = new Date()): number => {
  const next = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 1);
  return next.getTime() - now.getTime();
};

/** Which slot is current at this local time. */
export const currentSlot = (now: Date = new Date()): SlotName => {
  const h = now.getHours();
  if (h < 11) return 'morning';
  if (h < 16) return 'afternoon';
  if (h < 20) return 'evening';
  return 'night';
};

export interface DraftItem {
  key: string;
  medication_name: string;
  dosage: string;
  frequency: string;
  duration_days: number;
  route: string;
  timing_slots: SlotName[];
  food_timing: string;
  purpose: string;
  side_effects: string;
  precautions: string;
  special_instructions: string;
}

let counter = 0;
export const newKey = () => `d${Date.now().toString(36)}${(counter++).toString(36)}`;

export const blankItem = (): DraftItem => ({
  key: newKey(),
  medication_name: '',
  dosage: '',
  frequency: '',
  duration_days: 5,
  route: 'oral',
  timing_slots: ['morning', 'night'],
  food_timing: 'after_food',
  purpose: '',
  side_effects: '',
  precautions: '',
  special_instructions: '',
});

/** Human frequency text stored with the item, derived from the ticked times. */
export const frequencyFor = (slots: SlotName[]): string => {
  const n = slots.length;
  const pattern = dosePattern(slots);
  if (n === 1) return `Once daily (${pattern})`;
  if (n === 2) return `Twice daily (${pattern})`;
  if (n === 3) return `Thrice daily (${pattern})`;
  return `Four times daily (${pattern})`;
};

/**
 * Parses one quick-entry line, e.g.
 *   "Dolo 650 1-1-0-1 after food 5 days"
 *   "Pantoprazole 40mg 1-0-0 before food x 7d"
 *   "Cetirizine 10 mg night 3 days"
 *   "Dolo 650 3 times morning after lunch after dinner 5 days"
 */
export const parseQuickLine = (line: string): DraftItem | null => {
  let text = ` ${line.trim()} `;
  if (text.trim().length < 2) return null;
  const item = blankItem();
  item.timing_slots = [];
  const lower = () => text.toLowerCase();

  // Duration
  const dur = lower().match(/\b(?:x\s*)?(\d{1,3})\s*(?:days?|d)\b/);
  if (dur) {
    item.duration_days = Math.min(365, Math.max(1, Number(dur[1])));
    text = text.replace(new RegExp(dur[0].replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'), ' ');
  }

  // Food timing
  const foods: [RegExp, string][] = [
    [/\b(after (food|meals?|lunch|dinner|breakfast)|pc)\b/i, 'after_food'],
    [/\b(before (food|meals?|breakfast)|ac)\b/i, 'before_food'],
    [/\bwith (food|meals?)\b/i, 'with_food'],
    [/\b(empty stomach)\b/i, 'empty_stomach'],
  ];
  for (const [re, val] of foods) {
    if (re.test(text)) {
      item.food_timing = val;
      break;
    }
  }

  // 1-0-1 / 1-1-0-1 pattern
  const pat = text.match(/\b([01])\s*-\s*([01])\s*-\s*([01])(?:\s*-\s*([01]))?\b/);
  if (pat) {
    const parts = pat.slice(1).filter((p) => p !== undefined);
    const map: SlotName[] = parts.length === 4 ? SLOTS : ['morning', 'afternoon', 'night'];
    item.timing_slots = map.filter((_, i) => parts[i] === '1');
    text = text.replace(pat[0], ' ');
  } else {
    const l = lower();
    if (/\bmorning|breakfast\b/.test(l)) item.timing_slots.push('morning');
    if (/\b(after lunch|afternoon|noon|lunch)\b/.test(l)) item.timing_slots.push('afternoon');
    if (/\bevening\b/.test(l)) item.timing_slots.push('evening');
    if (/\b(after dinner|night|bedtime|dinner|hs)\b/.test(l)) item.timing_slots.push('night');
    if (!item.timing_slots.length) {
      if (/\b(thrice|three times|3 times|tds|tid)\b/.test(l)) item.timing_slots = ['morning', 'afternoon', 'night'];
      else if (/\b(twice|two times|2 times|bd|bid)\b/.test(l)) item.timing_slots = ['morning', 'night'];
      else if (/\b(four times|4 times|qid)\b/.test(l)) item.timing_slots = [...SLOTS];
      else item.timing_slots = ['morning'];
    }
    item.timing_slots = SLOTS.filter((s) => item.timing_slots.includes(s));
  }

  // Strip timing / frequency words to leave "name strength"
  text = text
    .replace(/\b(after|before|with)\s+(food|meals?|lunch|dinner|breakfast)\b/gi, ' ')
    .replace(/\b(empty stomach|morning|afternoon|noon|evening|night|bedtime|lunch|dinner|breakfast)\b/gi, ' ')
    .replace(/\b(once|twice|thrice|daily|a day|per day|times?|for|and|x|tds|tid|bd|bid|qid|od|hs|pc|ac|\d\s*times)\b/gi, ' ')
    .replace(/[,;]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

  // Strength = first token that starts with a number (and an optional unit)
  const str = text.match(/\b(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units?|%)?)\b/i);
  if (str) {
    item.dosage = str[1].replace(/\s+/g, ' ');
    item.medication_name = text.trim();
  } else {
    item.medication_name = text;
    item.dosage = '1 tablet';
  }
  if (/^\d+(\.\d+)?$/.test(item.dosage)) item.dosage = `${item.dosage} mg`;
  if (item.medication_name.length < 2) return null;
  item.frequency = frequencyFor(item.timing_slots);
  return item;
};

import { Localised } from '../../types/api';

export type Topic = 'purpose' | 'timing' | 'food' | 'duration' | 'missed_dose' | 'stopping';

export interface HeardSpan {
  topic: string;
  value: string;
  start: number;
  end: number;
  text: string;
}

export interface Heard {
  text: string;
  spans: HeardSpan[];
}

export type Severity = 'info' | 'caution' | 'avoid' | 'stop';

export interface SafetyFlag {
  kind: 'allergy' | 'duplicate' | 'drug_drug';
  severity: Severity;
  evidence: 'good' | 'recorded';
  source: { title: string; url: string | null };
  subject: string;
  against: string;
  doctor_message: string;
}

export interface SideEffectLink {
  symptom_log_id: string;
  symptom_key: string;
  symptom: Localised;
  reported_as: string;
  severity: number;
  status: string;
  medicine: string;
  prescription_item_id: string;
  started: string;
  onset: string;
  days_after_start: number;
  listed_by: ('doctor' | 'label')[];
  source: { title: string; url: string } | null;
  naranjo: {
    answers: Record<string, 'yes' | 'no'>;
    score: number;
    band: string;
    items: { key: string; yes: number; no: number; unknown: number }[];
  };
}

export interface PulseReason {
  code: string;
  points: number;
  params: Record<string, any>;
}

export interface Pulse {
  score: number;
  band: 'today' | 'this_week' | 'steady';
  reasons: PulseReason[];
}

export interface PulseRow extends Pulse {
  patient_id: string;
  name: string;
  medical_record_number: string;
  age: number | null;
  sex: string | null;
  district: string | null;
  language: string;
}

export interface Advisory {
  id: string;
  district: string;
  syndrome: string;
  guide_slug: string;
  guide_name: Localised;
  steps: Localised<string[]>;
  published_by: string | null;
  created_at: string;
}

export interface CareLoop {
  side_effects: SideEffectLink[];
  pulse?: Pulse;
}

export interface MyCareLoop extends CareLoop {
  last_check_in: { symptom: string; at: string } | null;
  last_reply: { symptom: string; text: string; at: string; doctor: string | null } | null;
  waiting_for_reply: number;
  advisories: Advisory[];
}

export interface RadarCell {
  district: string;
  syndrome: 'fever' | 'stomach' | 'respiratory';
  current: number | null;
  weekly_usual: number | null;
  threshold: number | null;
  ratio: number | null;
  status: 'rising' | 'usual' | 'hidden';
  weeks: (number | null)[];
}

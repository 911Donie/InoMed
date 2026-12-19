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

export interface TopicResult {
  topic: Topic;
  critical: boolean;
  status: 'open' | 'understood' | 'reteach' | 'retaught' | 'needs_help';
  via: 'voice' | 'ai' | 'question' | null;
  first_said: Localised | null;
  teach: Localised | null;
}

export interface TeachBackSession {
  id: string;
  prescription_item_id: string;
  medicine: string;
  dosage: string;
  status: 'requested' | 'in_progress' | 'completed';
  said: Heard | null;
  topics: TopicResult[];
  next_question: { topic: Topic; critical: boolean; question: Localised; options: { id: string; label: Localised }[] } | null;
  first_try_percent: number | null;
  final_percent: number | null;
  needs_attention: boolean;
  completed_at: string | null;
  answered?: Topic;
  correct?: boolean;
  /** Set when an AI engine understood something the rules did not */
  engine?: string | null;
}

export interface Understanding {
  prescription_item_id: string;
  medicine: string;
  dosage: string;
  instruction: Localised;
  state: 'due' | 'requested' | 'done';
  last: TeachBackSession | null;
}

export type Severity = 'info' | 'caution' | 'avoid' | 'stop';

export interface SafetyFlag {
  kind: 'remedy_drug' | 'remedy_condition' | 'allergy' | 'duplicate' | 'drug_drug';
  severity: Severity;
  evidence: 'good' | 'limited' | 'case_report' | 'recorded';
  source: { title: string; url: string | null };
  subject: string;
  against: string;
  patient_message: Localised | null;
  doctor_message: string;
}

export interface Remedy {
  id: string;
  name: string;
  known_as: Localised | null;
  how_taken: string | null;
  status: 'active' | 'stopped';
  created_at: string;
  flags: SafetyFlag[];
  severity: Severity | null;
  doctors_notified?: number;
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
  understanding: Understanding[];
  remedies: Remedy[];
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
  guide: { slug: string; name: Localised; status: string } | null;
}

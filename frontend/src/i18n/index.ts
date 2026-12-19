import { Dictionary } from './types';
import { adminStrings } from './admin';
import { authStrings } from './auth';
import { doctorStrings } from './doctor';
import { hospitalStrings } from './hospital';
import { layoutStrings } from './layout';
import { featuresStrings } from './features';
import { patientStrings } from './patient';
import { careLoopStrings } from './careloop';
import { rehearsalStrings } from './rehearsal';
import { careStrings } from './care';
import { scheduleStrings } from './schedule';

export type { Dictionary, Entry } from './types';

export const SCREEN_STRINGS: Dictionary = {
  ...layoutStrings,
  ...authStrings,
  ...patientStrings,
  ...doctorStrings,
  ...hospitalStrings,
  ...adminStrings,
  ...featuresStrings,
  ...careLoopStrings,
  ...rehearsalStrings,
  ...careStrings,
  ...scheduleStrings,
};

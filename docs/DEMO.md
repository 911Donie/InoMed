# MediBridge demo script

About seven minutes for everything, two browser tabs at most. Every step also works from the **Demo guide** button at the bottom right of the app, which signs you in to the right account.

## Before you go on stage

1. Stop the backend, delete `backend/unifiedcare_dev.db`, run `python -m app.seed` in the `backend` folder, and start the backend again. The app starts empty without that command. The demo data is dated relative to the day it is created, so a fresh database makes every date recent.
2. Use Chrome or Edge and allow the microphone. Chrome may send speech to its own online service, so you need internet for the microphone. Every box also accepts typing, so a noisy hall or bad Wi-Fi does not stop you.
3. Open the landing page signed out, in English.
4. If you want to show an AI engine, sign in as the administrator, open **AI engine**, paste your key and press **Save and test**. Do this before the demo so the key is never on the big screen. Everything except photo reading and describing your day aloud works without it.

**Only three minutes?** Show step 7, then step 1, then step 4.

## The story

**One line to open with:** "The doctor explained it. Did the patient understand it?"

| # | Screen | Do | Say |
|---|---|---|---|
| 0 | Landing page | Ask a judge to play the patient and say how they would take the medicine, in any of the three languages. Or press the first example. | "The app highlights what it understood in their own words, and corrects only what was wrong." |
| 1 | Patient, Say it back | Say "at night before food". Answer the questions. Get one wrong on purpose. | "This is teach-back, a method nurses already use. Here it happens after every prescription." |
| 2 | Patient, Home remedies | Choose liquorice (athimadhuram). | "It is a common cough remedy, and it raises blood pressure. She takes a blood pressure tablet. The rule shows its source." |
| 3 | Patient, How I feel | Say "dizzy since yesterday, 6 out of 10". | "Dizziness is a known effect of this tablet and began six days after it. The app says so, and tells her not to stop on her own." |
| 4 | Doctor, Care Pulse | Show the list, then Ananya's reasons. Open the Naranjo scale. | "The doctor sees whom to call first, and every reason. Nothing is a black box." |
| 5 | Doctor, Prescriptions | Type Amoxicillin, 500 mg. Then Simvastatin, 40 mg. | "The allergy, the other medicine and the home remedy are all checked while typing. Overriding an allergy needs a reason, and it is logged." |
| 6 | Doctor, District radar | Choose Coimbatore. Send the prevention steps. | "The same check-ins, with names removed, show a fever rise. One click sends doctor-approved steps to that district." |

| 7 | Doctor, Prescriptions | Choose Ananya. Type Telmisartan, 40 mg. Point at 5 of 30. Press **Use this time**. Then open **Practise explaining it** and use one hard word. | "Everyone writes 'morning, after food'. Ananya leaves for work before five and eats at half past ten, where she cannot take a tablet. We find that out before signing, not after two weeks of missed doses. Same medicine, same dose, 30 of 30." |
| 7b | Same screen, Farida | Type Glimepiride, 1 mg, 90 days. | "Ramadan falls inside this course. This medicine is risky while fasting, so the app warns the doctor weeks ahead and does not offer a new time by itself." |
| 8 | Admin, AI engine | Show the three engines and the switches. | "The hospital picks Claude, OpenAI, Gemini or none. AI helps us listen. It never decides whether a dose is safe." |

Close by switching the language to Tamil on the patient's home page: the advisory from step 6 is there.

## Questions judges ask

**Is this just an AI wrapper?** No. Set the engine to built-in rules and repeat the demo: the rehearsal, the checks and the call list are unchanged. They run on rules you can read in `backend/app/care/`. AI adds three things: it understands words the rules miss, reads photos of strips and plays the simulated patient more freely.

**What if the AI makes something up?** In say-it-back and check-ins it must quote the patient's exact words, or its finding is dropped. It never grades, sets urgency or checks safety. A label it reads from a photo is shown to the patient to correct.

**What is new here?** Teach-back, the Naranjo scale and interaction checkers all exist. We found teach-back apps, but did not find one that checks a patient's own spoken words in Tamil and Hindi against the signed prescription, and connects that with home remedies and side effects in one list for the doctor. We also did not find a tool that plays an unsigned prescription through the patient's own working days and fasts and then checks itself against the doses taken. Say "we did not find", not "first in the world": our search was short.

**Does it work?** Reviews of teach-back report better understanding, though the studies vary in quality. MediBridge itself has not been tested with patients. The next step would be a small pilot: compare how many patients can correctly describe their medicine after one week, with and without Say it back.

**Does a dose that does not fit really get missed more often?** That is the claim to test, and the app has a page for it: **Rehearsal check**. Today it holds invented patients, so do not quote its percentages as a result.

**Is the Care Pulse score validated?** No, and the screen says so. It is a list of points that orders calls. Each point has a visible reason.

**Can it harm someone?** It never diagnoses and never tells a patient to stop a prescribed medicine. Emergencies are sent to 108 / 112. A remedy it does not know is reported as unknown, not as safe.

**Is the district data real?** No. The counts are synthetic and labelled. Groups with fewer than five reports are never shown.

**What about privacy?** MediBridge receives text, not audio. Doctors see only patients they care for or who gave consent, and opening a patient's care view is logged where the patient can see it. District counts hold no patient identifier. Text goes to an AI company only if the administrator turned an engine on and the patient agreed, and names and numbers are removed first.

## Known limits

- The rehearsal knows an ordinary day, not shift work that changes every week. Fasting hours are fixed at 5:00 to 18:30, and Ramadan dates are expected ones.
- Medicine rules for food, fasting and spacing cover common medicines only and need a pharmacist's review.
- The strip check compares names, strength and expiry date. It cannot tell whether a medicine is genuine.
- The remedy list covers ten remedies. A pharmacist should review and extend it before real use.
- The parser understands common ways of giving times, food and duration. If it misses something, it asks a question instead of guessing.
- The Tamil and Hindi text was not reviewed by a native-speaking clinician.
- Voices for reading aloud depend on the device. The sentence is always shown as text too.

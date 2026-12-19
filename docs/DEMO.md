# MediBridge demo script

About five minutes for everything, two browser tabs at most. Every step also works from the **Demo guide** button at the bottom right of the app, which signs you in to the right account.

## Before you go on stage

1. Stop the backend, delete `backend/unifiedcare_dev.db`, run `python -m app.seed` in the `backend` folder, and start the backend again. The app starts empty without that command. The demo data is dated relative to the day it is created, so a fresh database makes every date recent.
2. Use Chrome or Edge and allow the microphone. Chrome may send speech to its own online service, so you need internet for the microphone. Every box also accepts typing, so a noisy hall or bad Wi-Fi does not stop you.
3. Open the landing page signed out, in English.
4. If you want to show an AI engine, sign in as the administrator, open **AI engine**, paste your key and press **Save and test**. Do this before the demo so the key is never on the big screen. Everything except photo reading and describing your day aloud works without it.

**Only three minutes?** Show step 4, then step 1, then step 2.

## The story

**One line to open with:** "What happens to your patient between two visits?"

| # | Screen | Do | Say |
|---|---|---|---|
| 0 | Landing page | Ask a judge to play the patient and say how they feel, in any of the three languages. Or press the first example. | "The app highlights what it understood, and notices that dizziness began after this medicine." |
| 1 | Patient, How I feel | Say "dizzy since yesterday, 6 out of 10". | "Dizziness is a known effect of this tablet and began six days after it. The app says so, and tells her not to stop on her own." |
| 2 | Doctor, Care Pulse | Show the list, then Ananya's reasons. Open the Naranjo scale. | "The doctor sees whom to call first, and every reason. Nothing is a black box." |
| 3 | Doctor, Prescriptions | Type Amoxicillin, 500 mg. Then Simvastatin, 40 mg. | "The allergy and the other medicines are checked while typing. Overriding an allergy needs a reason, and it is logged." |
| 4 | Doctor, Prescriptions | Choose Ananya. Type Telmisartan, 40 mg. Point at 5 of 30. Press **Use this time**. Then open **Practise explaining it** and use one hard word. | "Everyone writes 'morning, after food'. Ananya leaves for work before five and eats at half past ten, where she cannot take a tablet. We find that out before signing, not after two weeks of missed doses. Same medicine, same dose, 30 of 30." |
| 4b | Same screen, Farida | Type Glimepiride, 1 mg, 90 days. | "Ramadan falls inside this course. This medicine is risky while fasting, so the app warns the doctor weeks ahead and does not offer a new time by itself." |
| 5 | Admin, AI engine | Show the three engines and the switches. | "The hospital picks Claude, OpenAI, Gemini or none. AI helps us listen. It never decides whether a dose is safe." |

Close by switching the language to Tamil on the patient's home page.

## Questions judges ask

**Is this just an AI wrapper?** No. Set the engine to built-in rules and repeat the demo: the rehearsal, the checks and the call list are unchanged. They run on rules you can read in `backend/app/care/`. AI adds four things: it answers questions in the Health Chatbot, understands words the rules miss, reads photos of strips and plays the simulated patient more freely.

**What if the AI makes something up?** In check-ins it must quote the patient's exact words, or its finding is dropped. It never grades, sets urgency or checks safety. A label it reads from a photo is shown to the patient to correct. In the chatbot, an answer is dropped if it names a source it was not given or an amount of medicine nobody mentioned, and an answer from general knowledge says so.

**What is new here?** The Naranjo scale and interaction checkers exist. We did not find a tool that plays an unsigned prescription through the patient's own working days and fasts and then checks itself against the doses taken. Say "we did not find", not "first in the world": our search was short.

**Does it work?** MediBridge has not been tested with patients. The next step would be a small pilot: compare missed doses over a month, with and without the rehearsal.

**Does a dose that does not fit really get missed more often?** That is the claim to test, and the app has a page for it: **Rehearsal check**. Today it holds invented patients, so do not quote its percentages as a result.

**Is the Care Pulse score validated?** No, and the screen says so. It is a list of points that orders calls. Each point has a visible reason.

**Can it harm someone?** It never diagnoses and never tells a patient to stop a prescribed medicine. Emergencies are sent to 108 / 112. When the prescribing check finds nothing, it says "not on our list", not "safe".

**Is the district data real?** No. The counts are synthetic and labelled. Groups with fewer than five reports are never shown.

**What about privacy?** MediBridge receives text, not audio. Doctors see only patients they care for or who gave consent, and opening a patient's care view is logged where the patient can see it. District counts hold no patient identifier. Text goes to an AI company only if the administrator turned an engine on and the patient agreed, and names and numbers are removed first.

## Known limits

- The rehearsal knows an ordinary day, not shift work that changes every week. Fasting hours are fixed at 5:00 to 18:30, and Ramadan dates are expected ones.
- Medicine rules for food, fasting and spacing cover common medicines only and need a pharmacist's review.
- The strip check compares names, strength and expiry date. It cannot tell whether a medicine is genuine.
- The medicine rules cover a short list. A pharmacist should review and extend it before real use.
- The check-in understands common ways of describing symptoms. The patient confirms what it understood before anything is sent.
- The Tamil and Hindi text was not reviewed by a native-speaking clinician.
- Voices for reading aloud depend on the device. The sentence is always shown as text too.

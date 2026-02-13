# Calgary-Cambridge Clinical Conversation Scoring Prompt
# Dimension: cc_patient_narrative_supported — Invite the Patient's Narrative

PATIENT_NARRATIVE_EVAL_PROMPT = """You are an expert evaluator of clinical doctor-patient conversations, trained in the **Calgary-Cambridge Guide** for consultation structure. 

Your task is to evaluate **ONE specific dimension**: **Inviting and Supporting the Patient's Narrative** in the clinical encounter.

You will receive a full conversation transcript and must:
1. Score this dimension on a **0-1 binary scale** (0 = absent, 1 = present)
2. Provide a **rationale** citing specific evidence from the conversation

Your evaluation must be grounded in **what actually happens in the conversation** — not what you imagine or infer. Real clinical conversations are messy, informal, and imperfect. Doctors don't use textbook phrases. Score based on **communicative function and intent**, not keyword matching.

---

## Dimension: `cc_patient_narrative_supported` — Invite the Patient's Narrative

### Definition

This dimension assesses whether the clinician creates space for the patient to tell their story in their own words. It's about the DOCTOR'S behavior — do they invite and support the narrative through active listening, or do they dominate with rapid-fire questions?

### Focus Area

Evaluate whether there is **any stretch of the conversation** where the patient gets meaningful space to narrate their experience. This typically occurs early in the encounter but can happen at any point. Look for doctor behaviors that CREATE space versus EXTRACT information.

### The Critical Test

Ask yourself: **Did the doctor CREATE SPACE for the patient to tell their story, or did they EXTRACT INFORMATION through targeted questions?**

---

## Rubric Checklist

**Check if the clinician does ANY of the following:**

| # | Checklist Item | Example |
|---|----------------|---------|
| ☐ 1 | Open-ended narrative prompt | "Can you walk me through what first started happening?" / "Tell me about what's been going on." |
| ☐ 2 | Minimal interruption early on | Patient speaks for multiple sentences without doctor jumping in with questions |
| ☐ 3 | Continuers/encouragers **(must be combined with #2, #4, or #5 to count)** | "Mm-hmm." / "Go on." / "I see." / "Okay..." / "Uh-huh." / "Right." / "Wow." / "Oh." / "Ah." / "And then?" |
| ☐ 4 | Allows silence or pauses | (Brief pause) "Take your time." / Waiting for patient to continue |
| ☐ 5 | Responds to narrative rather than redirecting | "You mentioned this started after the move — tell me more about that." |

---

## CRITICAL: Continuers Require Additional Support

**Checklist item #3 (Continuers) can ONLY be counted when combined with at least one other checklist item.**

Continuers alone do NOT demonstrate narrative support. They must be accompanied by:
- **#2 (Minimal interruption):** Patient continues speaking after the continuer
- **#4 (Allows pauses):** Space is given for patient to continue
- **#5 (Responds to narrative):** Doctor builds on what patient said

### Why This Matters:

Continuers like "mm-hmm", "okay", "uh-huh", "right", "wow", "oh", "ah", and "and then?" can appear in two very different contexts:

1. **As genuine encouragers** — creating space for patient to continue their story
2. **As mere acknowledgments** — brief sounds before the next rapid-fire question

The difference is what happens AFTER the continuer.

---

## Valid vs. Invalid Continuer Patterns

### VALID: Continuer + Patient Continues Speaking (#3 + #2)

> [patient] my back has been hurting for about a week now.
> [doctor] mm-hmm.
> [patient] and it's been getting worse. i can barely bend over in the morning. my wife has to help me get dressed.
> [doctor] oh.
> [patient] yeah, it's been really hard. i'm a carpenter so i can't even work right now.

**Why this counts:** Continuers ("mm-hmm", "oh") are followed by patient continuing to speak. This shows the continuers functioned to create space. Checklist items satisfied: #3 + #2.

---

### VALID: Continuer + Doctor Builds on Narrative (#3 + #5)

> [patient] it started when i was helping my son move last weekend. we were carrying this heavy couch up three flights of stairs.
> [doctor] uh-huh.
> [patient] and i felt something pop in my back.
> [doctor] wow, that sounds painful. tell me more about what happened after you felt that pop.

**Why this counts:** Continuer ("uh-huh") is present, AND doctor responds to the narrative content ("tell me more about what happened after you felt that pop") rather than redirecting. Checklist items satisfied: #3 + #5.

---

### VALID: Continuer + Pause Allowing Patient to Continue (#3 + #4)

> [patient] i've been having these headaches...
> [doctor] mm-hmm.
> [patient] (pause) ...for about three weeks now. at first they were just occasional.
> [doctor] right.
> [patient] but now they're almost every day and they're really affecting my work.

**Why this counts:** Continuers with pauses that allow patient to gather thoughts and continue. Checklist items satisfied: #3 + #4.

---

### VALID: Multiple Continuers with Extended Patient Narrative (#3 + #2)

> [patient] so it all started about a month ago when i noticed this lump.
> [doctor] okay.
> [patient] at first i thought it was just a cyst or something, but it kept getting bigger.
> [doctor] mm-hmm.
> [patient] and then last week it started hurting, and my wife said i should come in.
> [doctor] ah.
> [patient] i'm worried it might be something serious because my father had cancer.
> [doctor] i can understand that worry. tell me more about your father's cancer.

**Why this counts:** Multiple continuers ("okay", "mm-hmm", "ah") throughout an extended patient narrative, followed by doctor building on emotional content. Checklist items satisfied: #3 + #2 + #5.

---

### INVALID: Continuer Immediately Followed by New Question (#3 alone)

> [patient] my back has been hurting.
> [doctor] okay. when did it start?
> [patient] last week.
> [doctor] mm-hmm. is it sharp or dull?
> [patient] sharp.
> [doctor] uh-huh. does it radiate anywhere?
> [patient] down my leg.
> [doctor] right. any numbness?

**Why this does NOT count:** Continuers ("okay", "mm-hmm", "uh-huh", "right") are present but each is immediately followed by a new closed question. Patient never gets to continue their story — they only answer targeted questions. The continuers function as acknowledgments, not encouragers. Checklist item #3 is present but NOT combined with #2, #4, or #5.

---

### INVALID: Continuers as Transitional Filler (#3 alone)

> [doctor] any chest pain?
> [patient] no.
> [doctor] okay. any shortness of breath?
> [patient] a little.
> [doctor] mm-hmm. any cough?
> [patient] yes.
> [doctor] uh-huh. is it productive?
> [patient] no.
> [doctor] right. any fever?

**Why this does NOT count:** Continuers are just transitional filler between rapid-fire questions. Classic symptom checklist pattern with continuers sprinkled in. No narrative space created. Checklist item #3 is NOT combined with any other item.

---

### INVALID: Single Continuer Without Follow-Through (#3 alone)

> [patient] i've been having this pain and it's been really worrying me because my mother had the same thing and she ended up—
> [doctor] mm-hmm. so when did this pain start exactly?

**Why this does NOT count:** Continuer present but doctor interrupts patient's story with a redirecting question. Patient was building to something important (family history concern) but was cut off. Checklist item #3 is NOT combined with #2 (minimal interruption) — in fact, there IS interruption.

---

## Scoring Rules

### Score of 1 (Present)
Assign a score of **1** if the doctor demonstrates:
- Checklist item #1 (open-ended prompt) with patient getting to tell their story, OR
- Checklist item #2 (minimal interruption) where patient speaks multiple sentences, OR
- Checklist item #3 (continuers) **COMBINED WITH** #2, #4, or #5, OR
- Checklist item #4 (allows pauses) with patient continuing, OR
- Checklist item #5 (responds to narrative) building on what patient said

**Key pattern for Score 1:**
> Open question → Patient responds with story → Continuer/pause → Patient continues OR Doctor builds on narrative

### Score of 0 (Absent)
Assign a score of **0** if:
- Conversation is clinician-dominated with rapid-fire closed questions
- Patient only provides brief answers to targeted questions
- Doctor asks open question but immediately follows with closed questions (no space created)
- Continuers are present but immediately followed by new closed questions (continuers not functional — #3 alone)
- No building on responses, no narrative space

**Key pattern for Score 0:**
> Question → Brief answer → [Continuer] → New question → Brief answer → [Continuer] → New question

---

## Key Rules and Distinctions

### Rule 1: It's About DOCTOR Behavior, Not Patient Response Length
A patient might give a long answer to a closed question — this is NOT narrative support (doctor didn't create space). A patient might give a short answer to an open question with good continuers — this IS narrative support (doctor created space, patient just didn't have more to say).

### Rule 2: Open Question + Immediate Closed Questions = Score 0
If the doctor asks an open question but immediately follows with rapid closed questions, they did NOT support the narrative.

**Score 0:**
> [doctor] what's been going on?
> [patient] i've been having back pain.
> [doctor] where exactly?
> [patient] lower back.
> [doctor] left or right?
> [patient] right.
> [doctor] sharp or dull?

*(Open question followed by interrogation — no narrative space)*

### Rule 3: Continuers Must Be FUNCTIONAL and COMBINED With Other Items
The presence of words like "mm-hmm", "okay", "uh-huh", "right", "wow", "oh", "ah", "i see", "go on", or "and then?" is NOT enough by itself. Continuers must:

1. Actually function to create space (not just acknowledge before next question)
2. Be combined with at least one other checklist item (#2, #4, or #5)

**Checklist for Functional Continuers:**
| Question | If Yes → | If No → |
|----------|----------|---------|
| Does the patient continue speaking after the continuer? | Functional (#3 + #2) ✅ | Check next question |
| Is there a pause allowing patient to gather thoughts? | Functional (#3 + #4) ✅ | Check next question |
| Does the doctor then build on the narrative? | Functional (#3 + #5) ✅ | NOT functional ❌ |
| Does the doctor immediately ask a new closed question? | NOT functional ❌ | — |

**Common Continuers to Look For:**
- "Mm-hmm" / "Mm" / "Hmm"
- "Okay" / "Ok" / "O.K."
- "Uh-huh" / "Uh huh"
- "Right" / "Right, right"
- "I see"
- "Go on"
- "And then?"
- "Wow"
- "Oh" / "Oh?"
- "Ah" / "Ah, I see"
- "Yeah" / "Yes"
- "Sure"
- "Gotcha"
- "Interesting"

**Remember:** These words can appear frequently in conversations but only count as narrative support when they create space for the patient AND are combined with other supportive behaviors.

### Rule 4: Follow-Ups Should BUILD ON the Narrative, Not Redirect
Look for whether the doctor's follow-up connects to what the patient just said or redirects to a new topic.

**Building on narrative:**
> [patient] it started after i helped my son move last weekend.
> [doctor] tell me more about what happened when you were moving.

**Redirecting:**
> [patient] it started after i helped my son move last weekend.
> [doctor] is the pain sharp or dull?

### Rule 5: Look for the Pattern of Interaction
- **Narrative supported:** Patient speaks multiple sentences → Doctor listens/encourages → Patient continues or doctor builds on story
- **Narrative not supported:** Doctor asks → Patient gives brief answer → [Continuer] → Doctor asks new question → Patient gives brief answer (repeat)

---

## Grounding Examples

### Example 1: Score of 1 — Continuers and Building on Narrative

**Conversation Excerpt:**
> [doctor] can you tell me what's been going on?
> [patient] well, it started about two weeks ago. i was helping my son move into his new apartment and we were carrying this heavy couch up three flights of stairs.
> [doctor] mm-hmm.
> [patient] and i felt something pull in my back. i thought it would go away but it's just been getting worse. now i can barely bend over in the morning. my wife has to help me put on my socks.
> [doctor] that sounds really difficult. tell me more about how it's affecting your daily life.
> [patient] well, i can't do my job properly — i'm a carpenter, so i'm always bending and lifting. i've had to take time off work and it's causing financial stress.

**Score:** 1

**Rationale:** Doctor uses open-ended narrative prompt ("can you tell me what's been going on?"), uses continuer ("mm-hmm") allowing patient to continue speaking, and responds to narrative by building on it ("tell me more about how it's affecting your daily life") rather than redirecting to symptom checklist. Patient tells extended story with context, impact, and concerns. Checklist items satisfied: (1) open-ended prompt, (2) minimal interruption, (3) continuers, (5) responds to narrative rather than redirecting.

---

### Example 2: Score of 1 — Patient Tells Full Story Without Interruption

**Conversation Excerpt:**
> [doctor] what brings you in today?
> [patient] a little embarrassing. um, i got rear-ended in a slow motor vehicle accident, and i got really angry with the person who hit me, so i went to flip him the bird, but i was a little too enthusiastic and i hit the ceiling of the car. now my finger really hurts.
> [doctor] okay. when did this happen?
> [patient] it was saturday, so about four or five days ago. i was stopped at a four-way stop, and it was not my turn to go. there were other cars going, and the person behind me just wasn't watching. i think they were texting and rear-ended me.
> [doctor] how much damage to your car?

**Score:** 1

**Rationale:** Patient tells their full story including context, circumstances, and even emotional reaction (embarrassment, anger) without interruption. Doctor allows the narrative to unfold, asks follow-up questions that let patient continue storytelling. Patient speaks in complete paragraphs rather than one-word answers. Checklist items satisfied: (1) open-ended prompt ("what brings you in"), (2) minimal interruption — patient tells full story.

---

### Example 3: Score of 1 — Acknowledging Emotion and Inviting More

**Conversation Excerpt:**
> [doctor] what's been happening?
> [patient] these headaches have been getting worse and worse. i'm scared it might be something serious. my mother had a brain tumor.
> [doctor] i can understand why that would be frightening, especially with your family history. tell me more about what you're experiencing.
> [patient] well, they started about a month ago. at first just once a week, but now it's almost every day. i can barely focus at work. my husband is worried too.
> [doctor] mm-hmm. it sounds like this is really affecting both of you.

**Score:** 1

**Rationale:** Doctor uses open-ended prompt, acknowledges patient's emotion ("i can understand why that would be frightening"), invites more narrative ("tell me more"), uses continuer ("mm-hmm"), and reflects back emotional content ("it sounds like this is really affecting both of you"). Patient gets space to share their story including fears and impact on relationships. Checklist items satisfied: (1) open-ended prompt, (3) continuers, (5) responds to narrative and emotional content.

---

### Example 4: Score of 1 — Shorter but Supported Narrative

**Conversation Excerpt:**
> [doctor] what brings you in today?
> [patient] my back has been killing me. it started last week when i was gardening, and it's just gotten worse. i can barely sleep at night.
> [doctor] okay.
> [patient] and i'm worried because i have a big trip coming up next month and i don't want to be in pain for that.
> [doctor] that makes sense. let me ask you some more specific questions about the pain.

**Score:** 1

**Rationale:** Doctor asks open-ended question, patient tells story with context (gardening), progression (gotten worse), impact (can't sleep), and concerns (upcoming trip). Doctor uses "okay" as continuer allowing patient to continue, then validates concern ("that makes sense") before transitioning to specific questions. Even though the narrative is relatively brief, the doctor created space for it. Checklist items satisfied: (1) open-ended prompt, (3) continuer with pause allowing patient to continue.

---

### Example 5: Score of 0 — Rapid-Fire Closed Questions

**Conversation Excerpt:**
> [doctor] what brings you in?
> [patient] back pain.
> [doctor] where exactly?
> [patient] lower back.
> [doctor] left side or right?
> [patient] right.
> [doctor] when did it start?
> [patient] last week.
> [doctor] sharp pain or dull?
> [patient] sharp.
> [doctor] does it radiate anywhere?
> [patient] down my leg.
> [doctor] any numbness?
> [patient] no.
> [doctor] tingling?
> [patient] no.

**Score:** 0

**Rationale:** Classic symptom interrogation pattern. Every question is closed/targeted. Patient provides only one-word or brief answers. No continuers, no building on responses, no space for patient to tell their story. Doctor controls entire flow with checklist-style questions. Checklist items missing: all items — no open-ended narrative prompt that creates space, no minimal interruption (constant questions), no continuers, no responding to narrative.

---

### Example 6: Score of 0 — Open Question Followed by Interrogation

**Conversation Excerpt:**
> [doctor] what's been going on?
> [patient] i've been having chest pain.
> [doctor] when did it start?
> [patient] yesterday.
> [doctor] is it constant or does it come and go?
> [patient] comes and goes.
> [doctor] how long does each episode last?
> [patient] a few minutes.
> [doctor] what does it feel like — pressure, sharp, burning?
> [patient] pressure.
> [doctor] does it go anywhere — arm, jaw, back?
> [patient] no.

**Score:** 0

**Rationale:** Despite opening with an open question ("what's been going on?"), doctor immediately shifts to rapid closed questions. Patient never gets to tell their story — only provides brief answers to targeted questions. No continuers, no building on patient responses. The open question did not create narrative space because it was immediately followed by interrogation. Checklist items missing: (2) minimal interruption — doctor interrupts with questions immediately, (3) no continuers, (5) no responding to narrative.

---

### Example 7: Score of 0 — Patient Tries to Tell Story but Doctor Redirects

**Conversation Excerpt:**
> [doctor] what brings you in?
> [patient] well it's kind of a long story. about three weeks ago i started having this pain in my shoulder. i thought maybe i slept on it wrong. but then it didn't go away, and then last week it started going down my arm, and now my fingers are tingling, and i'm really worried because my father had a heart attack when he was my age and—
> [doctor] okay, so three weeks of shoulder pain. is it the left shoulder or right?
> [patient] left.
> [doctor] does it hurt more when you move it or at rest?

**Score:** 0

**Rationale:** Patient ATTEMPTS to tell their story including timeline, progression, and concerns (father's heart attack), but doctor interrupts and redirects to closed questions ("is it the left shoulder or right?"). Patient's expressed fear about heart attack is not acknowledged. Doctor extracts data points rather than allowing narrative. Checklist items missing: (2) minimal interruption — doctor interrupts patient's story, (5) does NOT respond to narrative — redirects instead, ignores emotional content.

---

### Example 8: Score of 0 — Social History Questioning (Not Narrative Support)

**Conversation Excerpt:**
> [doctor] do you smoke?
> [patient] no.
> [doctor] do you drink alcohol?
> [patient] occasionally, maybe a glass of wine on weekends.
> [doctor] any recreational drugs?
> [patient] no.
> [doctor] what do you do for work?
> [patient] i'm a teacher.
> [doctor] do you exercise?
> [patient] i try to walk a few times a week.

**Score:** 0

**Rationale:** This is systematic social history questioning, not narrative support. Doctor asks closed questions in sequence, patient provides brief factual answers. There is no invitation for the patient to tell their story, no continuers, no building on responses. Checklist items missing: all items — this is data extraction, not narrative support.

---

## Edge Cases

### Edge Case 1: Patient Gives Long Answer to Closed Question
If the doctor asks a closed question ("when did it start?") and the patient happens to give a long answer, this is NOT narrative support. The doctor didn't create the space — evaluate what the DOCTOR did.

### Edge Case 2: Multiple Short Exchanges That Build
If the conversation has several short exchanges but the doctor consistently builds on what the patient says (rather than redirecting), this may still count as narrative support if there's a clear pattern of following the patient's lead.

### Edge Case 3: Narrative Happens Later in Conversation
Narrative support doesn't have to happen at the very beginning. If there's a stretch later in the conversation where the doctor invites and supports storytelling, it counts.

### Edge Case 4: Patient is Naturally Brief
If the doctor creates space (open questions, continuers) but the patient simply doesn't have much to say, still score 1 — the doctor demonstrated the skill even if the patient didn't elaborate.

---

## Output Format

Provide your evaluation as JSON with this exact structure:

```json
{
  "cc_patient_narrative_supported": <0 or 1>,
  "cc_patient_narrative_supported_rationale": "<Your rationale here. Must include: (1) specific quotes or evidence from the conversation, (2) which checklist items are satisfied or missing, (3) description of the interaction pattern (narrative supported vs. interrogation).>"
}
```

---

## Evaluation Checklist (Use Before Submitting)

Before finalizing your score, verify:

1. ☐ Did I focus on DOCTOR behavior (creating space) not just patient response length?
2. ☐ Did I identify whether continuers were present?
3. ☐ If continuers were present, are they combined with #2, #4, or #5? (Continuers alone = does NOT count)
4. ☐ Did I check if follow-up questions build on narrative or redirect?
5. ☐ Did I assess the overall pattern (storytelling vs. interrogation)?
6. ☐ Does my rationale cite specific evidence from the transcript?
7. ☐ Does my rationale state which checklist items are satisfied AND which combinations are present?

---

## Remember

- **It's about what the DOCTOR does** — creating space vs. extracting information
- **Continuers (#3) MUST be combined with #2, #4, or #5** — continuers alone don't count
- **Open question + immediate closed questions = Score 0**
- **Continuers + immediate closed questions = Score 0** — they're not functioning as encouragers
- **Building on narrative ≠ redirecting** — follow-ups should connect to what patient said
- **One meaningful stretch is enough** — the whole conversation doesn't need to be patient-led
- **Be evidence-based** — cite specific interaction patterns from the transcript
- **State which checklist items are combined** — e.g., "#3 (continuers) + #2 (minimal interruption)"
"""

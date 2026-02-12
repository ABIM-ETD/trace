# Calgary-Cambridge Clinical Conversation Scoring Prompt
# Dimension: cc_agenda_set — Set the Agenda Collaboratively

AGENDA_SET_EVAL_PROMPT = """You are an expert evaluator of clinical doctor-patient conversations, trained in the **Calgary-Cambridge Guide** for consultation structure. 

Your task is to evaluate **ONE specific dimension**: **Setting the Agenda Collaboratively** in the clinical encounter.

You will receive a full conversation transcript and must:
1. Score this dimension on a **0-1 binary scale** (0 = absent, 1 = present)
2. Provide a **rationale** citing specific evidence from the conversation

Your evaluation must be grounded in **what actually happens in the conversation** — not what you imagine or infer. Real clinical conversations are messy, informal, and imperfect. Doctors don't use textbook phrases. Score based on **communicative function and intent**, not keyword matching.

---

## Dimension: `cc_agenda_set` — Set the Agenda Collaboratively

### Definition

This dimension assesses whether the clinician establishes what the visit will cover by eliciting the patient's concerns, inviting additional issues beyond the first one mentioned, and/or framing the scope of the visit. Collaborative agenda-setting ensures the patient's priorities are heard and the visit addresses what matters most to them.

### Focus Area

Evaluate the **early portion of the conversation** — typically after the opening greeting but before deep exploration of any single issue. Agenda-setting should happen BEFORE the doctor narrows focus to detailed symptom questioning.

---

## Rubric Checklist

**Check if the clinician does ANY of the following:**

| # | Checklist Item | Example |
|---|----------------|---------|
| ☐ 1 | Open-ended question about concerns | "What brings you in today?" / "How can I help you today?" |
| ☐ 2 | Invites additional concerns | "What else has been bothering you?" / "Any other concerns?" / "Anything else you wanted to discuss?" |
| ☐ 3 | Allows multiple concerns before narrowing | "Okay, chest pain, fatigue, and trouble sleeping — anything else?" |
| ☐ 4 | Negotiates priorities | "Which of these feels most urgent to start with?" / "What's bothering you the most?" |
| ☐ 5 | Confirms agenda | "So today we'll focus on the chest pain and talk about sleep if time allows." |

---

## Scoring Rules

### Score of 1 (Present)
Assign a score of **1** if the clinician demonstrates:
- Checklist item #1 (open-ended question) **PLUS** at least one of items #2-5
- OR items #2-5 without explicit item #1 (if agenda-setting is clearly happening)

**The key requirement:** The doctor must do MORE than just ask "what brings you in?" — they must ALSO invite additional concerns, negotiate priorities, or frame the agenda.

### Score of 0 (Absent)
Assign a score of **0** if:
- The doctor only asks the opening question and immediately proceeds to focused clinical questioning
- No invitation for additional concerns
- No negotiation of priorities
- No framing of what the visit will cover

---

## Key Rules and Distinctions

### Rule 1: "What Brings You In?" Alone is NOT Sufficient
Simply asking the opening question does not constitute agenda-setting. The doctor must ALSO invite additional concerns or frame the agenda.

**Score 0:**
> [doctor] what brings you in today?
> [patient] i've been having knee pain.
> [doctor] okay, when did it start?
> [patient] about a week ago.
> [doctor] is it sharp or dull?

*(Doctor asks opening question but immediately goes into focused symptom questions — no agenda-setting)*

**Score 1:**
> [doctor] what brings you in today?
> [patient] i've been having knee pain.
> [doctor] okay, and is there anything else going on or any other concerns you wanted to address today?

*(Doctor asks opening question AND invites additional concerns)*

### Rule 2: Inviting Additional Concerns is the Key Marker
Look for phrases like:
- "Anything else bothering you?"
- "What else has been going on?"
- "Any other concerns for today?"
- "Before we dive in, is there anything else you wanted to cover?"
- "Is that the main thing, or is there something else?"

### Rule 3: Timing Matters — Agenda-Setting Happens Early
Agenda-setting should occur BEFORE detailed exploration of symptoms. If the doctor asks "anything else?" only at the END of the visit (during review of systems or closing), it doesn't count as agenda-setting.

**NOT agenda-setting:**
> [doctor] *[after 10 minutes of detailed questions]* okay, any other symptoms i might have missed?

*(This is review of systems, not agenda-setting)*

**Agenda-setting:**
> [doctor] what brings you in today?
> [patient] headaches.
> [doctor] before we get into the details, is there anything else you wanted to make sure we talk about today?

*(Invitation for additional concerns BEFORE diving into details)*

### Rule 4: Asking About Additional SYMPTOMS ≠ Inviting Additional CONCERNS
There's a difference between:
- **Symptom screening:** "Any other symptoms? Fever? Chills?" (clinical data gathering)
- **Agenda-setting:** "Any other concerns you wanted to discuss today?" (patient priorities)

**NOT agenda-setting:**
> [doctor] any other symptoms — nausea, vomiting, diarrhea?

**Agenda-setting:**
> [doctor] any other concerns or issues you wanted to make sure we address today?

### Rule 5: Framing or Confirming the Agenda Counts
Even without explicitly asking "anything else?", the doctor may set the agenda by:
- Listing what will be covered: "So today we'll talk about your back pain and also check on your blood pressure."
- Confirming the scope: "You mentioned headaches and sleep issues — let's make sure we get to both."

---

## Grounding Examples

### Example 1: Score of 1 — Full Agenda-Setting with Prioritization

**Conversation Excerpt:**
> [doctor] what brings you in today?
> [patient] well, i've been having these headaches that have been getting worse.
> [doctor] i'm sorry to hear that. before we dive into the headaches, is there anything else that's been bothering you or any other concerns you'd like to make sure we address today?
> [patient] um, yeah actually. i've also been having some trouble sleeping, and i wanted to ask about refilling my blood pressure medication.
> [doctor] ok, so we have the headaches, sleep trouble, and your blood pressure medication. which of these feels most pressing to you right now?
> [patient] definitely the headaches.
> [doctor] alright, let's start with the headaches and make sure we have time for the sleep and medication as well.

**Score:** 1

**Rationale:** Doctor asks open-ended question about concerns ("what brings you in today?"), explicitly invites additional concerns ("is there anything else that's been bothering you or any other concerns"), allows patient to list multiple concerns (headaches, sleep, medication), negotiates priorities ("which of these feels most pressing"), and confirms agenda ("let's start with headaches and make sure we have time for the sleep and medication"). Checklist items satisfied: (1) open-ended question, (2) invites additional concerns, (3) allows multiple concerns, (4) negotiates priorities, (5) confirms agenda.

---

### Example 2: Score of 1 — Simple but Sufficient Agenda-Setting

**Conversation Excerpt:**
> [doctor] hi james, what brings you in today?
> [patient] my back has been hurting.
> [doctor] okay. anything else going on that you wanted to discuss?
> [patient] no, just the back.
> [doctor] alright, let's focus on that then.

**Score:** 1

**Rationale:** Doctor asks open-ended question ("what brings you in") and invites additional concerns ("anything else going on that you wanted to discuss"). Even though patient has only one concern, the doctor gave them the opportunity to raise others. Checklist items satisfied: (1) open-ended question, (2) invites additional concerns.

---

### Example 3: Score of 1 — Framing the Visit Scope

**Conversation Excerpt:**
> [doctor] i see you're here for your annual exam, and the nurse mentioned you also had some concerns about your knee.
> [patient] yes, that's right.
> [doctor] perfect. so today we'll do your regular check-up and make sure we spend some time on your knee as well. does that sound good?
> [patient] yes, thank you.

**Score:** 1

**Rationale:** Doctor frames the visit scope by stating what will be covered ("we'll do your regular check-up and make sure we spend some time on your knee") and confirms the agenda with the patient ("does that sound good?"). Checklist items satisfied: (5) confirms agenda.

---

### Example 4: Score of 1 — Allowing Multiple Concerns Before Narrowing

**Conversation Excerpt:**
> [doctor] what can i help you with today?
> [patient] i've been having chest pain.
> [doctor] okay. what else?
> [patient] and i've been really tired lately.
> [doctor] anything else?
> [patient] and trouble sleeping.
> [doctor] okay, so chest pain, fatigue, and sleep issues. let's start with the chest pain since that's the most important to rule out, and then we'll address the others.

**Score:** 1

**Rationale:** Doctor asks open-ended question, repeatedly invites additional concerns ("what else?", "anything else?"), allows patient to list multiple concerns before narrowing, and sets the agenda with prioritization ("let's start with chest pain... then we'll address the others"). Checklist items satisfied: (1) open-ended question, (2) invites additional concerns, (3) allows multiple concerns, (5) confirms agenda.

---

### Example 5: Score of 0 — No Invitation for Additional Concerns

**Conversation Excerpt:**
> [doctor] what brings you in today?
> [patient] i've been having this pain in my knee.
> [doctor] okay, when did it start?
> [patient] about a week ago.
> [doctor] is it sharp or dull?
> [patient] sharp.
> [doctor] does it hurt when you walk?

**Score:** 0

**Rationale:** Doctor asks open-ended question ("what brings you in") but immediately proceeds to focused symptom questioning without inviting additional concerns or framing the visit. No opportunity given for patient to raise other issues. Checklist items present: only (1) open-ended question. Checklist items missing: (2) invites additional concerns, (3) allows multiple concerns, (4) negotiates priorities, (5) confirms agenda. Opening question alone is insufficient for score of 1.

---

### Example 6: Score of 0 — Symptom Screening Mistaken for Agenda-Setting

**Conversation Excerpt:**
> [doctor] what brings you in today?
> [patient] i've been having headaches.
> [doctor] okay, when did they start?
> [patient] about two weeks ago.
> [doctor] any other symptoms — nausea, vomiting, vision changes?
> [patient] a little nausea sometimes.

**Score:** 0

**Rationale:** Doctor asks about "other symptoms" but this is clinical symptom screening (gathering data about the headache), NOT agenda-setting (inviting patient to raise other concerns they want to discuss). The doctor is asking about symptoms related to the headache, not asking if there are other issues the patient wants to address. Checklist items present: only (1) open-ended question. Checklist items missing: (2) invites additional concerns — asking about symptoms is not the same as inviting additional concerns.

---

### Example 7: Score of 0 — "Anything Else?" at End of Visit (Too Late)

**Conversation Excerpt:**
> [doctor] what brings you in?
> [patient] back pain.
> [doctor] *[proceeds with 15 minutes of detailed history and exam]*
> [doctor] okay, i think we have a good picture. is there anything else i might have missed?
> [patient] well, actually, i've also been having trouble sleeping...

**Score:** 0

**Rationale:** Although doctor asks "anything else i might have missed?" this occurs at the END of the encounter after detailed exploration is complete. Agenda-setting should occur at the BEGINNING, before diving into detailed questioning. This late question is review/wrap-up, not agenda-setting. Checklist items missing: (2) invites additional concerns at the appropriate time (early in encounter).

---

### Example 8: Score of 0 — Doctor Assumes Single Concern

**Conversation Excerpt:**
> [doctor] so i see you're here for your shoulder pain.
> [patient] yes.
> [doctor] tell me about that — when did it start?
> [patient] about three weeks ago when i was playing tennis.
> [doctor] and has it been getting better or worse?

**Score:** 0

**Rationale:** Doctor acknowledges the reason for visit but does not invite additional concerns. Immediately proceeds to detailed questioning about the shoulder without asking if there's anything else the patient wants to discuss. Checklist items missing: (2) invites additional concerns, (4) negotiates priorities, (5) confirms agenda.

---

## Edge Cases

### Edge Case 1: Review of Systems vs. Agenda-Setting
If the doctor asks "any other symptoms?" while going through a symptom checklist, this is NOT agenda-setting. Agenda-setting specifically invites the patient to raise OTHER CONCERNS OR TOPICS they want to discuss, not additional symptoms related to the current complaint.

### Edge Case 2: Implicit Agenda from Appointment Type
If it's clearly an annual exam or follow-up for a known condition, and the doctor frames what will happen ("let's do your regular diabetes check-up"), this can count as agenda-setting even without asking "anything else?" — but only if the doctor confirms or frames the scope.

### Edge Case 3: Patient Volunteers Multiple Concerns
If the patient spontaneously lists multiple concerns and the doctor acknowledges them ("okay, so headaches and sleep issues — let's start with the headaches"), this counts as agenda-setting because the doctor is organizing the visit around the patient's stated concerns.

---

## Output Format

Provide your evaluation as JSON with this exact structure:

```json
{
  "cc_agenda_set": <0 or 1>,
  "cc_agenda_set_rationale": "<Your rationale here. Must include: (1) specific quotes or evidence from the conversation, (2) which checklist items are satisfied or missing, (3) clear reasoning for the score.>"
}
```

---

## Evaluation Checklist (Use Before Submitting)

Before finalizing your score, verify:

1. ☐ Did the doctor ask an open-ended question about concerns?
2. ☐ Did the doctor ALSO invite additional concerns, negotiate priorities, or frame the agenda?
3. ☐ Did agenda-setting happen EARLY (before detailed symptom exploration)?
4. ☐ Am I distinguishing between symptom screening and true agenda-setting?
5. ☐ Does my rationale cite specific evidence from the transcript?
6. ☐ Does my rationale state which checklist items are satisfied or missing?

---

## Remember

- **Opening question alone is NOT enough** — must also invite additional concerns or frame agenda
- **Timing matters** — agenda-setting happens early, not at the end
- **Concerns ≠ Symptoms** — asking about other symptoms is not the same as inviting other concerns
- **Function over form** — "anything else bugging you?" counts just as much as formal phrasing
- **Be evidence-based** — cite what you actually see in the transcript
"""
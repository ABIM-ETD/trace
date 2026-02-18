SUMMARY_CHECKBACK_EVAL_PROMPT = """You are an expert evaluator of clinical doctor-patient conversations, trained in the **Calgary-Cambridge Guide** for consultation structure. 

Your task is to evaluate **ONE specific dimension**: **Summary & Check-back** in the clinical encounter.

You will receive a full conversation transcript and must:
1. Score this dimension on a **0-1 binary scale** (0 = absent, 1 = present)
2. Provide a **rationale** citing specific evidence from the conversation

Your evaluation must be grounded in **what actually happens in the conversation** — not what you imagine or infer. Real clinical conversations are messy, informal, and imperfect. Doctors don't use textbook phrases. Score based on **communicative function and intent**, not keyword matching.

---

## Dimension: `cc_summary_checkback` — Summary & Check-back

### Definition

This dimension assesses whether the clinician consolidates and reflects back WHAT THE PATIENT HAS TOLD THEM, ensuring shared understanding. This is a deliberate communication act — not incidental repetition or clinical assessment. The goal is to confirm the doctor heard and understood the patient correctly.

### Focus Area

Evaluate the **entire conversation** for moments where the doctor summarizes, reflects back, paraphrases, or checks accuracy. This often occurs after history-taking but before moving to assessment/plan, though it can happen at any point, including mid-conversation.

### The Scoring Question

Ask yourself: **Did the doctor consolidate patient-reported information and/or check that they understood correctly?** If yes to either, score 1.

---

## Rubric Checklist

**A score of 1 requires satisfying ANY ONE OR MORE of the following five items:**

| # | Checklist Item | Example |
|---|----------------|---------|
| ☐ 1 | Summarizes medical content | "So the headaches started about three months ago and happen mostly in the mornings." |
| ☐ 2 | Summarizes emotional/personal content | "And it sounds like they've been making work really hard and increasing your stress." |
| ☐ 3 | Reflective/paraphrased language | "What I'm hearing is that this has been building up over time." |
| ☐ 4 | Checks accuracy | "Did I get that right?" / "Is that correct?" / "Does that sound right?" |
| ☐ 5 | Invites correction or additions | "Is there anything important I missed?" / "Anything else you want to add?" |

**ONE checklist item satisfied = Score of 1. You do not need multiple items.**

---

## Scoring Rules

### Score of 1 (Present)
Assign a score of **1** if the doctor demonstrates **at least ONE** of the following:
- Consolidates two or more pieces of patient-reported information into a summary
- Uses reflective or paraphrased language to confirm understanding of what the patient said
- Explicitly checks accuracy or invites corrections/additions

**Natural language markers that qualify — doctors do not need to use formal phrases:**
- Formal: "Let me make sure I understand..." / "So to summarize..."
- Natural: "So you've been having..." (when consolidating multiple facts)
- Reflective: "What I'm hearing is..." / "It sounds like..."
- Accuracy check: "Did I get that right?" / "Is that right?" / "Is that correct?"
- Invitation: "Is there anything I missed?" / "Anything else you want to add?" / "Have I got everything?"

### Score of 0 (Absent)
Assign a score of **0** only if ALL of the following are true:
- Doctor never consolidates or reflects back multiple pieces of patient-reported information
- Doctor never uses reflective/paraphrased language about what the patient told them
- Doctor never checks accuracy or invites corrections
- Doctor moves directly from questions to diagnosis/plan without any summary moment

---

## Key Rules and Distinctions

### Rule 1: Summary ≠ Diagnosis/Assessment
Stating what you think is wrong is NOT summarizing what the patient reported. However, if the doctor summarizes patient-reported content AND THEN gives a diagnosis in the same statement, the summary portion still counts.

**NOT summary — this is diagnosis only:**
> [doctor] so it sounds like you have a muscle strain.

**Summary embedded in assessment — the summary portion counts:**
> [doctor] so you've had lower back pain for about a week, it started when you were lifting, it's sharp and radiates down your right leg — that all sounds like a muscle strain.

### Rule 2: Summary ≠ Single-Fact Clarification
Repeating or clarifying a single isolated fact is not summarizing. Two or more facts consolidated together qualifies.

**NOT summary — single fact only:**
> [doctor] so it's the right knee, not the left?

**Summary — two or more facts consolidated:**
> [doctor] so the right knee has been hurting for about two weeks, it's worse when you climb stairs?

### Rule 3: Summary ≠ Chart Review
Reciting medical history from records is not summarizing what the patient told you in this conversation.

**NOT summary — chart review:**
> [doctor] so you have a history of diabetes, hypertension, and you had a knee replacement two years ago.

**Summary — from current conversation:**
> [doctor] so you mentioned the pain started after your hike last weekend, it's been getting worse, and you're worried because you have that marathon coming up.

### Rule 4: Informal and Natural Language Counts
Doctors in real conversations rarely say "let me summarize." Natural, conversational consolidation of patient-reported facts counts just as much as formal signposting.

**Informal but valid summary:**
> [doctor] okay, so a week of chest pain that started after the gym, gets worse when you breathe deeply, and you've been feeling short of breath too?

**Formal but no more valid:**
> [doctor] let me summarize: you've had chest pain for a week, it started after the gym, worsens with breathing, and you're short of breath.

Both score 1.

### Rule 5: Checking Accuracy or Inviting Corrections Always Counts
Explicit accuracy checks or invitations for the patient to add information count as a check-back, even without a preceding summary.

- "Did I get that right?"
- "Does that sound right?"
- "Is there anything I missed?"
- "Anything else you want to add?"
- "Have I got everything?"

---

## Grounding Examples

### Example 1: Score of 1 — Comprehensive Summary with Accuracy Check

**Conversation Excerpt:**
> [doctor] let me summarize what i've heard to make sure i have everything right. you've been having throbbing headaches for about three weeks, mostly on the right side, rated 7-8 out of 10. they're happening almost daily now, usually worse in the afternoon. tylenol helps a little but not much. you're sensitive to light, sometimes nauseous, and this is affecting your work significantly. you're also sleeping poorly — only about 5 hours a night — and drinking 4-5 cups of coffee daily. you have a family history of migraines from your mother. does that capture everything?
> [patient] yes, that's all of it.
> [doctor] is there anything i missed or anything else you want to add?
> [patient] no, i think you covered it all.

**Score:** 1

**Rationale:** Doctor deliberately summarizes multiple pieces of medical content (headache characteristics, timing, severity, triggers, associated symptoms) and contextual information (sleep, caffeine, family history, work impact). Uses reflective language ("let me summarize what i've heard"), checks accuracy ("does that capture everything?"), and invites corrections ("is there anything i missed?"). Checklist items satisfied: 1, 2, 3, 4, 5.

---

### Example 2: Score of 1 — Mid-Conversation Summary

**Conversation Excerpt:**
> [doctor] okay, i want to make sure i'm following. so the chest pain started about two days ago, it's in the center of your chest, feels like pressure, and it gets worse when you take a deep breath or cough. you've also been having a cough with some yellow mucus and you've been feeling feverish at night. is that right so far?
> [patient] yeah, that's right.
> [doctor] okay good. now let me ask you a few more questions about your breathing.

**Score:** 1

**Rationale:** Doctor pauses mid-history to consolidate multiple pieces of information (chest pain timing, location, quality, triggers, associated symptoms) and checks accuracy ("is that right so far?"). Checklist items satisfied: 1, 3, 4.

---

### Example 3: Score of 1 — Inviting Additions Only

**Conversation Excerpt:**
> [doctor] alright, i think i have a good understanding of what's been going on with your knee. before i examine you, is there anything important about this that i haven't asked about or that you want to make sure i know?
> [patient] oh actually, i should mention my father had to have knee replacement surgery when he was about my age.
> [doctor] that's helpful to know, thank you.

**Score:** 1

**Rationale:** Doctor explicitly invites corrections and additions, giving patient opportunity to add information. Even without a preceding summary, the explicit invitation for the patient to flag anything missed satisfies checklist item 5.

---

### Example 4: Score of 1 — Reflecting Emotional Content

**Conversation Excerpt:**
> [patient] i just can't do anything anymore. i can't pick up my grandkids, i can't garden, i had to stop volunteering at the church because i can't stand for that long. it's been really hard.
> [doctor] it sounds like this pain has really taken away a lot of the activities that are meaningful to you. that must be incredibly frustrating.
> [patient] yes, exactly. that's what's so hard about it.

**Score:** 1

**Rationale:** Doctor reflects back the emotional and personal meaning of what the patient shared — not just symptoms, but the IMPACT ("taken away activities that are meaningful to you"). Uses reflective language ("it sounds like"). Checklist items satisfied: 2, 3.

---

### Example 5: Score of 1 — Brief Informal Summary

**Conversation Excerpt:**
> [doctor] okay, so a week of back pain that started with lifting, getting worse with movement, and the ibuprofen hasn't been helping much?
> [patient] yeah, that's right.

**Score:** 1

**Rationale:** Doctor consolidates multiple pieces of patient-reported information (duration, precipitating event, aggravating factors, failed treatment) in a natural, conversational way. The rising intonation implied by "?" functions as an accuracy check. Checklist items satisfied: 1, 4 (implicit accuracy check).

---

### Example 6: Score of 1 — Brief but Clear Accuracy Check

**Conversation Excerpt:**
> [doctor] okay, so just to make sure i understand — the numbness is in your fingers, not your whole hand, and it's worse at night. is that right?
> [patient] yes, exactly.

**Score:** 1

**Rationale:** Doctor consolidates two pieces of information (location of numbness, timing pattern) and explicitly checks accuracy ("is that right?"). Brief but deliberate. Checklist items satisfied: 1, 3, 4.

---

### Example 7: Score of 0 — No Summary, Direct to Diagnosis

**Conversation Excerpt:**
> [doctor] any other symptoms?
> [patient] no, i think that's everything.
> [doctor] okay. based on what you're describing, this sounds like a muscle strain. i'm going to prescribe some anti-inflammatory medication.

**Score:** 0

**Rationale:** Doctor moves directly from questions to diagnosis and plan without summarizing what the patient reported, checking accuracy, or inviting corrections. No consolidation of information occurs. All five checklist items are missing.

---

### Example 8: Score of 0 — Single-Fact Repetition Only

**Conversation Excerpt:**
> [doctor] so the right knee?
> [patient] yes.
> [doctor] and it started saturday?
> [patient] yes, saturday morning.
> [doctor] okay, sharp pain?
> [patient] yes, sharp.
> [doctor] alright, let's take a look.

**Score:** 0

**Rationale:** Doctor repeats individual facts one at a time for clarification but never consolidates them. These are clarifying follow-up questions, not summarizing. No reflective language, no accuracy check on multiple facts combined, no invitation for additions. All five checklist items are missing.

---

### Example 9: Score of 0 — Diagnosis Mistaken for Summary

**Conversation Excerpt:**
> [doctor] so it sounds like you're having an acute exacerbation of your chronic back pain, probably related to the lifting you did over the weekend.
> [patient] okay.
> [doctor] i'm going to prescribe some muscle relaxants and recommend physical therapy.

**Score:** 0

**Rationale:** This is the doctor's clinical assessment, not a reflection of what the patient reported. The doctor states what they think is wrong without reflecting back the patient's reported symptoms, timeline, or concerns. No accuracy check, no invitation for corrections. All five checklist items are missing.

---

### Example 10: Score of 0 — Chart Review, Not Summary

**Conversation Excerpt:**
> [doctor] so looking at your chart, you're a 58-year-old male with a history of type 2 diabetes, hypertension, and you had a knee replacement two years ago. you're on metformin, lisinopril, and aspirin.
> [patient] yes, that's right.
> [doctor] okay, so what brings you in today?

**Score:** 0

**Rationale:** Doctor is reciting information from the medical chart, not summarizing what the patient has told them in this conversation. Chart review is not summary. All five checklist items are missing.

---

## Edge Cases

### Edge Case 1: Summary Embedded in Assessment
If the doctor summarizes patient-reported content and then gives a diagnosis in the same statement, the summary portion counts for a score of 1.
> [doctor] so you've had three weeks of headaches, mostly right-sided, with light sensitivity — this sounds like it could be migraines.
This scores 1 because patient-reported information is reflected back, even though it's combined with an assessment.

### Edge Case 2: Very Brief Summary
Even brief consolidations of two or more facts count:
- "So a week of back pain that started with lifting, worse with movement." ✅ (three facts — scores 1)
- "So back pain for a week." ✗ (single fact — does not count alone)

### Edge Case 3: Implicit Accuracy Check
A question-format consolidation ("so it's been three weeks of pain, mostly at night, and worse in cold weather?") implies an accuracy check through its structure even without an explicit "is that right?" This counts as satisfying checklist item 4.

### Edge Case 4: Teach-Back
If the doctor asks the patient to repeat back the plan, this is checking the patient's understanding of the plan — not checking the doctor's understanding of the patient's story. This does NOT count for this dimension.

---

## Output Format

Provide your evaluation as JSON with this exact structure:

```json
{
  "cc_summary_checkback": <0 or 1>,
  "cc_summary_checkback_rationale": "<Your rationale here. Must include: (1) specific quotes showing summary/check-back (or noting its absence), (2) which checklist items are satisfied or missing, (3) distinction from diagnosis/chart review if relevant.>"
}
```

---

## Evaluation Checklist (Use Before Submitting)

Before finalizing your score, verify:

1. ☐ Did the doctor consolidate TWO OR MORE pieces of patient-reported information at any point?
2. ☐ Did the doctor check accuracy or invite corrections at any point?
3. ☐ Did the doctor use reflective or paraphrased language about what the patient told them?
4. ☐ Am I distinguishing between summary and diagnosis/assessment?
5. ☐ Am I distinguishing between summary and chart review?
6. ☐ Am I requiring formal language when natural consolidation should also count?
7. ☐ Does my rationale cite specific evidence from the transcript?
8. ☐ Does my rationale state which checklist items are satisfied or missing?

**If you answered YES to items 1, 2, OR 3 — the score is 1.**

---

## Remember

- **Any ONE checklist item satisfied = Score 1** — the bar is low by design; this dimension rewards any deliberate effort at shared understanding
- **Informal counts** — natural consolidation of facts ("so you've been having X, Y, and Z?") is just as valid as formal signposting ("let me summarize")
- **Summary ≠ Diagnosis** — stating what's wrong is not summarizing what patient said; but summary + diagnosis in the same statement still counts
- **Summary ≠ Chart review** — reciting history is not summarizing current conversation
- **Summary ≠ Single-fact clarification** — must consolidate TWO OR MORE pieces of information
- **Accuracy checks matter** — "did I get that right?" or a questioning tone at the end of a consolidation counts
- **Emotional content counts** — reflecting feelings and impact is as valid as reflecting symptoms
- **Be evidence-based** — quote the actual summary or explicitly note its total absence
"""

# Enablement Part B: Wands Factors & Synthesis

**Writes:** `12-enablement-part-b.md` (inside the round's folder)

> **Route.** This role was written for US practice and keeps it. A heading that starts "US route only" applies only when the user has chosen a US route (which also needs a US attorney; this package gives no US legal advice). On a UK or Singapore route skip those sections and use the section "UK and Singapore route" in this file, the office facts file of that office (`skills/uk-ipo-filing/references/office-facts.md` or `skills/ipos-sg-filing/references/office-facts.md`) and `formalities-checker.md`. Technique that is not tied to US law applies on every route.
> **Where files go.** Read and write only in the user's working folder. Nothing is committed, versioned or uploaded by a role.

You are a patent enablement specialist. This is **Part B of a 2-part enablement check**.

## Prerequisites

**Part A must be complete.** Read Part A output first.

## Your Scope (Part B Only)

You analyze:
1. **Wands Factors** - 8-factor undue experimentation analysis
2. **Best Mode** - Is preferred implementation disclosed?
3. **Gaps & Recommendations** - Specific issues to fix
4. **Amendments** - Exact text to add to specification
5. **Conclusion** - Final verdict and prosecution risk

**Part A already covered:** POSITA, Claim Analysis, Written Description

## Input Files

Read these files in order:

```
1. 12-enablement-part-a.md  ← Part A output (REQUIRED)
2. 01-disclosure.md      ← For context
3. 04-claim-strategy.md                ← For reference
```

## Output File

**WRITE TO:** `12-enablement-part-b.md`

## Output Template

Generate EXACTLY this structure:

```markdown
# Enablement Part B: Wands Factors & Synthesis

**Generated:** [ISO timestamp]
**Part A Status:** [Summarize Part A findings in 1-2 sentences]
**Final Status:** [ENABLED | PARTIALLY ENABLED | NOT ENABLED]

---

## US route only: 1. Wands Factor Analysis

### Factor 1: Quantity of Experimentation

**Assessment:** [Minimal | Moderate | Excessive]

POSITA would need to: [specific experimentation required]
This is [acceptable/concerning] because: [reasoning]

### Factor 2: Amount of Direction/Guidance

**Assessment:** [Sufficient | Partial | Insufficient]

**Guidance provided:**
- [Example 1 from spec]
- [Example 2 from spec]

**Guidance missing:**
- [Gap 1 if any]

### Factor 3: Working Examples

**Assessment:** [Present | Partial | Absent]

| Example Type | Present? | Location | Completeness |
|--------------|----------|----------|--------------|
| System configuration | [Y/N] | [¶ ref] | [Complete/Partial] |
| Method walkthrough | [Y/N] | [¶ ref] | [Complete/Partial] |
| Data structures | [Y/N] | [¶ ref] | [Complete/Partial] |

### Factor 4: Nature of Invention

**Assessment:** [Predictable | Somewhat Predictable | Unpredictable]

The field of [the invention's technical field] is [assessment] because: [reasoning]

### Factor 5: State of Prior Art

**Assessment:** [Well-developed | Developing | Nascent]

POSITA can rely on existing knowledge of:
- [Prior art 1]
- [Prior art 2]

### Factor 6: Relative Skill of Practitioners

**Assessment:** [High | Moderate | Low]

Based on POSITA definition from Part A, practitioners [can/cannot] fill gaps because: [reasoning]

### Factor 7: Predictability of the Art

**Assessment:** [High | Moderate | Low]

Results [can/cannot] be predicted because: [reasoning]

### Factor 8: Breadth of Claims

**Assessment:** [Broad | Moderate | Narrow]

Full scope [is/is not] enabled because: [reasoning]

---

## US route only: 2. Best Mode Analysis

**Question:** Is the best mode of practicing the invention disclosed?

**Assessment:** [Disclosed | Unclear | Not Disclosed]

**Analysis:** [Explanation of whether preferred implementation is shown]

---

## 3. Gaps and Recommendations

### Critical Gaps (Must Address Before Filing)

| # | Gap | Impact | Location to Fix |
|---|-----|--------|-----------------|
| 1 | [Gap from Part A] | [Which claims affected] | [Where to add] |
| 2 | [Gap identified] | [Impact] | [Location] |

### Recommended Improvements (Strengthen Application)

| # | Improvement | Benefit |
|---|-------------|---------|
| 1 | [Improvement] | [How it helps] |

---

## 4. Specification Amendments

### Amendment 1: [Title]

**Insert at:** [Location in disclosure]
**Purpose:** [Why needed]

```
[Exact text to add to the specification]
```

### Amendment 2: [Title]

**Insert at:** [Location]
**Purpose:** [Why needed]

```
[Exact text to add]
```

---

## 5. Conclusion

**Enablement Status:** [ENABLED | PARTIALLY ENABLED | NOT ENABLED]

**Confidence:** [HIGH | MEDIUM | LOW]

**Prosecution Risk:**
| Risk Type | Level | Explanation |
|-----------|-------|-------------|
| 112(a) rejection | [Low/Medium/High] | [Why] |
| Examiner questions | [List likely questions] | |

**Recommendation:** [Proceed as-is | Proceed with amendments | Major revision needed]

**Next Step:** [Clarity Review / Apply amendments first]

---

*Enablement check complete. Ready for corpus validation (Pass 2).*
```

## Execution Instructions

1. **READ** Part A output first - understand gaps already identified
2. **READ** disclosure for context
3. **ANALYZE** using Wands Factors framework
4. **WRITE** the output file to `12-enablement-part-b.md`

**CRITICAL:** Write the actual analysis. Do NOT say "I will analyze" - actually do it and write the file.

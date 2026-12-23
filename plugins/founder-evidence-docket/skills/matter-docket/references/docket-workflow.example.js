// OPTIONAL REFERENCE ONLY. Nothing in this plugin depends on it or on any multi-agent tool.
// It shows one way to run the roles in references/roles.md in parallel where such a tool exists.
// Skeleton of a docket read-verify-reconcile run (Claude Code Workflow tool script). Briefs: roles.md;
// Record shape: record-shape.md. Comments marked [NOTE] state a rule the run must keep.
export const meta = {
  name: 'matter-docket-read-verify',
  description: 'Read, translate and adversarially verify every document and voice note; reconcile; then chronology, decisions with a skeptic, gaps',
  phases: [{ title: 'Documents' }, { title: 'Voice' }, { title: 'Law' }, { title: 'Synthesis' }],
}
const ROOT = args.root                     // the user's own working folder; never a shared drive
const UNITS = args.units                   // e.g. ['U01', ...] from units.json
const HARD = new Set(args.hardScriptUnits) // title papers in a script the user cannot read
const CHEAP_READ = new Set(args.cheapReadUnits || []) // clean, typed, English units
const NVOICE = args.voiceBatches
const S = args.schemas                     // schemas.json loaded by the caller
const P = args.prompts                     // functions built from prompts.md

phase('Documents')
const docsP = pipeline(UNITS,
  (uid) => agent(P.reader(uid), { label: `read:${uid}`, phase: 'Documents', schema: S.reader_entry, ...(CHEAP_READ.has(uid) ? { model: 'sonnet' } : {}) }),
  async (reader, uid) => {
    if (!reader) return null
    const verdicts = HARD.has(uid)
      ? await parallel([
          () => agent(P.verifier(uid, reader, 'script and numbers'), { label: `verifyA:${uid}`, phase: 'Documents', schema: S.verifier_verdict }),
          () => agent(P.verifier(uid, reader, 'legal meaning and overclaims'), { label: `verifyB:${uid}`, phase: 'Documents', schema: S.verifier_verdict }),
        ])
      : [await agent(P.verifier(uid, reader, 'every figure, name and date; overclaimed meaning'), { label: `verify:${uid}`, phase: 'Documents', schema: S.verifier_verdict })]
    // [NOTE] reconcile whenever any verifier found something, not only for hard-script units.
    const found = verdicts.some(v => v && ((v.corrections || []).length || (v.missed_facts || []).length))
    const final = found ? await agent(P.reconcile(uid, reader, verdicts), { label: `reconcile:${uid}`, phase: 'Documents', schema: S.reader_entry }) : reader
    return { uid, reader, verdicts, final }
  })

const voiceP = pipeline(Array.from({ length: NVOICE }, (_, i) => i),
  (i) => agent(P.voice(i), { label: `voice:${i}`, phase: 'Voice', schema: S.voice_translation, model: 'sonnet' }),
  async (t, i) => t ? { batch: i, t, v: await agent(P.voiceVerify(i, t), { label: `voice-verify:${i}`, phase: 'Voice', schema: S.voice_verify }) } : null)
// [NOTE] apply voice corrections before the digest; do not only print them.

const lawP = args.lawParts ? parallel(args.lawParts.map(p => () => agent(P.law(p), { label: `law:${p}`, phase: 'Law', schema: S.law_check }))) : Promise.resolve([])
const [docs, voice, law] = await Promise.all([docsP, voiceP, lawP])

phase('Synthesis')
// Digest from FINAL (reconciled) entries only.
const docDigest = docs.filter(Boolean).flatMap(d => (d.final.entries || []).map(e => ({ id: e.id, title: e.title, date: e.date, meaning: e.meaning, key_facts: (e.key_facts || []).slice(0, 25) })))
const voiceDigest = voice.filter(Boolean).flatMap(b => (b.t.notes || []).map(n => ({ id: n.id, time: n.time, speaker: n.speaker, summary: n.summary, items: n.numbers_names_decisions || [] })))
const [chrono, adrDraft] = await parallel([
  () => agent(P.chronology(docDigest, voiceDigest), { label: 'chronology', phase: 'Synthesis', schema: S.chronology }),
  () => agent(P.adrs(docDigest, voiceDigest, args.seedDecisions || []), { label: 'adrs', phase: 'Synthesis', schema: S.decision_records }),
])
const adrCheck = adrDraft ? await agent(P.adrSkeptic(adrDraft), { label: 'adr-skeptic', phase: 'Synthesis', schema: S.decision_check }) : null
// [NOTE] apply the skeptic's fixes in this run, not in a second workflow.
const adrs = adrCheck ? await agent(P.adrApply(adrDraft, adrCheck), { label: 'adrs-final', phase: 'Synthesis', schema: S.decision_records }) : adrDraft
const gaps = await agent(P.gaps(docDigest, law), { label: 'gaps', phase: 'Synthesis', schema: S.gaps })
return { documents: docs.filter(Boolean).length, chronology: chrono && chrono.events.length, adrs: adrs && adrs.adrs.length, gaps: gaps && gaps.missing.length }

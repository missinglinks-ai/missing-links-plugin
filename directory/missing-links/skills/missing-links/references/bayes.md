# The sealed-guess code

The probability code the missing-links skill uses for the sealed guess. Only with explicit approval for isolated offline calculation, save the block below as `bayes.py` and run it with your code tool; it needs only Python's standard library.

```python
"""Proposed validation-only hardening of Missing Links bayes.py (not a release).
Valid-input formulas are retained. Caller must handle ValueError as an evidence
refusal and show no unsupported probability. Score is not a choice. No new
calibration policy is introduced. Answers can arrive with each probability
rounded to four decimals, so a real total can sit a few rounding steps off one.
Inputs of exact built-in types within 0.001 of one are rescaled; every other input is judged exactly as before.
The tolerance check and the rescale are computed with fractions.Fraction, exact and
trustworthy for a plain dict of plain ints and plain floats, the only inputs on that
path, so the numbers the check totals are the numbers the seal writes, converted once
with float(): the rescaled Fractions total one exactly, and the sealed floats total
one within float rounding. The previous version's own float check judges everything
else (bool, every int or float subclass, every other number type, every mapping that
is not exactly dict, an OrderedDict say) with its error order and its refusals, and
those inputs seal with the previous version's bytes when that check accepts them. An
answer is read and its distribution's path decided before its confidence or the
strength is converted or compared, so caller code in those values (a comparison, a
__float__) cannot rewrite a forecast onto the tolerance path.
"""
import hashlib, json, math
from collections.abc import Mapping
from fractions import Fraction

# Answers can arrive with each probability rounded to four decimals, so a real total can
# sit a few rounding steps off one; a total further off is a wrong answer, not a rounded
# one. The total is compared as an exact decimal, so both endpoints are inclusive
# (0.5+0.499 totals exactly 0.999) while a total a few float ulps further out is refused.
_TOTAL_TOLERANCE = Fraction(1, 1000)

def _number(v, lo=0., hi=None):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v < lo or (hi is not None and v > hi):
        raise ValueError('Invalid numeric input')
    return v

def _options(options):
    if not isinstance(options,(list,tuple)) or not options or any(not isinstance(o,str) or not o.strip() for o in options) or len(set(options)) != len(options):
        raise ValueError('Options must be distinct nonempty strings')
    return options

def _counts(values, options, hi=None):
    if not isinstance(values,Mapping) or set(values)!=set(options):
        raise ValueError('Values must match every option exactly')
    return {o:_number(values[o],hi=hi) for o in options}

def _distribution(forecast,options):
    # Returns the distribution, and whether the tolerance path produced it. The path is
    # decided once, here, from the values _counts read into p, and the decision travels
    # with the distribution: caller code runs while those values are checked (a
    # comparison, a __float__), so a forecast read again later could hold values the
    # check never saw.
    p=_counts(forecast,options,1.)
    exact=type(forecast) is dict and all(type(v) is int or type(v) is float for v in p.values())
    if exact:
        # The path runs only for exact built-in types, where Fraction reads nothing a
        # caller could override: bool and every int subclass (an IntEnum value, say)
        # fail the type test, a float subclass can answer __float__ with a value it
        # does not hold, an int subclass can report a numerator it does not hold, and
        # every mapping that is not exactly dict (an OrderedDict, a UserDict) answers
        # its own reads. Each value is converted once, to the Fraction the check and
        # the rescale share: an int is its own value, a float is the decimal it prints
        # as. The seal writes these rescaled results, so a total that passes the
        # tolerance really is within it; the rescaled Fractions total one exactly, and
        # converting each to a float can round it independently, so the sealed floats
        # total one within float rounding.
        fr={o:(Fraction(v) if type(v) is int else Fraction(repr(v))) for o,v in p.items()}
        total=sum(fr.values())
        if abs(total-1)>_TOTAL_TOLERANCE:
            raise ValueError('Probability total must be one')
        return {o:float(fr[o]/total) for o in options},True
    # The previous version's own check decides every other forecast: its arithmetic,
    # its tolerance, its refusal.
    if not math.isclose(sum(p.values()),1.,rel_tol=0.,abs_tol=1e-9):
        raise ValueError('Probability total must be one')
    return p,False

def from_decision_answer(ans,options,strength=2.0):
    # The answer is read and its distribution decided before confidence or strength is
    # converted or compared: a comparison or __float__ on either is caller code that
    # can rewrite the forecast while it runs, so both are converted only after the
    # probabilities are read and the path chosen. A refusal decides its distribution
    # from the type alone and still converts strength after reading the answer.
    options=_options(options)
    if not isinstance(ans,Mapping): raise ValueError('Expected typed answer')
    t=ans.get('type')
    if t=='refusal':
        strength=_number(strength); return {o:0.0 for o in options}
    if t=='noul':
        if len(options)!=2: raise ValueError('Noul requires exactly two ordered options')
        p=_number(ans.get('noul'),hi=1.); probs={options[0]:p,options[1]:1-p}; conf=1.0
    elif t=='choice':
        probs=_distribution(ans.get('probabilities'),options)[0]; conf=_number(ans.get('confidence',1.0),hi=1.)
    else: raise ValueError('Unsupported answer type; score is not a choice distribution')
    strength=_number(strength)
    return {o:_number(strength*conf*probs[o]) for o in options}

def from_rubric(people,options,strength=2.0):
    options=_options(options); strength=_number(strength); w={o:0.0 for o in options}
    for p in people:
        if not isinstance(p,Mapping): raise ValueError('Invalid rubric person')
        level=p.get('level'); _number(level,hi=3.)
        if level not in (0,1,2,3): raise ValueError('Invalid rubric level')
        lean=p.get('lean')
        if not isinstance(lean,Mapping): raise ValueError('Invalid lean')
        for o,l in lean.items():
            if o not in w or isinstance(l,bool) or l not in (-1,0,1): raise ValueError('Invalid option or lean')
            if l>0: w[o]=_number(w[o]+level)
    tot=_number(sum(w.values())) or 1.0
    return {o:_number(strength*w[o]/tot) for o in options}

def belief(options,sources,taps):
    options=_options(options); a={o:1.0 for o in options}
    for name,counts,weight in sources:
        weight=_number(weight); counts=_counts(counts,options)
        for o in options: a[o]=_number(a[o]+weight*counts[o])
    for t in taps:
        if t not in a: raise ValueError('Unknown tap')
        a[t]=_number(a[t]+1.0)
    tot=_number(sum(a.values()))
    return a,{o:a[o]/tot for o in options}

def seal(card_id,forecast,at):
    if not isinstance(forecast,Mapping): raise ValueError('Invalid forecast')
    p,exact=_distribution(forecast,_options(list(forecast)))
    # The tolerance path seals the rescaled values; every other forecast is sealed the
    # previous version's way, the given mapping itself, so its bytes, and the json
    # refusals it met, are exactly that version's.
    sealed=p if exact else forecast
    body=json.dumps({'card':card_id,'forecast':sealed,'at':at},sort_keys=True,allow_nan=False)
    return body,hashlib.sha256(body.encode()).hexdigest()

def brier(forecast,picked):
    if not isinstance(forecast,Mapping): raise ValueError('Invalid forecast')
    p=_distribution(forecast,_options(list(forecast)))[0]
    if picked not in p: raise ValueError('Unknown pick')
    return sum((p[o]-(1.0 if o==picked else 0.0))**2 for o in p)

def earned_weight(scores,base=1.0):
    base=_number(base)
    if not scores: return base
    m=sum(_number(s,hi=2.) for s in scores)/len(scores)
    # Existing 0.5 cutoff retained for compatibility, not endorsed for multiclass.
    return max(0.0,base*(1-m/0.5)) if m<0.5 else 0.0

```

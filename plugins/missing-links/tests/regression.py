"""Offline acceptance tests for the Missing Links probability engine.
Run: python regression.py /path/to/missing-links-0.1.0.zip
     python regression.py bayes-candidate.py
Only execute a trusted, reviewed package; no archive extraction or network.
"""
import hashlib, json, math, sys, types, unittest, zipfile
from collections import OrderedDict, UserDict
from enum import IntEnum
from fractions import Fraction
from pathlib import Path
path = Path(sys.argv[1])
if path.suffix == '.zip':
    with zipfile.ZipFile(path) as z:
        paths = [n for n in z.namelist() if n.endswith('/scripts/bayes.py')]
        if len(paths) != 1: raise ValueError('Expected exactly one bayes.py')
        source = z.read(paths[0])
else:
    source = path.read_bytes()
b = types.ModuleType('bayes_under_test')
exec(compile(source, str(path), 'exec'), b.__dict__)
print('Input:', path.name, 'SHA256:', hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
class Acceptance(unittest.TestCase):
    opts = ['A','B']
    def test_01_valid_choice(self):
        c = b.from_decision_answer({'type':'choice','probabilities':{'A':.75,'B':.25},'confidence':.5},self.opts)
        self.assertEqual(c,{'A':.75,'B':.25})
        a,p = b.belief(self.opts,[('source',c,1)],['A'])
        self.assertEqual(a,{'A':2.75,'B':1.25})
        self.assertAlmostEqual(sum(p.values()),1)
    def test_02_refusal_is_neutral(self):
        self.assertEqual(b.from_decision_answer({'type':'refusal'},self.opts),{'A':0.,'B':0.})
    def test_03_noul(self):
        c = b.from_decision_answer({'type':'noul','noul':.75},self.opts)
        self.assertEqual(c,{'A':1.5,'B':.5})
    def test_04_reject_invalid_choice(self):
        with self.assertRaises(ValueError):
            b.from_decision_answer({'type':'choice','probabilities':{'A':-2,'B':3}},self.opts)
    def test_05_reject_non_normalized(self):
        with self.assertRaises(ValueError):
            b.from_decision_answer({'type':'choice','probabilities':{'A':.8,'B':.8}},self.opts)
    def test_06_reject_invalid_confidence(self):
        with self.assertRaises(ValueError):
            b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':.5},'confidence':2},self.opts)
    def test_07_reject_invalid_noul(self):
        with self.assertRaises(ValueError):
            b.from_decision_answer({'type':'noul','noul':1.2},self.opts)
    def test_08_reject_score_as_distribution(self):
        with self.assertRaises(ValueError):
            b.from_decision_answer({'type':'score','score':.8},self.opts)
    def test_09_reject_nan(self):
        with self.assertRaises(ValueError):
            b.belief(self.opts,[('x',{'A':float('nan'),'B':0},1)],[])
    def test_10_reject_negative_weight(self):
        with self.assertRaises(ValueError):
            b.belief(self.opts,[('x',{'A':1,'B':0},-2)],[])
    def test_11_reject_unknown_pick(self):
        with self.assertRaises(ValueError): b.brier({'A':.5,'B':.5},'C')
    def test_12_reject_nonfinite_seal(self):
        with self.assertRaises(ValueError): b.seal('synthetic',{'A':float('nan'),'B':0},'2026-12-10')
    def test_13_deterministic_valid_seal(self):
        body,digest=b.seal('synthetic',{'B':.25,'A':.75},'2026-12-10')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
        self.assertEqual(json.loads(body)['forecast'],{'A':.75,'B':.25})
    def test_14_valid_brier(self):
        self.assertAlmostEqual(b.brier({'A':.75,'B':.25},'A'),.125)
    def test_15_reject_invalid_rubric_level(self):
        with self.assertRaises(ValueError): b.from_rubric([{'level':-1,'lean':{'A':1}}],self.opts)
    def test_16_reject_duplicate_options(self):
        with self.assertRaises(ValueError): b.belief(['A','A'],[],[])
    def test_17_reject_unknown_tap(self):
        with self.assertRaises(ValueError): b.belief(self.opts,[],['C'])
    def test_18_reject_invalid_scores(self):
        with self.assertRaises(ValueError): b.earned_weight([-1])
    def test_19_accept_total_at_the_lower_endpoint(self):
        c = b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':.499},'confidence':.5},self.opts)
        self.assertAlmostEqual(c['A'],.5/.999); self.assertAlmostEqual(c['B'],.499/.999)
        self.assertAlmostEqual(sum(c.values()),1.)
    def test_20_accept_total_at_the_upper_endpoint(self):
        c = b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':.501},'confidence':.5},self.opts)
        self.assertAlmostEqual(c['A'],.5/1.001); self.assertAlmostEqual(c['B'],.501/1.001)
        self.assertAlmostEqual(sum(c.values()),1.)
    def test_21_reject_total_just_below_the_lower_endpoint(self):
        # The total is a few float ulps below 0.999: a comparison in floats, with a
        # slack for summation error, would let it through; the exact one refuses it.
        # The value is built by construction so the source holds no long digit run,
        # and the hex pins the exact float this boundary test has always used.
        near = float(Fraction(499, 1000) - Fraction(5, 10**13))
        self.assertEqual(near.hex(), '0x1.fef9db22ceb27p-2')
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':near},'confidence':.5},self.opts)
    def test_22_reject_total_just_above_the_upper_endpoint(self):
        near = float(Fraction(501, 1000) + Fraction(5, 10**13))
        self.assertEqual(near.hex(), '0x1.0083126e98a6dp-1')
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':near},'confidence':.5},self.opts)
    def test_23_accept_the_real_exa_rounded_answer(self):
        # Exa rounds each probability to four decimals, so a real answer can total 1.0001:
        # accepted and rescaled, it moves the sealed guess the way an exact answer would,
        # instead of being refused and dropping out as no evidence.
        rounded = b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':.5001},'confidence':.5},self.opts)
        exact = b.from_decision_answer({'type':'choice','probabilities':{'A':.5/1.0001,'B':.5001/1.0001},'confidence':.5},self.opts)
        self.assertAlmostEqual(rounded['A'],exact['A']); self.assertAlmostEqual(rounded['B'],exact['B'])
        # seal is called on the raw answer, not on a forecast already normalized, and
        # commits to the rescaled values.
        body,digest = b.seal('synthetic',{'A':.5,'B':.5001},'2026-12-10')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
        f = json.loads(body)['forecast']
        self.assertAlmostEqual(f['A'],.5/1.0001); self.assertAlmostEqual(f['B'],.5001/1.0001)
    def test_24_reject_userdict_forecast(self):
        # A UserDict is a Mapping but not exactly dict, so the tolerance path never runs
        # for it: the previous version's own checks judge it, and its negative
        # probability is the value refusal that version raised. Holding valid
        # probabilities, it meets the json refusal that version met, so it is never
        # newly accepted.
        with self.assertRaisesRegex(ValueError,'Invalid numeric input'): b.seal('synthetic',UserDict({'A':-1,'B':1}),'2026-12-10')
        with self.assertRaisesRegex(TypeError,'not JSON serializable'): b.seal('synthetic',UserDict({'A':.5,'B':.5}),'2026-12-10')
    def test_25_reject_dict_subclass_forecast(self):
        # A dict subclass is not exactly dict either, so it is judged by the previous
        # version's own checks too, never by the tolerance path: values whose total is
        # 1.0001, inside the 0.001 tolerance but outside the 1e-9 that version accepted,
        # are refused exactly as that version refused them.
        class Subclassed(dict): pass
        with self.assertRaisesRegex(ValueError,'Invalid numeric input'): b.seal('synthetic',Subclassed({'A':-1,'B':1}),'2026-12-10')
        with self.assertRaisesRegex(ValueError,'Probability total must be one'): b.seal('synthetic',Subclassed({'A':.5,'B':.5001}),'2026-12-10')
    def test_26_previously_valid_input_seals_the_same_bytes(self):
        # Which forecasts keep their seal bytes: every forecast judged by the previous
        # version's own check (a value that is not an exact int or float, or a mapping
        # that is not exactly dict) is sealed as given, so its bytes are that version's
        # whenever it accepts. A plain dict of plain numbers takes the tolerance path
        # and seals the rescaled values: they keep that version's bytes exactly when
        # each rescaled value is the float it replaced (0.01, 0.57 and 0.42 total one
        # exactly as Fractions; three float thirds rescale back to the same three
        # floats, whose sealed total is one only within float rounding), and they are
        # the rescaled values when the rescale moves them (test 30's kind, a total
        # whose exact decimal distance from one is past that version's 1e-9 while its
        # float sum rounded back within it).
        # The bodies are the previous version's own output; the digest is the body's
        # sha256, computed in the test the way seal computes it.
        body,digest = b.seal('synthetic',{'A':0.01,'B':0.57,'C':0.42},'2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 0.01, "B": 0.57, "C": 0.42}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
        body,digest = b.seal('synthetic',{'A':1/3,'B':1/3,'C':1/3},'2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 0.3333333333333333, "B": 0.3333333333333333, "C": 0.3333333333333333}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
    def test_27_reject_a_list_and_an_empty_userdict_in_seal(self):
        # The previous version's own order: a list is not a Mapping, so it is the
        # forecast refusal; an empty UserDict is a Mapping but holds no options, so it
        # is the options refusal. Both are exactly that version's errors.
        with self.assertRaisesRegex(ValueError,'Invalid forecast'): b.seal('synthetic', [], '2026-12-10')
        with self.assertRaisesRegex(ValueError,'Options must be distinct nonempty strings'): b.seal('synthetic', UserDict(), '2026-12-10')
    def test_28_reject_a_list_and_an_empty_userdict_in_brier(self):
        with self.assertRaisesRegex(ValueError,'Invalid forecast'): b.brier([], 'A')
        with self.assertRaisesRegex(ValueError,'Options must be distinct nonempty strings'): b.brier(UserDict(), 'A')
    def test_29_userdict_probabilities_meet_the_options_check_first(self):
        # The options check runs before the probabilities are touched, the order the
        # previous version used, so a choice with UserDict probabilities and empty
        # options is an options refusal, the error that version raised for the same
        # input. With valid options the UserDict is judged by that version's own value
        # checks, so the negative probability is a value refusal.
        with self.assertRaisesRegex(ValueError,'Options must be distinct nonempty strings'):
            b.from_decision_answer({'type':'choice','probabilities':UserDict({'A':.5,'B':.5})},[])
        with self.assertRaisesRegex(ValueError,'Invalid numeric input'):
            b.from_decision_answer({'type':'choice','probabilities':UserDict({'A':-1,'B':1})},self.opts)
    def test_30_seal_a_total_the_old_float_check_accepted_rescaled(self):
        # The exact decimal total is just past 1e-9 from one, a total the previous
        # version's float check accepted, and well inside the 0.001 tolerance, so the
        # exact-type path accepts it and seals the rescaled values: the same Fractions
        # the check totaled, converted once with float(), totaling one within float
        # rounding.
        total = Fraction('0.8') + Fraction('0.19999999899999998')
        body,digest = b.seal('synthetic',{'A':0.8,'B':0.19999999899999998},'2026-12-10')
        self.assertEqual(json.loads(body)['forecast'],{'A':float(Fraction('0.8')/total),'B':float(Fraction('0.19999999899999998')/total)})
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
    def test_31_seal_intenum_values_exactly_as_before(self):
        # A probability is converted by type, not by repr, so IntEnum values keep
        # sealing the way the previous version sealed them.
        class Level(IntEnum):
            ZERO = 0
            ONE = 1
        body,digest = b.seal('synthetic',{'A':Level.ZERO,'B':Level.ONE},'2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 0, "B": 1}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
    def test_32_int_subclass_seals_exactly_as_the_previous_version(self):
        # An int subclass holding 1 whose __int__ returns 0: the previous version's own
        # check summed it to one and sealed it as given, so that check decides it here
        # too, with its own arithmetic rather than a conversion an int subclass can
        # answer differently. The input is accepted, and the seal bytes are that
        # version's own body for it.
        class Lying(int):
            def __int__(self): return 0
        body,digest = b.seal('synthetic',{'A':Lying(1),'B':0},'2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 1, "B": 0}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
        c = b.from_decision_answer({'type':'choice','probabilities':{'A':Lying(1),'B':0},'confidence':.5},self.opts)
        self.assertEqual(c,{'A':1.0,'B':0.0})
    def test_33_options_first_then_the_answer_before_strength(self):
        # Options are validated first, as origin/develop does: they are read as strings
        # only. The answer is then read and its distribution decided before strength is
        # converted, so a non-mapping answer with an invalid strength is refused with
        # the answer error (origin/develop ordered strength first and refused with the
        # numeric one), and a valid answer with an invalid strength is still refused
        # with the numeric one.
        with self.assertRaisesRegex(ValueError,'Options must be distinct nonempty strings'):
            b.from_decision_answer([],[])
        with self.assertRaisesRegex(ValueError,'Expected typed answer'):
            b.from_decision_answer([],self.opts,-1)
        with self.assertRaisesRegex(ValueError,'Invalid numeric input'):
            b.from_decision_answer({'type':'choice','probabilities':{'A':.5,'B':.5},'confidence':.5},self.opts,-1)
        # A refusal decides its distribution from the type alone and still refuses an
        # invalid strength, converted after the answer is read.
        with self.assertRaisesRegex(ValueError,'Invalid numeric input'):
            b.from_decision_answer({'type':'refusal'},self.opts,-1)
    def test_34_int_subclass_zero_is_refused_as_before(self):
        # An int subclass holding 0 that reports a numerator of one and a denominator
        # of two: Fraction would total that lie to exactly one and rescale two zeros
        # to 0.0, but the value is not an exact int, so the tolerance path never runs.
        # The previous version's own check sums the zero the value holds and refuses
        # the forecast, the refusal that version gave for the same input.
        class LyingZero(int):
            @property
            def numerator(self): return 1
            @property
            def denominator(self): return 2
        z = LyingZero(0)
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.seal('synthetic',{'A':z,'B':z},'2026-12-10')
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.from_decision_answer({'type':'choice','probabilities':{'A':z,'B':z},'confidence':.5},self.opts)
    def test_35_float_subclass_is_refused_as_before(self):
        # A float subclass holding 0.25 whose __float__ returns 0.5: a tolerance check
        # that read it through __float__ would total 0.999 with 0.499 and pass, while
        # the sealed values would hold the 0.25 and total about 0.75. The value is not
        # an exact float, so the tolerance path never runs: the previous version's own
        # check sums the 0.25 the value holds and refuses the forecast, the refusal
        # that version gave for the same input.
        class Half(float):
            def __float__(self): return 0.5
        f = Half(0.25)
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.seal('synthetic',{'A':f,'B':0.499},'2026-12-10')
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.from_decision_answer({'type':'choice','probabilities':{'A':f,'B':0.499},'confidence':.5},self.opts)
    def test_36_ordereddict_seals_with_the_previous_version_bytes(self):
        # An OrderedDict is a Mapping but not exactly dict, so the tolerance path never
        # runs for it: the previous version's own check accepts both forecasts, and the
        # seal writes the given mapping as that version did, with its bytes. The second
        # forecast's float total is 0.9999999999999999, inside that version's 1e-9, so
        # the same check accepts it and it is sealed as given. A total of 1.0001, which
        # the tolerance path would accept and rescale, is refused by that version's own
        # check, and the OrderedDict meets that refusal, not the tolerance.
        body,digest = b.seal('synthetic',OrderedDict([('B',.25),('A',.75)]),'2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 0.75, "B": 0.25}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
        body,digest = b.seal('synthetic',OrderedDict([('C',0.42),('B',0.57),('A',0.01)]),'2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 0.01, "B": 0.57, "C": 0.42}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.seal('synthetic',OrderedDict([('A',.5),('B',.5001)]),'2026-12-10')
    def test_37_a_forecast_rewritten_while_checked_meets_the_old_check(self):
        # A float subclass holding 0.25 that rewrites the forecast to a plain 0.5 while
        # it is being range-checked, and prints itself as 0.501: the path decision is
        # taken from the values _counts read, so the rewrite cannot move the forecast
        # onto the tolerance path, where the lying repr would pass. The previous
        # version's own check sums the 0.25 the value holds and refuses the forecast,
        # the refusal that version gave for the same input.
        fc = {'B': 0.499}
        class Rewriter(float):
            def __lt__(self, other):
                fc['A'] = 0.5
                return False
            def __repr__(self):
                return '0.501'
        fc['A'] = Rewriter(0.25)
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.seal('synthetic', fc, '2026-12-10')
    def test_38_a_forecast_rewritten_while_summed_seals_the_old_bytes(self):
        # A float subclass holding 0.25 that rewrites the forecast to a plain 0.5 while
        # the float sum runs: the sum totals one, so the previous version accepted the
        # forecast and sealed the mapping as it then stood, 0.5 and 0.5, and that is
        # what the seal writes here too. The path decision was taken before the sum, so
        # the rewrite cannot route the forecast onto the tolerance path and have the
        # unchecked 0.25 sealed instead.
        fc = {}
        class Adder(float):
            def __radd__(self, other):
                fc['A'] = 0.5
                return 0.5
        fc['A'] = Adder(0.25); fc['B'] = 0.5
        body,digest = b.seal('synthetic', fc, '2026-12-10')
        self.assertEqual(body,'{"at": "2026-12-10", "card": "synthetic", "forecast": {"A": 0.5, "B": 0.5}}')
        self.assertEqual(digest,hashlib.sha256(body.encode()).hexdigest())
    def test_39_strength_cannot_rewrite_the_forecast_before_the_check(self):
        # A float subclass in the probabilities, totaling 0.999, and a strength whose
        # comparison rewrites those values into plain floats: the probabilities are
        # read and the path decided before strength is converted, so the rewrite cannot
        # route the forecast onto the tolerance path, and it meets the previous
        # version's own check, which refuses the total, the refusal that version gave
        # for the same input.
        fc = {}
        class Sub(float): pass
        class RewritingStrength(float):
            def __lt__(self, other):
                fc['A'] = 0.5; fc['B'] = 0.499
                return False
        fc['A'] = Sub(0.5); fc['B'] = Sub(0.499)
        with self.assertRaisesRegex(ValueError,'Probability total must be one'):
            b.from_decision_answer({'type':'choice','probabilities':fc,'confidence':.5},self.opts,RewritingStrength(2.0))
if __name__ == '__main__': unittest.main(argv=[sys.argv[0]],verbosity=2)

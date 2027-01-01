"""Regression tests for accounting, experiment integrity and the narrow evidence guard."""
import unittest
import analyze as a
from guard import contains_amount, supports
from rotate import rotate

Q = 'What is the parking cap?'
P = 'The breakfast cap is $15. The dinner cap is $70. Receipts must be filed within 30 days.'


class Guard(unittest.TestCase):
    def test_breakfast_is_not_parking(self):
        self.assertTrue(contains_amount(P, '$15'))
        self.assertFalse(supports(P, Q, '$15'))
        self.assertTrue(supports(P + ' The parking cap is $15.', Q, '$15'))

    def test_substring(self):
        self.assertFalse(contains_amount('The parking cap is $150.', '$15'))
        self.assertFalse(supports('The parking cap is $150.', Q, '$15'))

    def test_reversed_dates(self):
        p = 'From April 2027 onward, the parking cap is $50. Through 2026, the parking cap was $70.'
        self.assertTrue(supports(p, 'What is the parking cap in December 2026?', '$70'))
        self.assertFalse(supports(p, 'What is the parking cap in March 2027?', '$50'))
        self.assertTrue(supports(p, 'What is the parking cap in April 2027?', '$50'))
        self.assertFalse(supports(p, 'What is the parking cap in April 2027?', '$70'))

    def test_role(self):
        p = 'For employees, the taxi cap is $30. For interns, the taxi cap is $10.'
        self.assertFalse(supports(p, 'What is the taxi cap for interns?', '$30'))
        self.assertTrue(supports(p, 'What is the taxi cap for employees?', '$30'))
        self.assertFalse(supports(p, 'What is the taxi cap for managers?', '$30'))

    def test_conflict_or_unsupported_syntax(self):
        for p in ('The parking cap is $30. The parking cap is $40.',
                  'The parking cap is $30. This rate has been withdrawn.',
                  'The parking cap is $30 per hour.', 'The parking cap is €30.'):
            with self.subTest(p=p):
                self.assertFalse(supports(p, Q, '$30'))

    def test_known_false_negative(self):
        # Fail closed. Valid paraphrases need a reviewer too.
        self.assertFalse(supports('Parking is limited to $15.', Q, '$15'))

    def test_decimal_amounts(self):
        self.assertTrue(supports('The parking cap is $15.25.', Q, '$15.25'))


class Accounting(unittest.TestCase):
    def test_no_guessing_advantage(self):
        self.assertEqual(a.outcome('E', 'E'), 'correct')
        self.assertEqual(a.outcome('D', 'E'), 'wrong')
        self.assertEqual(a.outcome('E', 'C'), 'review')
        self.assertEqual(a.outcome('?', 'E'), 'review')
        self.assertEqual(a.letter('  c\n'), 'C')
        for bad in ('', 'ABC', 'A or B', 'A.', '$10'):
            self.assertEqual(a.letter(bad), '?')

    def test_missing_or_duplicate(self):
        row = dict(id='r', ms=1, raw='B')
        rec = {'metadata': {'promptFileSha256':'x'}, 'rows': [row, row]}
        for ids, sha in [(['r'], 'x'), (['r', 's'], 'x'), (['r'], 'mismatch')]:
            with self.assertRaises(ValueError):
                a.responses(rec, ids, sha)

    def test_scenario(self):
        a1 = dict(wrong=50,review=0)
        b = dict(wrong=0,review=0)
        self.assertEqual(a.cost(a1,b,80), dict(localUSD=100,cloudUSD=100,crossover=80))
        self.assertIsNone(a.cost(a1,a1)['crossover'])
        self.assertIsNone(a.cost(b,a1)['crossover'])
        with self.assertRaises(ValueError):
            a.cost(a1,b,review=-1)

    def test_semantic_rotation(self):
        q = a.read('prompts.json')[4]['prompt']
        self.assertEqual(rotate(rotate(rotate(rotate(q)))), q)
        for before, after in zip('ABCDE','BCDAE'):
            self.assertEqual(a.amount(q,before), a.amount(rotate(q),after))
        result = a.stress([dict(prompt=q,id='a',local='D',rotated='A',gold='E'),
                           dict(prompt=q,id='b',local='D',rotated='D',gold='E')], 'local', 'rotated')
        self.assertEqual(result['stableWrong'],1)
        self.assertEqual(result['changed'],1)
        self.assertEqual(result['firstId'],'b')

    def test_published_repeats_and_spins(self):
        from stability import stability
        measured = stability()
        for m in ('0.5B','3B'):
            self.assertEqual(measured[m+' repeat differences'], [])
        self.assertEqual(measured['0.5B correct by order'], [44,43,38,45])
        self.assertEqual(measured['0.5B correct in every order'], 9)
        self.assertEqual(measured['0.5B changed across four orders'], 90)

    def test_results_match_traces(self):
        if not (a.ROOT/'results.json').exists():
            self.skipTest('Run analyze.py to generate results.json')
        report = a.build()
        self.assertEqual(a.read('results.json'),report)
        for k in ('cloud','local','other'):
            s = report[k]
            self.assertEqual(s['correct']+s['wrong']+s['review'],100)
            self.assertEqual(sum(s['byKind'].values()),s['correct'])
            self.assertLessEqual(s['unsupported'],20)
            self.assertLessEqual(s['evidence']['wrongBound'],s['evidence']['wrong'])
        for k in ('rotation','otherRotation'):
            self.assertEqual(sum(report[k][s] for s in
                                 ('changed','stableWrong','stableCorrect','stableReview')),100)


if __name__ == '__main__':
    unittest.main()

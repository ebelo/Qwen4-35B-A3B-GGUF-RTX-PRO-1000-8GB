import unittest

from dispatch import summarize


def note(key, n=1, scope=(6, 1)):
    return dict(key=key, scope=scope, n=n)


class DispatchTests(unittest.TestCase):
    def test_eager_does_not_imply_verifier_pdl(self):
        report = summarize(dict(launches={'T6/k1': 10}, counts=[
            note('win pdl=0 side_mixer=2 side_proj=1'),
            note('pdl: launch with a programmatic edge', 807, (-1, -1)),
        ]))
        self.assertEqual(report['eager']['programmatic'], 807)
        self.assertEqual(report['T6/k1'], dict(window='pdl=0', launches=10,
                                              programmatic=0, ordinary=0))

    def test_capture_is_not_replay(self):
        report = summarize(dict(launches={'T2/k1': 5}, counts=[
            note('win pdl=1 side_mixer=2 side_proj=1'),
            note('pdl: launch with a programmatic edge', 5),
            note('pdl: ordinary launch inside a PDL window (reason)', 2),
        ]))
        self.assertEqual(report['T6/k1'], dict(window='pdl=1', launches=0,
                                              programmatic=5, ordinary=2))
        self.assertEqual(report['T2/k1']['window'], 'unknown')

    def test_recaptures_and_unrelated_notes(self):
        report = summarize(dict(launches={}, counts=[
            note('win pdl=1 side_mixer=2'), note('win pdl=0 side_mixer=2'),
            note('private file path'),
        ]))
        self.assertEqual(report['T6/k1']['window'], 'mixed')
        self.assertNotIn('private', str(report))


if __name__ == '__main__':
    unittest.main()
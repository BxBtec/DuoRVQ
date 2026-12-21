"""Failure cases for the paired schedule, output identity and decision rule."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
import study as s
from common_wf import readcsv, writerows, sha


class TestP1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = s.e.DATA
        cls.rows, cls.models, _ = s.e.inputs(cls.src)
        cls.raw = readcsv(cls.src/'timings.csv')
        cls.device = sha(cls.src/'device.json')
        cls.summary = s.validated(cls.src)['summary']

    def rejected(self, raw, columns=None):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/'data.csv'
            writerows(f, raw, columns)
            with self.assertRaises(ValueError):
                s.receipts(f, self.rows, self.device)

    def test_coverage_and_order(self):
        raw = self.raw
        for broken in (raw[:-1], raw+[raw[-1]], raw[:1]+raw[:1]+raw[2:], raw[1:2]+raw[:1]+raw[2:]):
            self.rejected(broken)
        self.rejected(raw, list(raw[0])+['unscheduled'])

    def test_receipts(self):
        for key in ('lm_f32','ec6x_f32','lm_hash','ec6x_hash','device','plan','id','panel'):
            with self.subTest(key=key):
                self.rejected([dict(self.raw[0], **{key:'0'*64})]+self.raw[1:])
        for key in s.TIMERS:
            for value in ('0','-2','3.1','01',''):
                self.rejected([dict(self.raw[0], **{key:value})]+self.raw[1:])
        for change in [dict(repeat='1'),dict(seq='2'),dict(first='ec6x' if self.raw[0]['first']=='lm' else 'lm'),
                       dict(ended=self.raw[0]['started']),dict(ended=self.raw[2]['ended'])]:
            self.rejected([dict(self.raw[0], **change)]+self.raw[1:])

    def test_loss_tie_and_unequal_lengths(self):
        records = [dict(lm_bytes=a,ec6x_bytes=b,lm_cpu=c,ec6x_cpu=d)
                   for a,b,c,d in [(9,7,12,9),(10,11,4,4),(17,16,3,4)]]
        cpu = s.outcomes(records,'cpu')
        self.assertEqual([cpu[k] for k in ('wins','ties','losses','joint_wins')], [1,1,1,1])
        self.assertAlmostEqual(cpu['gain'], 200/19)
        self.assertNotEqual(cpu['median'],cpu['gain'])

    def test_strict_decisions(self):
        summary = deepcopy(self.summary)
        mock = dict(lm_bytes=10,ec6x_bytes=9)
        for p in s.b.VALIDATION:
            for m in ('cpu','bytes'):
                summary[p][m].update(lm_sum=12,ec6x_sum=11,adjusted=[0.1,1])
        summary['historical']['cpu']['ec6x_sum'] = 1e20
        self.assertTrue(s.decide(summary,mock)['supported'])
        self.assertFalse(s.decide(summary,dict(mock,ec6x_bytes=10))['supported'])
        for p in s.b.VALIDATION:
            for m in ('cpu','bytes'):
                for change in [dict(adjusted=[0,1]),dict(adjusted=[-1,1]),dict(ec6x_sum=12)]:
                    x = deepcopy(summary)
                    x[p][m].update(change)
                    self.assertFalse(s.decide(x,mock)['supported'])


if __name__ == '__main__':
    unittest.main()

"""Offline adversarial checks on copies of the P2 data. Does not require a reader or audio."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

import mp3_stats as s
from common_wf import readcsv, writerows, read, save


class Integrity(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        for item in s.p.DIR.iterdir():
            if item.is_file():
                shutil.copyfile(item,self.d/item.name)

    def change(self,name,fn):
        path=self.d/name
        rows=readcsv(path)
        fn(rows)
        writerows(path,rows)

    def check_error(self,message):
        with self.assertRaisesRegex(ValueError,message):
            s.verified(self.d)

    def test_complete(self):
        s.verified(self.d)

    def test_missing_track(self):
        self.change('files.csv',lambda rows:rows.pop())
        self.check_error('Coverage')

    def test_swapped_input(self):
        self.change('files.csv',lambda rows:rows[1].update(pcm=rows[0]['pcm']))
        self.check_error('Source or reconstruction')

    def test_off_by_one(self):
        self.change('files.csv',lambda rows:rows[0].update(lm_bytes=int(rows[0]['lm_bytes'])+1))
        self.check_error('Different Table 13 files')

    def test_missing_level(self):
        self.change('files.csv',lambda rows:rows[1].update(changed_l4=0,changed_l2=99999))
        self.check_error('Index change')

    def test_clock_order(self):
        self.change('clocks.csv',lambda rows:rows[0].update(first=rows[1]['first']))
        self.check_error('Unexpected order')

    def test_duplicates(self):
        self.change('clocks.csv',lambda rows:rows.__setitem__(1,rows[0]))
        self.check_error('Unexpected order')

    def test_wrong_synthesis(self):
        self.change('clocks.csv',lambda rows:rows[0].update(ec6x_f32=rows[1]['ec6x_f32']))
        self.check_error('Wrong output')

    def test_zero_cpu(self):
        self.change('clocks.csv',lambda rows:rows[0].update(lm_cpu_ns=0))
        self.check_error('Invalid clock')

    def test_model_identity(self):
        code=read(self.d/'clock.json')
        save(self.d/'clock.json',dict(code,driver='00'*32))
        self.check_error('P2 clock identity')

    def test_threads(self):
        code=read(self.d/'environment.json')
        save(self.d/'environment.json',dict(code,intra_op=2))
        self.check_error('Device budget')

    def test_edited_percentage(self):
        self.change('tracks.csv',lambda rows:rows[0].update(shift_pp=0))
        self.check_error('P2 analysis differs')

    def test_edited_timing(self):
        self.change('timing.csv',lambda rows:rows[0].update(saving_pct=0))
        self.check_error('P2 analysis differs')

    def test_percentages_use_totals(self):
        # A ratio of sums and a mean of per-track gains disagree on this fixture.
        def row(i,m,d,x,y):
            return dict(group=i,original_lm=m,original_ec6x=d,mp3_lm=x,mp3_ec6x=y,
                        shift_pp=s.percentage(x,y)-s.percentage(m,d),changed=1)
        data=s.aggregate([row('a',90,81,90,72),row('b',10,5,10,6)])
        self.assertEqual((data['original_pct'],data['mp3_pct'],data['shift_pp']),(14,22,8))
        self.assertEqual((data['up'],data['same'],data['down']),(1,0,1))


if __name__=='__main__':
    unittest.main()

"""Numerical unit tests for positive, null, adverse and mixed WF1 outcomes."""
from analysis import Draws,saving,estimates,verdict,np,BOOTSEED,assertf
import unittest

class Statistics(unittest.TestCase):
    def setUp(self):
        self.x=np.arange(24*8).reshape(24,8)+101
        self.draws=Draws(24,8,1200)

    def test_ratio(self):
        y=self.x.copy()
        y[5:]-=5
        y[2]+=10
        z=estimates(self.x,y,self.draws)
        self.assertEqual(z['wins'],19)
        self.assertEqual(z['losses'],1)
        self.assertEqual(z['ties'],4)
        self.assertAlmostEqual(z['saving_pct'],100*(19*5*8-10*8)/self.x.sum())
        self.assertNotAlmostEqual(z['saving_pct'],np.mean(saving(self.x,y)))

    def test_direction(self):
        for factor,expected in [(1,'inconclusive'),(.95,'above 1%'),(.995,'above zero'),(1.02,'reversal')]:
            z=estimates(self.x,self.x*factor,self.draws)
            self.assertEqual(verdict(z),expected)
            for field in ['adjusted_lo','adjusted_hi','artist95_lo','cross95_hi','loo_artist_min','seed_max']:
                self.assertAlmostEqual(z[field],100*(1-factor))
            self.assertEqual(verdict(dict(z,artists=23)),'insufficient cohort')

    def test_exact_draws_by_direct_indexing(self):
        rng=np.random.Generator(np.random.PCG64(BOOTSEED))
        a=rng.integers(0,24,(1200,24),dtype=np.int32)
        s=rng.integers(0,8,(1200,8),dtype=np.int32)
        y=(self.x%47)*3+27
        # Independent check. Explicitly index every artist-by-seed rectangle.
        xsum=self.x[a[:,:,None],s[:,None,:]].sum((1,2))
        ysum=y[a[:,:,None],s[:,None,:]].sum((1,2))
        rows=self.x[a].sum((1,2))
        col,cross=self.draws.sums(self.x)
        np.testing.assert_array_equal(xsum,cross)
        np.testing.assert_array_equal(rows,col)
        z=estimates(self.x,y,self.draws)
        q=np.quantile(saving(xsum,ysum),[1/120,119/120])
        np.testing.assert_allclose(q,[z['adjusted_lo'],z['adjusted_hi']])

    def test_seed_uncertainty(self):
        x=np.full((24,8),100.)
        y=np.tile([75,80,81,82,100,101,135,130],(24,1))
        z=estimates(x,y,self.draws)
        self.assertEqual(z['artist95_lo'],z['artist95_hi'])
        self.assertLess(z['adjusted_lo'],0)
        self.assertGreater(z['adjusted_hi'],0)
        self.assertEqual(z['positive_seeds'],4)
        self.assertAlmostEqual(z['seed_sd'],np.std(y[0],ddof=1))

    def test_invalid(self):
        for y in (np.where(self.x==102,0,self.x), self.x[:4], np.full_like(self.x,np.nan,dtype='f8')):
            with self.assertRaises(ValueError):estimates(self.x,y,self.draws)

if __name__=='__main__':unittest.main()

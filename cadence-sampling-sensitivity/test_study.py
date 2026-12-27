import unittest
from fractions import Fraction as F
import numpy as np
from collections import Counter
from study import watts,eligible,phase_estimates,quantile,kwh
from audit import percentile

class Controls(unittest.TestCase):
    def test_exact_watts_and_missing(self):
        self.assertEqual(watts(b'3.142'),3142);self.assertEqual(watts(b'?'),-1);self.assertEqual(watts(b''),-1)
        with self.assertRaises(ValueError):watts(b'3.1429')
    def test_complete_day(self):
        self.assertTrue(eligible([1]*1440,0));self.assertFalse(eligible([1]*1439,1));self.assertFalse(eligible([1]*1439+[-1],0))
    def test_constant(self):
        for c in (5,15,30,60):self.assertEqual(phase_estimates(np.full(1440,1000),c),([0]*c,1440//c))
    def test_linear_known_phases(self):
        errors,blocks=phase_estimates(np.arange(1440),5);self.assertEqual(errors,[-2880,-1440,0,1440,2880]);self.assertEqual(blocks,288)
    def test_interval_phase_controls(self):
        values=np.zeros(1440,dtype='int64');values[0]=60000
        err,_=phase_estimates(values,60);self.assertEqual(err[0],3540000);self.assertEqual(err[1:],[-60000]*59);self.assertEqual(sum(err),0)
    def test_exact_quantile(self):
        a=[0,1,2,3];self.assertEqual(quantile(a,F(9,10)),F(27,10));self.assertEqual(percentile(Counter(a),9,10),F(27,10));self.assertEqual(quantile([1],F(1,2)),1)
    def test_units_threshold(self):
        self.assertEqual(kwh(30000),'1/2');self.assertEqual(kwh(60000),'1');self.assertEqual(kwh(120000),'2')

if __name__=='__main__':unittest.main()

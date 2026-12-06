import datetime as dt
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import polars as pl

from run_cumulative_ic import calculate_ics, save_native_chart


class NativeICTests(unittest.TestCase):
    def test_native_chart_saves_png_with_installed_seaborn(self):
        ics = pl.DataFrame({'date':[dt.date(2010,2,1),dt.date(2010,3,1)],
                            'ic':[.1,.2], 'n':[100,100]})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'ic.png'
            save_native_chart(ics,'Synthetic monthly IC',path)
            self.assertGreater(path.stat().st_size,1000)
            self.assertEqual(path.read_bytes()[:8],b'\x89PNG\r\n\x1a\n')

    def test_native_monthly_alignment_and_negative_adjusted_returns(self):
        sample = pl.DataFrame({
            'month': [dt.date(2010,1,1)]*4+[dt.date(2010,3,1)]*4+[dt.date(2019,12,1)]*4,
            'barrid': ['A','B','C','D']*3, 'score':[1.,2.,3.,4.,4.,3.,2.,1.,1.,2.,3.,4.],
            'market_adjusted_return_next': [-2.,-.5,.1,.2,-.1,0.,.1,.2,1.,2.,3.,4.]})
        from run_cumulative_ic import sfp
        native = sfp.generate_alpha_ics
        with patch.object(sfp,'generate_alpha_ics', wraps=native) as called:
            result=calculate_ics(sample,'score')
        self.assertEqual(called.call_args.kwargs,{'method':'rank','window':1})
        self.assertEqual(result['date'].to_list(),[dt.date(2010,2,1),dt.date(2010,4,1)])
        self.assertAlmostEqual(result['ic'][0],1.)
        self.assertAlmostEqual(result['ic'][1],-1.)
        self.assertAlmostEqual(result['cumulative_ic'][-1],0.)
        self.assertEqual(result['n'].to_list(),[4,4])


if __name__=='__main__':
    unittest.main()

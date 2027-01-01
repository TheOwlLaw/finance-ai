from unittest import TestCase
from analysis.selector_split import blend,metrics


class SplitTests(TestCase):
    def test_combine_marks_before_taking_low(self):
        book = blend((.1,[.6,1.2,1.1]),(-.1,[1.4,.8,.9]))
        self.assertEqual(metrics(book),(0,0,1))

    def test_exit_cost_separate_from_close(self):
        net,dd,low = metrics((-.251,[1.25,.751]))
        self.assertAlmostEqual(net,-25.1)
        self.assertAlmostEqual(dd,100*(.749/1.25-1))
        self.assertEqual(low,.751)

    def test_reject_missing_sessions(self):
        with self.assertRaises(ValueError):
            blend((0,[1]),(0,[1,1]))

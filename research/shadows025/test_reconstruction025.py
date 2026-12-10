import unittest
from fractions import Fraction as F
from reconstruction025 import rank,projection,apply,joint_rank,crt,bounded_lifts

class Shadows025Tests(unittest.TestCase):
    def test_001_single_projection_noninjective(self):
        p=projection(4,3)
        self.assertEqual(rank(p),3)
        self.assertEqual(apply(p,[1,2,3,4]),apply(p,[1,2,3,99]))
    def test_002_complementary_joint_projection_injective(self):
        self.assertEqual(joint_rank([projection(4,3),projection(4,2)]),4)
    def test_003_repeated_shadow_preserves_common_kernel(self):
        p=projection(4,3)
        self.assertEqual(joint_rank([p,p]),3)
    def test_004_exact_rational_rank(self):
        self.assertEqual(rank([[F(1,3),F(1,7)],[F(2,3),F(2,7)]]),1)
    def test_005_crt_exact_class(self):
        moduli=[64,27,25]
        self.assertEqual(crt([721%m for m in moduli],moduli),(721,43200))
    def test_006_crt_infinite_ambiguity(self):
        self.assertNotEqual(721,721+43200)
        self.assertEqual([721%m for m in [64,27,25]],[(721+43200)%m for m in [64,27,25]])
    def test_007_known_bounds_restore_uniqueness(self):
        self.assertEqual(bounded_lifts(721,43200,0,43199),[721])
        self.assertEqual(bounded_lifts(721,43200,0,86400),[721,43921])
    def test_008_invalid_non_coprime_crt_rejected(self):
        with self.assertRaises(ValueError):crt([1,1],[64,16])

if __name__=="__main__":unittest.main(verbosity=2)

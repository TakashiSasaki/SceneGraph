"""Compare full-period suffix detection to an exhaustive reference."""
import random
import unittest

from tum_text_periods import inside_field, wider


def brute(text):
    best = (0,0,0)
    for width in range(1,len(text)//8+1):
        unit = text[-width:]
        if not unit.strip():
            continue
        count = 1
        while text.endswith(unit*(count+1)):
            count += 1
        if count >= 8 and width*count >= 64:
            best = max(best,(width*count,count,width))
    return best


class Period(unittest.TestCase):
    def test_wider_than_64_and_ends_partway_into_a_unit(self):
        word = "a"*134+"z"
        self.assertEqual(wider("!"+word*89+"a"*19), (135*89,89,135))
        self.assertEqual(wider("a"*63),(0,0,0))
        self.assertEqual(wider("a"*64),(64,64,1))
        self.assertEqual(wider("　"*100),(0,0,0))
        self.assertEqual(wider("1234567890"*7),(0,0,0))

    def test_reference_comparison_including_unicode_fields_and_rotation(self):
        rng = random.Random(20261229)
        for _ in range(350):
            pattern = "".join(rng.choices("あ場abc  ",k=rng.randrange(1,78)))
            text = "a"*rng.randrange(0,5) + pattern*rng.randrange(1,13)+pattern[:rng.randrange(0,len(pattern))]
            self.assertEqual(wider(text),brute(text))

    def test_do_not_assign_a_cross_field_loop_to_the_last_partial_value(self):
        tail = "_black"*20
        self.assertEqual(inside_field('{"label": "x'+tail,len(tail)), "label")
        self.assertEqual(inside_field('{"text":"a\\"b'+tail,len(tail)), "text")
        self.assertEqual(inside_field('{"label":"x'+tail+'"',len(tail)), "-")
        self.assertEqual(inside_field('{"label":"x'+tail,len(tail)+2), "-")
        self.assertEqual(inside_field("plain"+tail,len(tail)), "-")

    def test_longest_exact_suffix_wins(self):
        self.assertEqual(wider("ab"*128), (256,128,2))
        self.assertEqual(wider("!"+("abc"+"B"*80)*8),(664,8,83))
        self.assertEqual(wider("!"+("abc"+"B"*80)*8+"."),(0,0,0))


if __name__ == "__main__":
    unittest.main()

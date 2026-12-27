import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from production_catalog import rows_for

class Directions(unittest.TestCase):
    def test_split_across_ocr_lines_with_source_links(self):
        source = [
            dict(kind='title',id='a',text='Cake'),
            dict(kind='note',id='b',text='Bake at 350°F for 30 min. Cool on a'),
            dict(kind='note',id='c',text='rack. Spread with frosting.')
        ]
        _, steps = rows_for(source,'Cake')
        self.assertEqual([s['text'] for s in steps],
                         ['Bake at 350°F for 30 min.','Cool on a rack.','Spread with frosting.'])
        self.assertEqual([s['segments'] for s in steps],[['b'],['b','c'],['c']])

    def test_keep_abbreviation_with_ingredient(self):
        source = [dict(kind='note',id='a',text='Add 2 tsp. Vanilla and mix. Bake for 15 minutes.')]
        _, steps = rows_for(source,'Cake')
        self.assertEqual([s['text'] for s in steps],
                         ['Add 2 tsp. Vanilla and mix.','Bake for 15 minutes.'])

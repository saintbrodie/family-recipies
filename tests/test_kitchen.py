import sys, unittest, json, copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from kitchen import compile_book, reviewed_pages
from references import read, latest, reading_copy, clean_text, ids
from score_pilot import present

class KitchenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=compile_book(include_production=False)
        cls.docs={r['id']:r for r in cls.book['recipes']+cls.book['ephemera']}

    def test_strikes_are_silent_and_raw_is_unchanged(self):
        self.assertEqual(clean_text('add (crossed-out) sugar [crossed out] slowly'),'add sugar slowly')
        self.assertEqual(clean_text('1 [clipped] pecans'),'1 [clipped] pecans')
        p={'hint':'','segments':[dict(text='[crossed out: note]'),dict(text=' keep  spacing ')]}
        self.assertEqual(reading_copy(p)['segments'],[dict(text=' keep  spacing ')])
        self.assertEqual(len(p['segments']),2)
        self.assertNotIn('crossed out',json.dumps(self.book).lower())
        self.assertIn('[clipped]',json.dumps(self.docs['pecan-pie']['original']))

    def test_coverage(self):
        segments=[s['id'] for d in self.docs.values() for s in d['original']]
        self.assertCountEqual(segments,[s['id'] for i in ids for s in latest(i)['segments']])
        self.assertEqual(len(segments),289)
        self.assertEqual(len(self.docs['meatballs']['original']),17)
        self.assertEqual(self.docs['broccoli-soup']['photo_ids'],['0521','0522'])
        self.assertEqual(len(self.book['photos']),24)
        self.assertTrue(all(not p['approved'] for p in self.book['companions'].values()))
        self.assertTrue(all(r['provisional'] for r in self.docs['bakeless-1974']['ingredients'][:-1]))

    def test_estimates_stay_separate(self):
        d=self.docs['sloppy-joes']
        self.assertEqual(d['ingredients'][3]['quantity'],'42')
        self.assertEqual(d['notes']['bottle']['kind'],'Estimate')
        self.assertEqual(d['original'][5]['text'],'3 bottles ketchup (reg size)')
        self.assertIn('oleo',self.docs['icing']['original'][8]['text'])
        self.assertIn('margarine',self.docs['icing']['ingredients'][3]['item'])
        self.assertFalse(present('1 1/4 tsp pepper','1/4 tsp pepper'))

    def test_block_stale_edit(self):
        changed=copy.deepcopy(latest('0382'))
        changed['revision']+=1
        with patch('kitchen.latest',return_value=changed),self.assertRaises(ValueError):
            reviewed_pages(self.book)

    def test_production_quality_and_layout_css(self):
        css=Path('review/kitchen.css').read_text()
        for rule in ('.opening{display:grid','.grid{display:grid','.source{display:grid'):
            self.assertIn(rule,css)
        if not Path('data/production/recipe-groups.json').is_file():
            return
        full=compile_book(include_production=True)
        self.assertGreaterEqual(len(full['recipes']),190)
        self.assertFalse(any(r['id'].startswith('img-') for r in full['recipes']))
        self.assertGreaterEqual(len(full.get('aliases',{})),170)
        linked=sum(1 for r in full['recipes'] if r['people'])
        self.assertGreaterEqual(linked,30)
        for r in full['recipes']:
            self.assertFalse(r['title'].isupper(),r['title'])
            for field in ('ingredients','steps','variations'):
                for row in r.get(field,[]):
                    text=' '.join(str(row.get(k,'')) for k in ('quantity','unit','item','text','name'))
                    self.assertNotIn('[ingredient unclear]',text,r['id'])
                    self.assertNotRegex(text,r'[\x00-\x1f]|\\frac|\\rightarrow|\\text|rac\{|ightarrow|ext\{|\bbake\s+[234]:\d[05]\b',r['id'])

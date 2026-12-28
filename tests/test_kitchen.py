import sys, unittest, json, copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from kitchen import compile_book, reviewed_pages
from production_catalog import inline_method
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

    def test_cream_cheese_abbreviation_is_not_a_direction(self):
        self.assertIsNone(inline_method('8 oz Phil. Cream Cheese'))

    def test_cooking_review_links_estimates_variants_and_historical_sources(self):
        if not Path('data/production/cooking-review.json').is_file():
            self.skipTest('Private cooking review is unavailable')
        book = compile_book()
        recipes = {recipe['id']: recipe for recipe in book['recipes']}
        cake = recipes['eggless-milkless-cake']
        self.assertEqual(cake['cooking_review'], 'ready')
        self.assertEqual(cake['notes'][cake['steps'][-1]['note']]['kind'], 'Estimate')
        candy = recipes['hard-jack-candy-half-recipe']
        sugar = candy['ingredients'][0]
        self.assertEqual(sugar['segments'], ['0766-02'])
        self.assertEqual(candy['notes'][sugar['note']]['kind'], 'Estimate')
        region = next(line['box'] for line in candy['original'] if line['id'] == '0766-02')
        self.assertNotEqual(region, [0, 0, 1, 1])
        cheesecake = recipes['cheesecake']
        self.assertEqual(cheesecake['variations'][0]['segments'], ['0615-02'])
        self.assertIn('325°F', ' '.join(step['text'] for step in cheesecake['steps']))
        salsa = recipes['spicy-salsa']
        self.assertEqual(salsa['status'], 'historical')
        self.assertEqual(salsa['adaptation'], 'Cook and serve version')
        self.assertGreater(len(salsa['steps']), 1)
        self.assertIn('review-choice-salsa', salsa['notes']['review-adaptation']['sources'])
        self.assertIn('refrigerate', salsa['steps'][-1]['text'])
        self.assertIn('hot water bath', ' '.join(line['text'] for line in salsa['original']))
        easter = recipes['easter-bread']
        self.assertEqual(easter['cooking_review'], 'ready')
        self.assertIn('2 doz eggs', ' '.join(line['text'] for line in easter['original']))
        self.assertTrue(all(recipe['steps'] for recipe in recipes.values() if recipe.get('adaptation')))
        amish = recipes['amish-cake']
        self.assertEqual(amish['cooking_review'], 'ready')
        self.assertEqual(amish['ingredients'][0]['unit'], '(20-oz) can')
        cream_cheese = next(row for row in amish['ingredients'] if 'cream cheese' in row['item'])
        self.assertEqual((cream_cheese['quantity'], cream_cheese['unit'], cream_cheese['segments']),
                         ('8', 'oz', ['0577-02']))
        self.assertIn('350°F', amish['steps'][0]['text'])
        self.assertTrue(any('40 minutes' in step['text'] for step in amish['steps']))
        self.assertTrue(all(amish['notes'][step['note']]['kind'] == 'Estimate' for step in amish['steps']))
        broccoli = recipes['broccoli-casserole']
        self.assertNotIn('broccoli-casseroles', recipes)
        self.assertEqual(set(broccoli['photo_ids']), {'0540','0541','0703','0768','0769'})
        self.assertEqual(book['aliases']['broccoli-casseroles'], 'broccoli-casserole')
        self.assertEqual(book['aliases']['img-0703'], 'broccoli-casserole')
        self.assertIn('8-ounce jar', broccoli['variations'][0]['text'])
        self.assertIn('350°F', broccoli['steps'][0]['text'])
        self.assertIn('30 minutes', broccoli['steps'][-1]['text'])

    def test_production_quality_and_layout_css(self):
        css=Path('review/kitchen.css').read_text()
        for rule in ('.opening{display:grid','.grid{display:grid','.source{display:grid'):
            self.assertIn(rule,css)
        if not Path('data/production/recipe-groups.json').is_file():
            return
        full=compile_book(include_production=True)
        by_id={recipe['id']:recipe for recipe in full['recipes']}
        cookies=by_id['cream-cheese-cookies']
        self.assertEqual([(row['quantity'],row['unit'],row['item']) for row in cookies['ingredients']],
                         [('1','','small package cream cheese'),('¼','lb','butter'),('1','cup','flour')])
        self.assertEqual([r['segments'] for r in cookies['ingredients']],
                         [['0440-02'],['0440-03'],['0440-03']])
        wheat=by_id['wheat-bread-half-recipe']
        if wheat.get('adaptation'):
            self.assertIn('review-adaptation',wheat['notes'])
            self.assertIn('350°F',wheat['steps'][-1]['text'])
        else:
            self.assertIn('incomplete',wheat['notes'])
        self.assertIn(('¾','cup'),[(r['quantity'],r['unit']) for r in wheat['ingredients']])
        self.assertIn('cinnamon',[r['item'] for r in by_id['blackberry-cake']['ingredients']])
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

    def test_cooking_copy_keeps_urls_and_card_references(self):
        if not Path('data/production/recipe-copyedit.json').is_file():
            self.skipTest('Private recipe copyedit is unavailable')
        book=compile_book()
        recipes={recipe['id']:recipe for recipe in book['recipes']}
        self.assertEqual(recipes['bakeless-1974']['title'], 'No-Bake Pineapple Wafer Cake')
        self.assertIn('1974', recipes['bakeless-1974']['source_title'])
        cake=recipes['bee-sting-cake']
        self.assertEqual(cake['steps'][-2]['segments'], ['0727-22'])
        self.assertEqual(cake['steps'][-1]['segments'], ['0727-23'])
        for recipe in book['recipes']:
            for view in [recipe,*recipe.get('versions',[])]:
                for row in view['steps']:
                    self.assertTrue(row['text'][0].isupper(), (recipe['id'], row))
                    self.assertIn(row['text'][-1], '.!?', (recipe['id'], row))
                    self.assertTrue(row['segments'])

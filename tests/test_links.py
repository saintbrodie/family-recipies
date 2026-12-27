import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from references import *
class Links(unittest.TestCase):
    def test_group_coverage(self):
        found=[]
        for name,*ranges in read('config/groups.json'):
            for value in ranges:
                photo,interval=value.split(':')
                a,b=map(int,interval.split('-'))
                found.extend(f'{photo}-{j:02d}' for j in range(a,b+1))
        self.assertCountEqual(found,[s['id'] for i in ids for s in original(i)['segments']])
        self.assertFalse(set(cfg['trial'])&set(cfg['holdout']))
    def test_probes_and_images(self):
        for model in cfg['tasks']['transcribe']:
            probe=read('benchmarks/runs/'+model+'-probe.json')
            self.assertEqual(probe['instance']['format'],'safetensors')
            self.assertTrue(probe['verified'])
            self.assertEqual(len(set(t['expected'] for t in probe['tests'])),2)
            for i in cfg['trial']:
                run=read(f'benchmarks/runs/{model}-{i}.json')
                self.assertEqual(run['args']['image'],sha(f'archive/previews/{i}.jpg'))
                self.assertEqual(run['text'],read(f"cache/inference/{run['cache']}.json")['text'])

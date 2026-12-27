"""Retry incomplete pilot outputs with room for longer transcriptions."""
import os
import subprocess
from validate_pipeline import run_dir, trial_pages, validate_run
from common import read

def retry():
    settings = read('config/production.json')
    for model in (settings['primary'],settings['verification']):
        incomplete = [i for i in trial_pages if not read(run_dir/f'{model}-{i}.json')['schema_valid']]
        if not incomplete:
            continue
        print(f'Retrying {model}: '+', '.join(incomplete),flush=True)
        env = dict(os.environ,RECIPE_PHOTOS=' '.join(incomplete),
                   RECIPE_RUN_DIR='benchmarks/validation-retries',RECIPE_TOKEN_LIMIT='3200')
        subprocess.run(['bash','src/trial.sh',model],env=env,check=True)
    return validate_run()

if __name__=='__main__':
    raise SystemExit(not retry())

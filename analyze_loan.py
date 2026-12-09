import pandas as pd
from scipy.stats import mannwhitneyu
import evaluate_loan as e

def durations(path):
    log = e.load_log(path)
    cases = log.groupby('case_id')
    hours = (cases.end_time.max() - cases.start_time.min()).dt.total_seconds()/3600
    return [hours.mean(), hours.median(), hours.quantile(.9), (hours>24).mean()*100]

def main():
    folders = {'Archive':e.OUT/'authors_original_results', **e.FOLDERS}
    for split in ['train','test']:
        if len({e.sha256(f/f'{split}_preprocessed.csv') for f in folders.values()}) != 1:
            raise ValueError('Different splits: '+split)
    cols=['Mean_h','Median_h','P90_h','Above24_pct']
    print('Test',cols,durations(folders['Archive']/'test_preprocessed.csv'))
    data={}
    for name,f in folders.items():
        d,_=e.evaluate(f)
        d[cols]=[durations(f/f'simulated_log_{i}.csv') for i in d.Run]
        data[name]=d
        print(name,d[e.COLS+cols].agg(['mean','std','min','max']).T)
    pd.concat(data,names=['Group','Index']).reset_index(level=0).to_csv(e.OUT/'loan_audit.csv',index=False)
    for name in ['Archive','Autonomous']:
        for metric in e.COLS:
            print('Central vs',name,metric,mannwhitneyu(data['Central'][metric],data[name][metric],alternative='two-sided',method='auto'))
if __name__=='__main__':
    main()

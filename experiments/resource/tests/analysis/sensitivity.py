from pathlib import Path
s=Path('ablate.py').read_text().replace('json.loads(readfile) if False else ','')
s=s.replace('from sklearn.linear_model import LogisticRegression','from sklearn.ensemble import HistGradientBoostingClassifier').replace('LogisticRegression(C=c,max_iter=500)','HistGradientBoostingClassifier(max_iter=int(c),max_leaf_nodes=7,early_stopping=False,random_state=17,l2_regularization=1)').replace('[.01,.1,1]','[20,50,100]')
s=s.replace('for L in (0,7,27):','for L in (0,7,27):').replace('for u in (a,v,b):','for u in (q,):').replace("save('abl.csv'","save('sens.csv'")
exec(s)
exec(Path('summ.py').read_text().replace('abl.csv','sens.csv').replace('summary.csv','sensitivity.csv'))

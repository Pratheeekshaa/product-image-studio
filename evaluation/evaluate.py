"""Evaluate independently labelled per-rule CSVs, not invented outcomes.
Columns: product_id,image_id,method,rule,prediction,human_label
prediction: pass/fail/needs_review/not_evaluated; human_label: pass/fail/uncertain
"""
import argparse,csv,json
from collections import defaultdict

def evaluate(rows):
    groups=defaultdict(list)
    for r in rows:
        if r['prediction'] not in ('pass','fail','needs_review','not_evaluated') or r['human_label'] not in ('pass','fail','uncertain'):
            raise ValueError('Invalid prediction or human label')
        groups[(r['method'],r['rule'])].append(r)
    result=[]
    for (method,rule),rs in groups.items():
        known=[r for r in rs if r['human_label']!='uncertain']
        tp=sum(r['prediction']=='fail' and r['human_label']=='fail' for r in known)
        fp=sum(r['prediction']=='fail' and r['human_label']=='pass' for r in known)
        # Review/unevaluated do not count as detected violations in end-to-end recall.
        positives=sum(r['human_label']=='fail' for r in known)
        negatives=sum(r['human_label']=='pass' for r in known)
        false_accept=sum(r['prediction']=='pass' and r['human_label']=='fail' for r in known)
        decided=[r for r in known if r['prediction'] in ('pass','fail')]
        ratio=lambda a,b:a/b if b else None
        precision=ratio(tp,tp+fp);recall=ratio(tp,positives)
        result.append(dict(method=method,rule=rule,n=len(rs),precision=precision,recall=recall,
            f1=2*precision*recall/(precision+recall) if precision is not None and recall is not None and precision+recall else None,
            false_acceptance_rate=ratio(false_accept,positives),false_rejection_rate=ratio(fp,negatives),
            review_rate=ratio(sum(r['prediction']=='needs_review' for r in rs),len(rs)),
            not_evaluated_rate=ratio(sum(r['prediction']=='not_evaluated' for r in rs),len(rs)),
            decided_accuracy=ratio(sum(r['prediction']==r['human_label'] for r in decided),len(decided))))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('csv_file');args=parser.parse_args()
    with open(args.csv_file,newline='',encoding='utf-8') as f:result=evaluate(list(csv.DictReader(f)))
    print(json.dumps(result,indent=2))

import json,collections,statistics
from pathlib import Path
H=Path(__file__).resolve().parent;old=json.loads((H.parent/'011/analysis.json').read_text(encoding='utf8'));new=json.loads((H/'analysis.json').read_text(encoding='utf8'));assert old['vocab']==new['vocab'];aa=old['rows'];bb=new['rows'];assert len(aa)==len(bb)==342
per=[]
for a,b in zip(aa,bb):
 assert (a['group_index'],a['id'],a['source'],a['count'])==(b['group_index'],b['id'],b['source'],b['count']);per.append({'index':a['group_index'],'id':a['id'],'source':a['source'],'count':a['count'],'with_count':{'status':a['status'],'both_mentioned':a['full_text_both_label_mentions'],'first_mentioned':a['first_sentence_both_label_mentions'],'candidate_both':a['candidate_both'],'seconds':a.get('seconds')},'without_count':{'status':b['status'],'both_mentioned':b['full_text_both_label_mentions'],'first_mentioned':b['first_sentence_both_label_mentions'],'candidate_both':b['candidate_both'],'seconds':b.get('seconds')}})
summary={}
for src in ['oracle','qwen']:
 groups=[x for x in per if x['source']==src];images=collections.defaultdict(list)
 for x in groups:images[x['id']].append(x)
 z={}
 for key in ['with_count','without_count']:
  rr=[x[key] for x in groups];z[key]={'status':dict(collections.Counter(x['status'] for x in rr)),'median_request_seconds':statistics.median(x['seconds'] for x in rr if x['seconds'] is not None),'full_text_co_mention_images':sum(any(x[key]['both_mentioned'] for x in vals) for vals in images.values()),'first_sentence_co_mention_images':sum(any(x[key]['first_mentioned'] for x in vals) for vals in images.values()),'candidate_and_co_mention_images':sum(any(x[key]['candidate_both'] and x[key]['both_mentioned'] for x in vals) for vals in images.values())}
 c=collections.Counter((any(x['with_count']['both_mentioned'] for x in vals),any(x['without_count']['both_mentioned'] for x in vals)) for vals in images.values());z['paired_full_text_co_mention']={'both':c[True,True],'with_count_only':c[True,False],'without_count_only':c[False,True],'neither':c[False,False]};z['groups']=len(groups);z['images']=len(images);summary[src]=z
(H/'comparison.json').write_text(json.dumps({'caution':'lexical co-mentions are not grounding, selection, directed relation correctness, precision or recall; 011 lexicon was created post hoc','summary':summary,'per_group':per},indent=2),encoding='utf8');print(json.dumps(summary,indent=2))

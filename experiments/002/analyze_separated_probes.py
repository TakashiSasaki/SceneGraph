"""Parse complete CLI stdout and separate diagnostic stderr without mutation."""
import collections,json,re
from pathlib import Path
root=Path(__file__).resolve().parent
for folder_name in ('qwen-cap-probe-separated','qwen-prompt-probe','qwen-neutral-prompt-probe'):
    folder=root/folder_name;rows=[]
    for run in json.loads((folder/'runs.json').read_text(encoding='utf-8')):
        size=run['model'];cap=run.get('max_tokens',768)
        stdout=folder/(f'{size}-{cap}.log' if folder_name.startswith('qwen-cap') else f'{size}-stdout.log')
        stderr=folder/(f'{size}-{cap}-stderr.log' if folder_name.startswith('qwen-cap') else f'{size}-stderr.log')
        s=stdout.read_text(encoding='utf-8',errors='replace');e=stderr.read_text(encoding='utf-8',errors='replace');prompt=run['command'][-1];pos=s.find(prompt);echo_truncated=False
        if pos>=0:answer=s[pos+len(prompt):]
        else:
            marker='> '+prompt[:100];pos=s.find(marker);line_end=s.find('\n',pos) if pos>=0 else -1
            echo_truncated=pos>=0 and line_end>=0 and '(truncated)' in s[pos:line_end]
            answer=s[line_end+1:] if echo_truncated else ''
        answer=answer.split('[ Prompt:',1)[0].strip();(folder/f'{size}-{cap}-answer.txt').write_text(answer,encoding='utf-8')
        t=answer
        if t.startswith('```'):t=t[t.find('\n')+1:].lstrip()
        row={'model':size,'max_tokens':cap,'stdout_file':stdout.name,'stderr_file':stderr.name,'prompt_found':pos>=0,'prompt_echo_truncated':echo_truncated}
        end=re.findall(r'stopped by (limit|EOS)(?:, n_gen = (\d+))?',e);row['stop']=end[-1][0] if end else None
        predicted=re.findall(r'"tokens_predicted":\s*(\d+)',e);evaluated=re.findall(r'"tokens_evaluated":\s*(\d+)',e)
        row['completion_tokens']=int(predicted[-1]) if predicted else None;row['prompt_tokens']=int(evaluated[-1]) if evaluated else None
        try:
            def reject(v):raise ValueError('invalid constant '+v)
            obj,_=json.JSONDecoder(parse_constant=reject).raw_decode(t);row['json_valid']=True;row['type']=type(obj).__name__
            if isinstance(obj,dict):
                ns=obj.get('nodes');es=obj.get('edges');ids=[str(x.get('id')) for x in ns if isinstance(x,dict)] if isinstance(ns,list) else []
                row['node_count']=len(ns) if isinstance(ns,list) else None;row['edge_count']=len(es) if isinstance(es,list) else None
                row['edges']=es;row['node_labels']=[x.get('label') for x in ns] if isinstance(ns,list) else None
                row['structural_check']=isinstance(ns,list) and isinstance(es,list) and all(isinstance(x,dict) and str(x.get('subject_id')) in ids and str(x.get('object_id')) in ids for x in es)
        except Exception as ex:row['json_valid']=False;row['error']=str(ex)
        row['label_repetition']=dict(collections.Counter(re.findall(r'"label"\s*:\s*"([^"\n]+)"',answer)).most_common(4));rows.append(row)
    (folder/'analysis.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf-8')
    print(folder_name,[(x['model'],x['max_tokens'],x['stop'],x['completion_tokens'],x['json_valid'],x.get('label_repetition')) for x in rows])

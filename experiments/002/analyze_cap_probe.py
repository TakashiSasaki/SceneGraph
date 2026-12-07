"""Extract actual stop reason and response from verbose llama.cpp SSE logs."""
import json,re
from pathlib import Path
root=Path(__file__).resolve().parent;out=root/'qwen-cap-probe';rows=[]
for run in json.loads((out/'runs.json').read_text(encoding='utf-8')):
    log=(out/run['log']).read_text(encoding='utf-8',errors='replace');parts=[];final=None;chunk_count=0
    for line in log.splitlines():
        if 'http: streamed chunk: data: {' not in line:continue
        try: data=json.loads(line.split('data: ',1)[1])
        except Exception:continue
        for choice in data.get('choices',[]):
            c=choice.get('delta',{}).get('content')
            if c:parts.append(c);chunk_count+=1
            if choice.get('finish_reason') is not None:final=data
    response=''.join(parts);stem=run['log'].replace('.log','')
    (out/(stem+'-response.txt')).write_text(response,encoding='utf-8')
    s=response.lstrip()
    if s.startswith('```'):s=s[s.find('\n')+1:].lstrip()
    parsed=False;kind=None;err=None
    try:
        obj,_=json.JSONDecoder().raw_decode(s);parsed=True;kind=type(obj).__name__
    except Exception as e:err=str(e)
    verbose=final.get('__verbose',{}) if final else {}
    rows.append({'model':run['model'],'max_tokens':run['max_tokens'],'exit_code':run['exit_code'],'finish_reason':final['choices'][0]['finish_reason'] if final else None,'stop_type':verbose.get('stop_type'),'prompt_tokens':verbose.get('tokens_evaluated'),'completion_tokens':verbose.get('tokens_predicted'),'captured_content_chunks':chunk_count,'response_chars':len(response),'fragment_json_parseable':parsed,'fragment_parsed_type':kind,'parse_error':err,'response_file':stem+'-response.txt','response_note':'best-effort SSE extraction; merged stdout/stderr may interleave or omit chunks, so this is not a complete response','last_300_chars':response[-300:]})
(out/'analysis.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf-8')
for r in rows:print(r['model'],r['max_tokens'],r['finish_reason'],r['stop_type'],r['prompt_tokens'],r['completion_tokens'],'captured_chunks',r['captured_content_chunks'])

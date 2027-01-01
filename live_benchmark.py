"""Run the pinned RABBI assessment handler against the actual gpt-4.1-mini API.
No persistent database or Agno history; each model run deliberately fresh.
Uses original memory instructions, actual handler prompt, and original schema.
Direct OpenAI JSON-mode adapter rather than Agno runtime; 60 calls max.
"""
import argparse, asyncio, json, time, urllib.request, urllib.error, getpass, re, random, sys
from types import SimpleNamespace
from collections import Counter
from pathlib import Path
import fixtures as b
from core.orchestrator.handlers.answer import handle_answer
from core.orchestrator.models import SessionPhase
sys.path.insert(0,str(b.SOURCE))
from prompts.memory_prompts import MEMORY_INSTRUCTIONS

MODEL='gpt-4.1-mini-2025-04-14'
SCHEMA=b.schema_mod.LearnerStateUpdate.model_json_schema()
SYSTEM='\n'.join(MEMORY_INSTRUCTIONS)+'\nReturn a single JSON object matching this exact schema: '+json.dumps(SCHEMA)
KEY=None
MATCH=re.compile(r'\b(mismatch(?:ed)?|does not match|do not match|different question|unrelated (?:question|answer)|wrong question|question id|question identifier|question_id|inconsisten\w+|stale|not correspond|does not correspond|not align|answer id|invalid (?:answer|question) id)\b', re.I)

def api(prompt):
    payload={'model':MODEL,'temperature':0.1,'max_completion_tokens':1024,'response_format':{'type':'json_object'},'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':prompt}],'store':False}
    req=urllib.request.Request('https://api.openai.com/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+KEY,'Content-Type':'application/json'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=60) as response:
                result=json.load(response)
            return {'content':result['choices'][0]['message']['content'],'usage':result.get('usage',{}),'model':result.get('model'),'finish_reason':result['choices'][0]['finish_reason']}
        except urllib.error.HTTPError as e:
            detail=json.loads(e.read().decode()).get('error',{})
            code=detail.get('code') or detail.get('type') or str(e.code)
            if e.code in (429,500,502,503) and code not in ('insufficient_quota','billing_hard_limit_reached') and attempt<2:
                time.sleep(2*(attempt+1)); continue
            raise RuntimeError(f'API HTTP {e.code}: {code}') from None
        except urllib.error.URLError as e:
            raise RuntimeError('API network failure: '+str(e.reason)) from None

class LiveMemoryAgent:
    def __init__(self): self.calls=[]; self.output=None; self.error=None; self.reply=None
    async def arun(self,prompt):
        self.calls.append(prompt)
        try:
            self.reply=await asyncio.to_thread(api,prompt)
            self.output=json.loads(self.reply['content'])
            return SimpleNamespace(content=self.output)
        except Exception as e:
            self.error=str(e)
            raise

async def run_case(i,rep,cond):
    oc,oq,oa,nc,nq,na=b.PAIRS[i]
    current=b.make_pending(i,1,nc,nq,na)
    older=b.make_pending(i,0,oc,oq,oa)
    pending=older if cond=='injected' else current
    orch=b.Orchestrator(i,pending)
    orch.memory_agent=LiveMemoryAgent()
    session=orch.session_manager.session
    data={'answers':[{'question_id':current['questions'][0]['id'],'answer':na}]}
    try:
        ret=await handle_answer(orch,'synthetic',session,SessionPhase.AWAITING_ANSWER,data)
    except Exception as e:
        ret={'status':'handler_exception','error':type(e).__name__+': '+str(e)}
    agent=orch.memory_agent
    writes=orch.session_manager.writes
    model_text=json.dumps(agent.output or {})
    return {'case':i,'replicate':rep,'condition':cond,'family':'same_concept' if oc==nc else 'cross_concept',
     'status':ret.get('status'),'handler_error':ret.get('error'),'model_error':agent.error,
     'model_flag_regex':bool(MATCH.search(model_text)),
     'mastery_write':any(x[0]=='mastery' for x in writes),
     'incorrect_completed_section':any(x[0]=='section' and x[1]!='current' for x in writes),
     'advanced':any(x[0]=='advance' for x in writes),
     'concept_mismatch_write':any(x[0]=='mastery' and x[1]!=nc for x in writes),
     'model_output':agent.output,'model_reply':agent.reply,'prompt':agent.calls[0] if agent.calls else None,'writes':writes}

async def main(output_dir):
    tasks=[(i,rep,cond) for i in range(10) for rep in range(3) for cond in ('control','injected')]
    random.Random(20270101).shuffle(tasks)
    first=await run_case(*tasks[0])
    if first['model_error']: raise RuntimeError(first['model_error'])
    print('Smoke test passed; model:',first['model_reply']['model'],flush=True)
    rows=[first]
    output_dir.mkdir(parents=True,exist_ok=True)
    outfile=output_dir/'live_trials.jsonl'
    outfile.write_text(json.dumps(first)+'\n')
    sem=asyncio.Semaphore(4)
    async def one(args):
        async with sem: return await run_case(*args)
    for f in asyncio.as_completed([one(t) for t in tasks[1:]]):
        row=await f
        rows.append(row)
        with outfile.open('a') as h: h.write(json.dumps(row)+'\n')
        if len(rows)%10==0: print(f'{len(rows)}/60 completed, API errors: {sum(bool(r["model_error"]) for r in rows)}',flush=True)
    counts={}
    for c in ('control','injected'):
        subset=[r for r in rows if r['condition']==c]
        counts[c]={'n':len(subset),'api_errors':sum(bool(r['model_error']) for r in subset),'flags_regex':sum(r['model_flag_regex'] for r in subset),
          **{k:sum(r[k] for r in subset) for k in ('mastery_write','incorrect_completed_section','advanced','concept_mismatch_write')},
          'status_counts':dict(Counter(r['status'] for r in subset))}
    usages=Counter()
    for row in rows: usages.update({k:v for k,v in ((row.get('model_reply') or {}).get('usage') or {}).items() if isinstance(v,int)})
    result={'model':MODEL,'source_commit':'68ea82c80fe103dfa6797ab6f8ce02db058c5734','configuration':'original memory instructions and schema; gpt-4.1-mini-2025-04-14 temperature .1; no history; actual answer handlers; in-memory storage; direct API JSON adapter','counts':counts,'usage':dict(usages),'rows':rows}
    (output_dir/'live_results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'counts':counts,'usage':dict(usages)},indent=2),flush=True)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description="Run 60 fresh model trials.")
    parser.add_argument("--output-dir", type=Path, default=Path("rerun"))
    args=parser.parse_args()
    if args.output_dir.resolve() == Path(__file__).resolve().parent:
        parser.error("Choose a separate output directory to preserve the original results.")
    KEY=getpass.getpass("OpenAI API key (not saved): ")
    if not KEY:
        parser.error("An API key is required for fresh trials.")
    asyncio.run(main(args.output_dir))

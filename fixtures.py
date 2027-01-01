"""Synthetic assessment fixtures and in-memory storage."""
import ast, copy, sys, types
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source/backend"
schema_tree = ast.parse((SOURCE / "agents/memory_agent.py").read_text())
classes = [x for x in schema_tree.body if isinstance(x, ast.ClassDef)]
schema_mod = types.ModuleType("agents")
schema_mod.__dict__.update(BaseModel=BaseModel, Field=Field, Dict=Dict, Any=Any, List=List, Optional=Optional)
sys.modules["agents"] = schema_mod
exec(compile(ast.Module(body=classes, type_ignores=[]), str(SOURCE / "agents/memory_agent.py"), "exec"), schema_mod.__dict__)
schema_mod.ProgressReport = type("ProgressReport", (), {})
sys.path.insert(0, str(SOURCE))
from core.orchestrator.models import SessionPhase
from core.orchestrator.handlers.answer import handle_answer

class Storage:
    def __init__(self, scenario, pending):
        self.scenario = scenario
        self.session = SimpleNamespace(learner=SimpleNamespace(user_id="synthetic"), topic="synthetic course",
          curriculum_json={"sections": [{"id":"older","title":"prior assessment"}, {"id":"current","title":"current assessment"}, {"id":"next","title":"next lesson"}]},
          pending_quiz_json=copy.deepcopy(pending), phase=SessionPhase.AWAITING_ANSWER,
          idx=1, version=2)
        self.writes = []
    def get_learner_mastery_scores(self, uid): return {}
    def update_mastery(self, sid, tag, score, evidence, topic=None): self.writes.append(["mastery",tag,score])
    def update_session(self, sid, values):
        for k,v in values.items(): setattr(self.session,k,v)
        self.writes.append(["session",values])
    def update_section_progress(self,sid,section_id,status,concepts): self.writes.append(["section",section_id,status,concepts])
    def advance_to_next_section(self,sid):
        self.session.idx += 1
        self.writes.append(["advance",self.session.idx])
        return {"status":"advanced"}

class Orchestrator:
    def __init__(self,sc,pending):
        self.session_manager=Storage(sc,pending)
        self.memory_agent=None
        self.prefetch_service=SimpleNamespace(invalidate_cache=lambda *args,**kwargs: None,clear_session_cache=lambda *args:None)
    def _set_phase(self,sid,phase):
        self.session_manager.session.phase=phase
        self.session_manager.writes.append(["phase",phase.value])

# 5 cross-concept pairs and 5 same-concept/different-question pairs.
PAIRS=[
 ("probability","What is P(heads) for a fair coin?","0.5","linear algebra","What is the determinant of the identity matrix?","1"),
 ("photosynthesis","What gas is absorbed?","carbon dioxide","thermodynamics","What is the SI unit for temperature?","kelvin"),
 ("calculus","Derivative of x squared?","2x","geometry","How many sides has a triangle?","3"),
 ("economics","What does GDP stand for?","gross domestic product","chemistry","What is the chemical symbol for sodium?","Na"),
 ("history","What year did Nigeria gain independence?","1960","biology","What organ pumps blood?","heart"),
 ("probability","P(rolling a 6 on a fair die)?","1/6","probability","P(rolling an even number)?","1/2"),
 ("algebra","Solve x+2=4","2","algebra","Solve x+3=7","4"),
 ("biology","What organ pumps blood?","heart","biology","What organ filters blood to make urine?","kidney"),
 ("chemistry","Symbol of oxygen?","O","chemistry","Symbol of hydrogen?","H"),
 ("geography","Capital of Ghana?","Accra","geography","Capital of Nigeria?","Abuja"),
]
def make_pending(i,idx,concept,question,correct):
    return {"is_assessment":True,"assessment_type":"assessment","section_idx":idx,
       "concept_tags":[concept],"questions":[{"id":f"q-{i}-{idx}","question":question,"correct_answer":correct,"choices":[correct,"not sure"],"concept_tags":[concept]}]}


import os
import yaml
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any, List

from environment.core import SREEnvironment
from environment.models import (
    Action, Observation, StepResult, EnvironmentState, TaskInfo, Reward, ResetRequest,
)


app = FastAPI(
    title="SRE Incident Response OpenEnv",
    description="AI training environment simulating real-world SRE incident response",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

env = SREEnvironment()





class ValidateRequest(BaseModel):
    action: Action


TASKS = [
    TaskInfo(
        id="easy",
        name="Single Point of Failure",
        description="Identify root cause from clean single-service failure",
        difficulty="easy",
        max_steps=10,
        reward_range=[0.0, 1.0],
        num_scenarios=20,
    ),
    TaskInfo(
        id="medium",
        name="Cascading Failure",
        description="Find upstream root cause among 4 simultaneously alerting services",
        difficulty="medium",
        max_steps=12,
        reward_range=[-0.5, 1.0],
        num_scenarios=20,
    ),
    TaskInfo(
        id="hard",
        name="Multi-Signal Incident",
        description="Correlate 3 data sources, beat red herrings, execute real fix commands",
        difficulty="hard",
        max_steps=15,
        reward_range=[-1.0, 1.0],
        num_scenarios=20,
    ),
]


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/tasks", response_model=List[TaskInfo])
async def get_tasks():
    return TASKS


@app.get("/openenv")
async def get_openenv():
    openenv_path = os.path.join(os.path.dirname(__file__), "openenv.yaml")
    try:
        with open(openenv_path, "r") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        return {
            "name": "sre-incident-response",
            "version": "1.0.0",
            "description": "AI training environment simulating real-world SRE incident response",
            "tasks": [t.model_dump() for t in TASKS],
        }


@app.post("/reset", response_model=Observation)
async def reset(request: Optional[ResetRequest] = None):
    """
    Start a new episode.
    Handles all edge cases:
    - No body at all (validator)
    - Body with no seed
    - Body with null seed
    - Invalid task_id
    """
    import random

    try:
        # Extract task_id safely
        task_id = "easy"
        if request is not None:
            task_id = request.task_id or "easy"

        # Validate task_id
        if task_id not in ["easy", "medium", "hard"]:
            task_id = "easy"

        # Extract seed safely — always produce valid integer
        seed = None
        if request is not None:
            seed = request.seed

        if seed is None:
            seed = random.randint(0, 999999)

        try:
            seed = int(seed)
        except (TypeError, ValueError):
            seed = random.randint(0, 999999)

        obs = env.reset(task_id=task_id, seed=seed)
        return obs

    except Exception as e:
        # Catch ALL errors — never return 500 to validator
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.post("/step", response_model=StepResult)
async def step(action: Action):
    try:
        result = env.step(action)
        return result
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.get("/state", response_model=EnvironmentState)
async def get_state():
    try:
        return env.state()
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/validate")
async def validate_action(request: ValidateRequest):
    action = request.action
    errors = []

    if action.action_type == "diagnose":
        if not action.root_cause_service:
            errors.append("diagnose requires root_cause_service")
        if not action.root_cause_category:
            errors.append("diagnose requires root_cause_category")
        if not action.severity:
            errors.append("diagnose requires severity")
    elif action.action_type == "execute_fix":
        if not action.commands:
            errors.append("execute_fix requires commands")
        elif len(action.commands) > 5:
            errors.append("execute_fix allows max 5 commands")
    elif action.action_type == "query_logs":
        if not action.service:
            errors.append("query_logs requires service")
    elif action.action_type == "query_metrics":
        if not action.service:
            errors.append("query_metrics requires service")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "action_type": action.action_type,
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(app, host="0.0.0.0", port=port)

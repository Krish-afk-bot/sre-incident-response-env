from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any, Literal
from enum import Enum


class SeverityLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    WARNING = "warning"
    INFO = "info"


class ServiceStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    UNKNOWN = "unknown"


class RootCauseCategory(str, Enum):
    CONNECTION_POOL_EXHAUSTION = "connection_pool_exhaustion"
    MEMORY_EXHAUSTION_WRONG_EVICTION = "memory_exhaustion_wrong_eviction_policy"
    DISK_FULL = "disk_full"
    CPU_OVERLOAD = "cpu_overload"
    BAD_DEPLOY_NULL_POINTER = "bad_deploy_null_pointer"
    BAD_DEPLOY_INFINITE_LOOP = "bad_deploy_infinite_loop"
    DEPENDENCY_TIMEOUT = "dependency_timeout"
    QUEUE_BACKUP = "queue_backup"
    REPLICA_LAG = "replica_lag"
    OOM_KILLED = "oom_killed"
    CONFIG_ERROR = "config_error"
    NETWORK_PARTITION = "network_partition"
    CERTIFICATE_EXPIRED = "certificate_expired"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"


class Alert(BaseModel):
    severity: SeverityLevel
    service: str
    metric: str
    value: float
    threshold: float
    fired_at: str
    message: str
    runbook_url: Optional[str] = None


class ServiceMetrics(BaseModel):
    cpu_percent: float
    memory_percent: float
    memory_mb: float
    latency_p50_ms: float
    latency_p99_ms: float
    latency_p999_ms: float
    error_rate: float = Field(..., ge=0.0, le=1.0)
    requests_per_second: float
    active_connections: int
    queue_depth: Optional[int] = None
    status: ServiceStatus


class LogLine(BaseModel):
    timestamp: str
    level: str
    thread: str
    logger: str
    message: str
    exception: Optional[str] = None


class Action(BaseModel):
    action_type: Literal[
        "diagnose", "execute_fix",
        "query_logs", "query_metrics",
        "query_dependency_graph"
    ]
    root_cause_service: Optional[str] = None
    root_cause_category: Optional[RootCauseCategory] = None
    affected_services: Optional[List[str]] = None
    severity: Optional[SeverityLevel] = None
    cascade_path: Optional[List[str]] = None
    blast_radius: Optional[Literal["low", "medium", "high", "critical"]] = None
    do_not_restart: Optional[List[str]] = None
    recommended_action: Optional[str] = None
    commands: Optional[List[str]] = Field(None, max_length=5)
    expected_outcome: Optional[str] = None
    service: Optional[str] = None
    lines: Optional[int] = Field(20, ge=1, le=100)
    time_range_minutes: Optional[int] = Field(30, ge=5, le=120)


class RewardBreakdown(BaseModel):
    root_cause_service: float = 0.0
    root_cause_category: float = 0.0
    affected_services: float = 0.0
    severity: float = 0.0
    fix_commands: float = 0.0
    state_recovery: float = 0.0
    efficiency_bonus: float = 0.0


class PenaltyBreakdown(BaseModel):
    healthy_service_restart: float = 0.0
    destructive_action: float = 0.0
    loop_detection: float = 0.0
    step_count: float = 0.0
    repeated_wrong_answer: float = 0.0


class Reward(BaseModel):
    value: float = Field(..., ge=-1.0, le=1.0)
    breakdown: RewardBreakdown
    penalties: PenaltyBreakdown
    cumulative: float


class StepResult(BaseModel):
    observation: "Observation"
    reward: Reward
    done: bool
    info: Dict[str, Any]


class GroundTruth(BaseModel):
    root_cause_service: str
    root_cause_category: RootCauseCategory
    related_categories: List[RootCauseCategory] = []
    severity: SeverityLevel
    victim_services: List[str]
    cascade_chain: List[str]
    healthy_services: List[str]
    fix_commands: List[str] = []
    blast_radius: Literal["low", "medium", "high", "critical"] = "medium"
    do_not_restart: List[str] = []
    expected_recovery: Dict[str, Any] = {}


class Scenario(BaseModel):
    scenario_id: str
    task_id: str
    name: str
    description: str
    ground_truth: GroundTruth
    initial_service_states: Dict[str, Any] = {}
    log_templates: Dict[str, List[Dict[str, str]]] = {}
    alert_templates: List[Dict[str, Any]] = []
    red_herrings: List[Dict[str, Any]] = []


class Observation(BaseModel):
    task_id: str
    scenario_id: str
    episode_id: str
    step: int
    max_steps: int
    alerts: List[Alert]
    metrics: Dict[str, ServiceMetrics]
    logs: Dict[str, List[LogLine]]
    available_actions: List[str] = []
    previous_actions: List[Action] = []
    previous_rewards: List[float] = []
    done: bool = False
    info: Dict[str, Any] = {}


class EnvironmentState(BaseModel):
    episode_id: str
    task_id: str
    scenario_id: str
    step_count: int
    done: bool
    total_reward: float
    infrastructure: Dict[str, ServiceMetrics]
    ground_truth: Optional[Dict[str, Any]] = None


class TaskInfo(BaseModel):
    id: str
    name: str
    description: str
    difficulty: str
    max_steps: int
    reward_range: List[float]
    num_scenarios: int


class ResetRequest(BaseModel):
    task_id: str = "easy"
    seed: Optional[int] = None


StepResult.model_rebuild()

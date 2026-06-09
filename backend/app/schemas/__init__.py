import datetime
from pydantic import BaseModel, Field


# ── Device ──
class DeviceCreate(BaseModel):
    device_id: str
    name: str
    device_type: str = "emulator"
    adb_host: str | None = None
    avd_name: str | None = None


class DeviceResponse(BaseModel):
    device_id: str
    name: str
    device_type: str
    status: str
    adb_host: str | None = None
    avd_name: str | None = None
    created_at: datetime.datetime | None = None
    last_seen_at: datetime.datetime | None = None

    model_config = {"from_attributes": True}


# ── Task ──
class TaskCreate(BaseModel):
    name: str
    description: str
    app_package: str | None = None
    app_name: str | None = None
    max_steps: int = 50


class TaskResponse(BaseModel):
    id: int
    name: str
    description: str
    status: str
    device_id: str | None = None
    app_package: str | None = None
    app_name: str | None = None
    max_steps: int = 50
    error_message: str | None = None
    created_at: datetime.datetime | None = None
    started_at: datetime.datetime | None = None
    completed_at: datetime.datetime | None = None

    model_config = {"from_attributes": True}


class TaskDetail(BaseModel):
    task: TaskResponse
    step_count: int = 0
    data_count: int = 0


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int


# ── TaskStep ──
class TaskStepResponse(BaseModel):
    id: int
    task_id: int
    step_number: int
    action_type: str
    action_params: str = "{}"
    ai_reasoning: str | None = None
    screenshot_path: str | None = None
    status: str = "success"
    created_at: datetime.datetime | None = None

    model_config = {"from_attributes": True}


# ── ExtractedData ──
class ExtractedDataItem(BaseModel):
    id: int
    task_id: int
    data_key: str
    data_value: str | None = None
    data_type: str = "string"
    row_index: int = 0

    model_config = {"from_attributes": True}


class ExtractedDataResponse(BaseModel):
    schema_: list[str] = Field(alias="schema")
    rows: list[list[str | None]]


# ── WebSocket messages ──
class WSStepMessage(BaseModel):
    type: str = "step"
    step: int
    action: dict
    extracted_data: list[dict]
    screenshot_b64: str | None = None


class WSStatusMessage(BaseModel):
    type: str = "status"
    status: str
    summary: str | None = None
    error: str | None = None


# ── ContentTask ──
class ContentTaskCreate(BaseModel):
    name: str
    source_url: str
    source_type: str = "douyin_link"
    prompt_template_id: str = "doubao_video_understanding_v3_2"
    output_format: str = "markdown"


class ContentTaskResponse(BaseModel):
    id: int
    name: str
    status: str
    source_type: str
    source_url: str
    pipeline_stage: str
    prompt_template_id: str
    output_format: str
    output_path: str | None = None
    raw_model_response_path: str | None = None
    next_stage_ready: bool = False
    next_stage_input_artifact: str | None = None
    error_message: str | None = None
    created_at: datetime.datetime | None = None
    started_at: datetime.datetime | None = None
    completed_at: datetime.datetime | None = None

    model_config = {"from_attributes": True}


class ContentTaskDetail(BaseModel):
    task: ContentTaskResponse
    source_metadata: dict = Field(default_factory=dict)


class ContentTaskListResponse(BaseModel):
    items: list[ContentTaskResponse]
    total: int

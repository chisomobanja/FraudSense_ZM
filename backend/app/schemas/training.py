from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class TrainingBatchRead(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_size_bytes: int
    row_count: int
    valid_rows: int
    error_rows: int
    status: str
    fraud_count: int
    legit_count: int
    model_version: Optional[str] = None
    errors: Optional[List[str]] = None
    uploaded_by: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TrainingBatchDetail(TrainingBatchRead):
    preview_data: Optional[List[dict]] = None
    column_mapping: Optional[dict] = None


class UploadTrainingDataResponse(BaseModel):
    batch_id: str
    filename: str
    row_count: int
    status: str
    preview: List[dict]
    message: str


class ConfirmTrainingData(BaseModel):
    column_mapping: dict
    trigger_retrain: bool = True


class ConfirmTrainingResponse(BaseModel):
    batch_id: str
    status: str
    valid_rows: int
    error_rows: int
    retrain_triggered: bool
    message: str


class TrainingOverview(BaseModel):
    total_batches: int
    total_samples: int
    total_fraud: int
    total_legit: int
    recent_batches: List[TrainingBatchRead]

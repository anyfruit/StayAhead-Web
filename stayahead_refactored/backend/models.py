from __future__ import annotations

from datetime import datetime, date

from sqlalchemy import (
    String,
    DateTime,
    Integer,
    ForeignKey,
    Text,
    Date,
    JSON,
    Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    uploads: Mapped[list["Upload"]] = relationship("Upload", back_populates="client")
    runs: Mapped[list["Run"]] = relationship("Run", back_populates="client")


class Upload(Base):
    __tablename__ = "uploads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True, nullable=False)

    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # labeled|score
    snapshot_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    original_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)

    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    client: Mapped[Client] = relationship("Client", back_populates="uploads")
    runs_triggered: Mapped[list["Run"]] = relationship("Run", back_populates="trigger_upload")


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True, nullable=False)

    run_type: Mapped[str] = mapped_column(String(32), nullable=False)  # train|score
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")  # queued|running|done|failed

    trigger_upload_id: Mapped[int | None] = mapped_column(ForeignKey("uploads.id"), index=True, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # train outputs
    model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    train_meta_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # score outputs
    score_summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    chart_data_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    scored_csv_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_csv_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    client: Mapped[Client] = relationship("Client", back_populates="runs")
    trigger_upload: Mapped[Upload | None] = relationship("Upload", back_populates="runs_triggered")

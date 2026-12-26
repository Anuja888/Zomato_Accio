import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Enum as SAEnum, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base

OFFER_STATUSES = ["PENDING", "ACCEPTED", "DECLINED", "EXPIRED"]


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("orders.id"), nullable=False, index=True)
    rider_id: Mapped[str] = mapped_column(String(36), ForeignKey("riders.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        SAEnum(*OFFER_STATUSES, name="offer_status"),
        default="PENDING",
        nullable=False,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        # Only one PENDING offer per order at a time (partial unique index via check constraint workaround)
        # We handle this in application logic + partial index in migration
        UniqueConstraint("order_id", "rider_id", name="uq_offer_order_rider"),
    )

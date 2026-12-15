lazy import enum

lazy from sqlalchemy import CheckConstraint, Enum, String
lazy from sqlalchemy.orm import Mapped, mapped_column

lazy from app.core.database import Base


class Category(str, enum.Enum):
    CABLES = 'cables'
    FUSION = 'fusion'
    DATA_CENTER = 'data_center'
    ANCHORING = 'anchoring'


class Unit(str, enum.Enum):
    UN = 'un'
    PC = 'pc'
    RL = 'rl'
    MT = 'mt'


class Material(Base):
    __tablename__ = 'material'
    __table_args__ = (
        CheckConstraint(
            'minimum_quantity >= 0', name='ck_material_minimum_positive'
        ),
    )

    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    unit: Mapped[Unit] = mapped_column(
        Enum(
            Unit,
            name='unit',
            values_callable=lambda units: [unit.value for unit in units],
        )
    )
    category: Mapped[Category | None] = mapped_column(
        Enum(
            Category,
            name='category',
            values_callable=lambda categories: [
                category.value for category in categories
            ],
        )
    )
    minimum_quantity: Mapped[int] = mapped_column(default=0)

lazy import enum
lazy from uuid import UUID

lazy from sqlalchemy import CheckConstraint, Enum, ForeignKey, UniqueConstraint
lazy from sqlalchemy.orm import Mapped, mapped_column, relationship

lazy from app.core.database import Base
lazy from app.modules.stock.materials.model import Material


class Group(str, enum.Enum):
    DIVINOPOLIS = 'RD01/RD-B2B-CD-CARRIERDVL'
    LAVRAS = 'RD01/RD-B2B-CARRIERLAVRAS'
    TAUBATE = 'RD01/RD-B2BCARRIERTAUBATÉ'
    UNAI = 'RD01/RD-B2B-CARRIER-UNAÍ'
    MOC = 'RD01/RD-B2B-CARRIER-MOC'


GROUP_LABELS = {
    Group.DIVINOPOLIS: 'CD',
    Group.LAVRAS: 'LAV',
    Group.TAUBATE: 'TTE',
    Group.UNAI: 'UNI',
    Group.MOC: 'MCL',
}


class Stock(Base):
    __tablename__ = 'stock'
    __table_args__ = (
        UniqueConstraint(
            'material_id', 'group', name='uq_stock_material_group'
        ),
        CheckConstraint('quantity >= 0', name='ck_stock_quantity_positive'),
    )

    # Deleting a material removes its stocks through this ON DELETE CASCADE
    material_id: Mapped[UUID] = mapped_column(
        ForeignKey('material.id', ondelete='CASCADE'), index=True
    )
    group: Mapped[Group] = mapped_column(
        Enum(
            Group,
            name='stock_group',
            values_callable=lambda groups: [group.value for group in groups],
        )
    )
    quantity: Mapped[int] = mapped_column(default=0)

    material: Mapped[Material] = relationship()

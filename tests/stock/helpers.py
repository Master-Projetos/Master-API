from decimal import Decimal

from app.modules.stock.materials.model import Unit
from app.modules.stock.materials.schemas import MaterialCreate

MINIMUM = 10


def material_data(code='100', minimum_quantity=MINIMUM):
    return MaterialCreate(
        code=code,
        name='Cabo óptico',
        unit=Unit.MT,
        minimum_quantity=minimum_quantity,
        value=Decimal('1.5'),
    )

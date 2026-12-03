import pytest

from app.modules.clients.services import standardize_neighborhood


@pytest.mark.parametrize(
    ('name', 'expected'),
    [
        ('JD. AMERICA', 'JARDIM AMERICA'),
        ('CJ HAB. AGUA LIMPA', 'CONJUNTO HABITACIONAL AGUA LIMPA'),
        ('COND.GOIABEIRAS', 'CONDOMINIO GOIABEIRAS'),
        ('NOSSA SRA.APARECIDA', 'NOSSA SENHORA APARECIDA'),
        ('COHAB01', 'COHAB 1'),
        ('JARDIM CAMPESTRE III', 'JARDIM CAMPESTRE 3'),
        ('CAPAO GROSSO II-D', 'CAPAO GROSSO 2 D'),
        ('GAGE /VILA VITORIA', 'GAGE VILA VITORIA'),
        ("RESIDENCIAL D'NAPOLI", 'RESIDENCIAL DNAPOLI'),
        ('CHA!CARAS REUNIDAS B', 'CHACARAS REUNIDAS B'),
        ('JARDIM DAS ACACIAS', 'JARDIM DAS ACACIAS'),
        ('37200-001', '37200-001'),
    ],
)
def test_standardize_neighborhood(name, expected):
    assert standardize_neighborhood(name) == expected


def test_standardize_neighborhood_is_idempotent():
    name = standardize_neighborhood('CONJ. HAB. JULIO SID')
    assert standardize_neighborhood(name) == name

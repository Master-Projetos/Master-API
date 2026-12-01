import logging
import threading
import time
from datetime import date

from fastapi import HTTPException
lazy import pandas as pd

lazy from app.core.constants import VIABILIDADE_SHEET_URL

logger = logging.getLogger(__name__)

CITY = 'CIDADE'
NEIGHBORHOOD = 'BAIRRO CONEXÃO'
CONTRACT = 'ID CONTRATO'
PACKAGE = 'PACOTE'
VALUE = 'VALOR PACOTE REAL (COM DESCONTOS)'
INSTALLED = 'DATA DA INSTALAÇÃO'

REQUIRED_COLUMNS = {CITY, NEIGHBORHOOD, CONTRACT, PACKAGE, VALUE, INSTALLED}

EXCLUDED_CITIES = {'TESTE'}

# District -> city it is reported in
CITY_DISTRICTS = {'SANTO ANTONIO DOS CAMPOS': 'DIVINOPOLIS'}

CACHE_TTL_SECONDS = 600

_cache_lock = threading.Lock()
_cache: dict = {'data': None, 'at': 0.0}


def _normalize(column):
    return (
        column.str
        .normalize('NFKD')
        .str.encode('ascii', errors='ignore')
        .str.decode('ascii')
        .str.replace(r'[\x00-\x1f]', '', regex=True)
        .str.replace(r'\s+', ' ', regex=True)
        .str.strip()
        .str.upper()
    )


def _normalize_value(value):
    return _normalize(pd.Series([value]))[0]


def _load_sheet_clean():
    # The sheet has ~250k rows and 26 columns (including client personal
    # data); loading only the used ones keeps the frame small.
    df = pd.read_csv(
        VIABILIDADE_SHEET_URL,
        usecols=lambda column: column in REQUIRED_COLUMNS,
        dtype=str,
    )

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=502,
            detail=f'Missing columns in sheet: {", ".join(sorted(missing))}',
        )

    neighborhood_df = pd.read_csv('data/neighborhood.csv')

    df[CITY] = _normalize(df[CITY])
    df = df[~df[CITY].isin(EXCLUDED_CITIES)]
    df[NEIGHBORHOOD] = _normalize(df[NEIGHBORHOOD])

    df = df.merge(neighborhood_df, on=[CITY, NEIGHBORHOOD], how='left')
    df[NEIGHBORHOOD] = df['BAIRRO PADRAO'].fillna(df[NEIGHBORHOOD])
    df = df.drop(columns='BAIRRO PADRAO')

    # A district's own "CENTRO" is renamed after the district so it does not
    # merge with the city's centro.
    city = df[CITY].map(CITY_DISTRICTS)
    district = city.notna()
    df.loc[district & df[NEIGHBORHOOD].eq('CENTRO'), NEIGHBORHOOD] = df[CITY]
    df.loc[district, CITY] = city

    return df


def _unique_contracts(df):
    # Each row is a package of a contract, so the wireless flag and the value
    # are aggregated per contract before dropping the duplicated rows.
    contract = df[CONTRACT]
    wireless = (
        df[PACKAGE]
        .str.contains(r'WIRELESS|\bWIR\b', case=False, na=False)
        .groupby(contract)
        .transform('any')
    )
    value = pd.to_numeric(
        df[VALUE]
        .str.replace('.', '', regex=False)
        .str.replace(',', '.', regex=False),
        errors='coerce',
    ).fillna(0)

    contracts = pd.DataFrame({
        'city': df[CITY],
        'neighborhood': df[NEIGHBORHOOD].fillna('NAO INFORMADO'),
        'wireless': wireless,
        'value': value.groupby(contract).transform('sum'),
        'installed': pd.to_datetime(
            df[INSTALLED], format='%d/%m/%Y', errors='coerce'
        ),
    })[~contract.duplicated()]

    return contracts.astype({
        'city': 'category',
        'neighborhood': 'category',
    }).reset_index(drop=True)


def _revenue(contracts):
    clients = len(contracts)
    revenue = float(contracts['value'].sum())
    return {
        'clients': clients,
        'revenue': round(revenue, 2),
        'average_ticket': round(revenue / clients, 2) if clients else 0.0,
    }


def _count(contracts):
    wireless = int(contracts['wireless'].sum())
    return {
        **_revenue(contracts),
        'wireless': wireless,
        'non_wireless': len(contracts) - wireless,
    }


def _by_city(contracts, summarize):
    return {
        city: {
            'city': city,
            **summarize(group),
            'neighborhoods': {
                neighborhood: summarize(items)
                for neighborhood, items in group.groupby(
                    'neighborhood', observed=True
                )
            },
        }
        for city, group in contracts.groupby('city', observed=True)
    }


def _build_data():
    df = _load_sheet_clean()
    contracts = _unique_contracts(df)
    del df

    wireless = int(contracts['wireless'].sum())
    return {
        'contracts': contracts,
        'cities': _by_city(contracts, _count),
        'wireless_cities': _by_city(
            contracts[contracts['wireless']], _revenue
        ),
        'technologies': [
            {'technology': 'WIRELESS', 'total': wireless},
            {'technology': 'OUTROS', 'total': len(contracts) - wireless},
        ],
    }


def _get_data():
    # The lock makes concurrent requests wait for a single sheet load
    # instead of each loading a copy.
    with _cache_lock:
        if (
            _cache['data'] is not None
            and time.monotonic() - _cache['at'] < CACHE_TTL_SECONDS
        ):
            return _cache['data']

        try:
            _cache['data'] = _build_data()
            _cache['at'] = time.monotonic()
        except Exception:
            if _cache['data'] is None:
                raise
            logger.exception(
                'failed to refresh the viabilidade sheet, using cached copy'
            )
        return _cache['data']


def _find_city(clients, city):
    city = _normalize_value(city)

    if city not in clients:
        raise HTTPException(status_code=404, detail='City not found')

    return clients[city]


def get_clients_by_city():
    return list(_get_data()['cities'].values())


def get_clients_by_city_name(city: str):
    return _find_city(_get_data()['cities'], city)


def get_wireless_clients_by_city():
    return list(_get_data()['wireless_cities'].values())


def get_wireless_clients_by_city_name(city: str):
    return _find_city(_get_data()['wireless_cities'], city)


def get_technologies():
    return _get_data()['technologies']


def get_area_clients(city: str, neighborhood: str, installed_from: date):
    data = _get_data()
    city = _find_city(data['cities'], city)['city']
    names = pd.Series(list(data['cities'][city]['neighborhoods']))
    match = names[_normalize(names) == _normalize_value(neighborhood)]

    if match.empty:
        raise HTTPException(status_code=404, detail='Neighborhood not found')

    neighborhood = match.iloc[0]

    contracts = data['contracts']
    area = contracts[
        (contracts['city'] == city)
        & (contracts['neighborhood'] == neighborhood)
        & (contracts['installed'] >= pd.Timestamp(installed_from))
    ]

    return {
        'city': city,
        'neighborhood': neighborhood,
        'installed_from': installed_from,
        **_count(area),
    }

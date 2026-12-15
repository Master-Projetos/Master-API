lazy import logging
lazy import re
lazy import threading
lazy import time
lazy from datetime import date

lazy from fastapi import HTTPException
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

NEIGHBORHOOD_ABBREVIATIONS = {
    'JD': 'JARDIM',
    'JDM': 'JARDIM',
    'JARD': 'JARDIM',
    'JAR': 'JARDIM',
    'VL': 'VILA',
    'PQ': 'PARQUE',
    'PQE': 'PARQUE',
    'PRQ': 'PARQUE',
    'RES': 'RESIDENCIAL',
    'RESID': 'RESIDENCIAL',
    'RESIDENC': 'RESIDENCIAL',
    'CJ': 'CONJUNTO',
    'CONJ': 'CONJUNTO',
    'CJT': 'CONJUNTO',
    'HAB': 'HABITACIONAL',
    'HABIT': 'HABITACIONAL',
    'COND': 'CONDOMINIO',
    'CONDOM': 'CONDOMINIO',
    'LOT': 'LOTEAMENTO',
    'LOTEAM': 'LOTEAMENTO',
    'STA': 'SANTA',
    'STO': 'SANTO',
    'NS': 'NOSSA SENHORA',
    'NSA': 'NOSSA',
    'SRA': 'SENHORA',
    'DR': 'DOUTOR',
    'PROF': 'PROFESSOR',
    'PRES': 'PRESIDENTE',
    'GOV': 'GOVERNADOR',
    'CEL': 'CORONEL',
    'CAP': 'CAPITAO',
    'DIST': 'DISTRITO',
    'IND': 'INDUSTRIAL',
    'CH': 'CHACARA',
    'CHAC': 'CHACARA',
}

ROMAN_NUMERALS = {
    'I': '1',
    'II': '2',
    'III': '3',
    'IV': '4',
    'VI': '6',
    'VII': '7',
    'VIII': '8',
    'IX': '9',
    'X': '10',
}

CACHE_TTL_SECONDS = 600

_cache_lock = threading.Lock()
_cache: dict = {'data': None, 'at': 0.0}


def normalize(column):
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
    return normalize(pd.Series([value]))[0]


def standardize_neighborhood(name):
    # Names without letters (e.g. a CEP typed in the field) are kept as is.
    if not re.search(r'[A-Z]', name):
        return name

    name = re.sub(r"[!'`\"]", '', name)
    name = re.sub(r'([A-Z])(\d)', r'\1 \2', name)

    words = []
    for raw in re.sub(r'[^A-Z0-9]+', ' ', name).split():
        word = NEIGHBORHOOD_ABBREVIATIONS.get(raw, raw)
        word = ROMAN_NUMERALS.get(word, word)
        words.append(str(int(word)) if word.isdigit() else word)
    return ' '.join(words)


def _standardize_neighborhoods(column):
    return column.map({
        name: standardize_neighborhood(name)
        for name in column.dropna().unique()
    })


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

    df[CITY] = normalize(df[CITY])
    df = df[~df[CITY].isin(EXCLUDED_CITIES)]
    df[NEIGHBORHOOD] = _standardize_neighborhoods(normalize(df[NEIGHBORHOOD]))

    # The CSV only holds what the rules cannot decide (typos, names cut at
    # 20 chars, the right spelling), keyed by the standardized name.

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
    match = names[
        names == standardize_neighborhood(_normalize_value(neighborhood))
    ]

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

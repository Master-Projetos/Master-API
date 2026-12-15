lazy from datetime import date
lazy from typing import List

lazy from fastapi import APIRouter, Security

lazy from app.modules.clients.schemas import (
    AreaClients,
    CityClients,
    TechnologyCount,
    WirelessCityClients,
)
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope
lazy from app.modules.clients.services import (
    get_area_clients,
    get_clients_by_city,
    get_clients_by_city_name,
    get_technologies,
    get_wireless_clients_by_city,
    get_wireless_clients_by_city_name,
)

clients_router = APIRouter(
    dependencies=[Security(require_scope(Scope.VIABILIDADE_READ))]
)


@clients_router.get('/cities', response_model=List[CityClients])
def read_clients_by_city():
    return get_clients_by_city()


@clients_router.get('/cities/{city}', response_model=CityClients)
def read_clients_by_city_name(city: str):
    return get_clients_by_city_name(city)


@clients_router.get(
    '/wireless/cities', response_model=List[WirelessCityClients]
)
def read_wireless_clients_by_city():
    return get_wireless_clients_by_city()


@clients_router.get(
    '/wireless/cities/{city}', response_model=WirelessCityClients
)
def read_wireless_clients_by_city_name(city: str):
    return get_wireless_clients_by_city_name(city)


@clients_router.get('/technologies', response_model=List[TechnologyCount])
def read_technologies():
    return get_technologies()


@clients_router.get(
    '/cities/{city}/neighborhoods/{neighborhood}', response_model=AreaClients
)
def read_area_clients(city: str, neighborhood: str, installed_from: date):
    return get_area_clients(city, neighborhood, installed_from)

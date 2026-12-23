"""What is known about large chains from public sources, checked by hand.

A missing value means nobody confirmed it, not that the chain lacks it. Assortment figures come
from different years and are counted differently, so they must not be compared directly.
"""

from dataclasses import dataclass
from enum import StrEnum

from geo_advisor.domain.models import Category

CHECKED_ON = "2026-12-23"


class PriceSegment(StrEnum):
    BELOW_AVERAGE = "below_average"
    PREMIUM = "premium"


@dataclass(frozen=True, slots=True)
class ChainInfo:
    sources: tuple[str, ...]
    delivery: str | None = None
    assortment: str | None = None
    price_segment: PriceSegment | None = None
    price_evidence: str | None = None


CHAINS: dict[tuple[Category, str], ChainInfo] = {
    (Category.PHARMACY, "аптека со склада"): ChainInfo(
        delivery="самовывоз, курьер не везде",
        assortment="лекарств 6 347",
        sources=("https://aptekasosklada.kz/",),
    ),
    (Category.PHARMACY, "рауза"): ChainInfo(
        delivery="есть",
        price_segment=PriceSegment.BELOW_AVERAGE,
        price_evidence="2 товара из 2 дешевле среднего по городу, декабрь 2026",
        sources=(
            "https://rauza-ade.kz/",
            "https://i-teka.kz/almaty/medicaments/nurofen-ekspress-kapsuly-200-mg-10",
            "https://i-teka.kz/almaty/medicaments/paracetamol-tabletki-500-mg-10",
        ),
    ),
    (Category.PHARMACY, "садыхан"): ChainInfo(
        delivery="через Aurma",
        sources=("https://sadykhan.kz/",),
    ),
    (Category.PHARMACY, "биосфера"): ChainInfo(
        delivery="есть",
        assortment="более 16 000 товаров",
        sources=("https://biosfera.kz/",),
    ),
    (Category.SUPERMARKET, "magnum"): ChainInfo(
        delivery="есть",
        assortment="35–40 тыс. товаров на всю сеть, 2021",
        sources=("https://www.retail.ru/articles/ts-magnum-my-rastem-operezhaya-rynok/",),
    ),
    (Category.SUPERMARKET, "small"): ChainInfo(
        delivery="Wolt",
        assortment="около 35 тыс. товаров на всю сеть, 2023",
        sources=(
            "https://www.retail.ru/rbc/tradingnetworks/small-skif/",
            "https://wolt.com/ru/kaz/almaty/venue/smallala50",
        ),
    ),
    (Category.SUPERMARKET, "cu"): ChainInfo(
        assortment="более 2 000 товаров, 2024",
        sources=(
            "https://dairynews.today/kz/news/"
            "torgovaya-set-cu-na-rynke-kazakhstana-novyy-standart-magazinov-u-doma-.html",
        ),
    ),
    (Category.SUPERMARKET, "toimart"): ChainInfo(
        delivery="Glovo",
        sources=("https://glovoapp.com/fr/kz/almaty/stores/toimart-ala",),
    ),
    (Category.SUPERMARKET, "galmart"): ChainInfo(
        delivery="есть",
        price_segment=PriceSegment.PREMIUM,
        price_evidence="так сеть описывает пресса, цены не сравнивались",
        sources=(
            "https://galmart.kz/",
            "https://digitalbusiness.kz/2026-09-10/komu-prinadlezhat-krupneyshie-supermarketi-"
            "kazahstana-magnum-spar-galmart-i-drugie-polniy-razbor/",
        ),
    ),
    (Category.CAFE, "degirmen"): ChainInfo(
        delivery="есть",
        assortment="более 500 позиций",
        sources=("https://degirmen.kz/",),
    ),
    (Category.COFFEE, "starbucks"): ChainInfo(
        delivery="Wolt, Яндекс",
        assortment="около 118 позиций",
        sources=(
            "https://starbucks.com.kz/",
            "https://yandex.com/maps/org/starbucks/190020224122/menu/",
        ),
    ),
    (Category.COFFEE, "drinkit"): ChainInfo(
        delivery="заказ в приложении, самовывоз",
        sources=("https://drinkit.io/",),
    ),
    (Category.CAFE, "nedelka"): ChainInfo(
        assortment="114 позиций",
        sources=("https://yandex.com/maps/org/154469169451/menu/",),
    ),
}
"""Keyed like business_key() in competitors.py; both grocery formats use SUPERMARKET."""

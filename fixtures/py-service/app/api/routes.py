from fastapi import APIRouter

from ..infrastructure import repository

router = APIRouter()


@router.get("/discount")
def discount(kind, amount, member, country, season):
    if kind == "a":
        rate = 1
    elif kind == "b":
        rate = 2
    elif kind == "c":
        rate = 3
    elif kind == "d" and member:
        rate = 1
    else:
        rate = 0
    if amount > 1000 or country == "BR":
        rate += 1
    if season:
        rate += 1
    for item in repository.Repository().items:
        if item:
            rate += 1
    return rate

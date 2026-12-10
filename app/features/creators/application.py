from uuid import UUID

from app.db.connection import connect
from app.features.creators import infrastructure as store
from app.features.creators.domain import PAGE_SIZE, Profile, Search


def get_profile(user_id):
    with connect() as connection:
        return store.load_profile(connection, user_id)


def update_profile(user_id, profile: Profile) -> None:
    with connect() as connection:
        store.save_profile(connection, user_id, profile)


def find_creators(filters: Search, after: str = ""):
    cursor = None
    if after:
        try:
            rank, km, user_id = after.split(":")
            cursor = (int(rank), int(km), UUID(user_id))
            if not (-10_000_000 <= cursor[0] <= 0 and 0 <= cursor[1] <= 50):
                raise ValueError
        except ValueError as error:
            raise ValueError("This results page link is invalid. Start a new search.") from error
    with connect() as connection:
        matches = store.nearby(connection, filters, cursor)
        page = matches[:PAGE_SIZE]
        work = store.work_samples(connection, [match["user_id"] for match in page])
        for match in page:
            match["portfolio"] = work.get(match["user_id"], [])
    next_cursor = None
    if len(matches) > PAGE_SIZE:
        last = page[-1]
        next_cursor = f"{last['rank']}:{last['km']}:{last['user_id']}"
    return page, next_cursor


def saved_creators(business_id):
    with connect() as connection:
        return store.saved_creators(connection, business_id)


def set_saved(business_id, creator_id, save):
    with connect() as connection:
        if save:
            store.save_creator(connection, business_id, creator_id)
        else:
            store.remove_saved_creator(connection, business_id, creator_id)


def public_profile(user_id):
    with connect() as connection:
        profile = store.load_profile(connection, user_id)
        if not profile or not profile["published"]:
            return None
        details = store.demo_details(connection, user_id) if profile["is_demo"] else None
        return {**profile, "user_id": user_id, "demo_details": details}

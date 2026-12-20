import os
from collections import OrderedDict
from threading import Lock
from time import monotonic

from app.features.creators.domain import PAGE_SIZE, Profile, Search
from app.localities import LOCALITIES


def work_samples(connection, ids: list) -> dict:
    if not ids:
        return {}
    work = {}
    rows = connection.execute(
        """
        SELECT creator_id, work_url FROM portfolio_items
        WHERE creator_id = ANY(%s) ORDER BY creator_id, position
        """,
        (ids,),
    )
    for row in rows:
        work.setdefault(row["creator_id"], []).append(row["work_url"])
    return work


def load_profile(connection, user_id):
    profile = connection.execute(
        """
        SELECT p.display_name, p.locality, p.avatar_url, p.is_demo, p.travel_km, p.niches, p.languages, p.published,
               p.video_rate_paise / 100 AS video_rate, p.post_rate_paise / 100 AS post_rate,
               p.available_from, p.available_until, coalesce(ig.profile_url, d.instagram) AS instagram,
               d.tiktok, coalesce(yt.profile_url, d.youtube) AS youtube
        FROM creator_profiles p LEFT JOIN account_details d ON d.user_id = p.user_id
        LEFT JOIN social_connections ig ON ig.user_id = p.user_id AND ig.provider = 'instagram'
        LEFT JOIN social_connections yt ON yt.user_id = p.user_id AND yt.provider = 'youtube'
        WHERE p.user_id = %s
        """,
        (user_id,),
    ).fetchone()
    if profile:
        profile["portfolio"] = work_samples(connection, [user_id]).get(user_id, [])
    return profile


def save_profile(connection, user_id, profile: Profile) -> None:
    longitude, latitude = LOCALITIES[profile.locality]
    connection.execute(
        """
        INSERT INTO creator_profiles (
            user_id, display_name, locality, avatar_url, service_center, travel_km,
            niches, languages, video_rate_paise, post_rate_paise, available_from, available_until, published
        )
        VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s,
                %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id) DO UPDATE SET
            display_name = excluded.display_name, locality = excluded.locality, avatar_url = coalesce(excluded.avatar_url, CASE WHEN creator_profiles.is_demo OR creator_profiles.avatar_url LIKE '/creator/avatar/%%'
                                      THEN creator_profiles.avatar_url END),
            service_center = excluded.service_center, travel_km = excluded.travel_km,
            niches = excluded.niches, languages = excluded.languages,
            video_rate_paise = excluded.video_rate_paise, post_rate_paise = excluded.post_rate_paise,
            available_from = excluded.available_from, available_until = excluded.available_until,
            published = excluded.published
        """,
        (
            user_id, profile.display_name, profile.locality, profile.avatar_url, longitude, latitude, profile.travel_km,
            profile.niches, profile.languages, profile.video_rate * 100,
            profile.post_rate * 100 if profile.post_rate else None,
            profile.available_from, profile.available_until, profile.published,
        ),
    )
    connection.execute("DELETE FROM portfolio_items WHERE creator_id = %s AND work_url NOT LIKE '/static/demo/%%'", (user_id,))
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO portfolio_items (creator_id, position, work_url) VALUES (%s, %s, %s) ON CONFLICT (creator_id, position) DO UPDATE SET work_url = excluded.work_url",
            [(user_id, index, url) for index, url in enumerate(profile.portfolio, start=1)],
        )


_first_pages = OrderedDict()
_search_cache_lock = Lock()


def nearby(connection, filters: Search, cursor, creator_id=None):
    ttl = min(30, int(os.getenv("PUBLIC_SEARCH_CACHE_SECONDS", "0")))
    if ttl <= 0 or cursor or creator_id:
        return _nearby(connection, filters, cursor, creator_id)
    key = (connection.info.dbname, connection.info.host, connection.info.port, filters.model_dump_json())
    now = monotonic()
    with _search_cache_lock:
        cached = _first_pages.get(key)
        if cached and cached[0] > now:
            _first_pages.move_to_end(key)
            return [row.copy() for row in cached[1]]
    matches = _nearby(connection, filters, cursor)
    with _search_cache_lock:
        _first_pages[key] = (now + ttl, matches)
        _first_pages.move_to_end(key)
        if len(_first_pages) > 256:
            _first_pages.popitem(last=False)
    return [row.copy() for row in matches]


def _nearby(connection, filters: Search, cursor, creator_id=None):
    longitude, latitude = LOCALITIES[filters.locality]
    # The ordering key uses the distance shown in the UI so the cursor cannot expose finer location data.
    return connection.execute(
        """
        WITH query AS (
            SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography AS origin,
                   websearch_to_tsquery('simple', %(text)s) AS terms
        ), matches AS (
            SELECT p.user_id, p.display_name, p.locality, p.avatar_url, p.is_demo, p.niches, p.languages,
                   p.video_rate_paise / 100 AS video_rate, p.post_rate_paise / 100 AS post_rate,
                   p.available_from, p.available_until, d.followers AS demo_followers, d.audience_city AS demo_audience_city,
                   round(ST_Distance(p.service_center, q.origin) / 1000)::int AS km,
                   -(ts_rank(p.search_document, q.terms) * 10000)::int AS rank
            FROM creator_profiles p LEFT JOIN demo_creator_details d ON d.creator_id = p.user_id AND p.is_demo
            CROSS JOIN query q
            WHERE p.published
              AND (%(creator_id)s::uuid IS NULL OR p.user_id = %(creator_id)s)
              AND ST_DWithin(p.service_center, q.origin, %(radius)s * 1000)
              AND ST_DWithin(p.service_center, q.origin, p.travel_km * 1000)
              AND (%(text)s = '' OR p.search_document @@ q.terms)
              AND (%(shoot_date)s::date IS NULL OR %(shoot_date)s BETWEEN p.available_from AND p.available_until)
              AND p.available_until >= CURRENT_DATE
              AND (%(format)s <> 'post' OR p.post_rate_paise IS NOT NULL)
              AND (%(budget)s::int IS NULL OR
                   CASE WHEN %(format)s = 'post' THEN p.post_rate_paise ELSE p.video_rate_paise END <= %(budget)s)
        )
        SELECT * FROM matches
        WHERE (%(after_id)s::uuid IS NULL OR (rank, km, user_id) > (%(after_rank)s, %(after_km)s, %(after_id)s))
        ORDER BY rank, km, user_id
        LIMIT %(limit)s
        """,
        {
            "lon": longitude, "lat": latitude, "text": filters.q.strip(), "radius": filters.radius,
            "shoot_date": filters.shoot_date, "format": filters.format,
            "budget": filters.budget * 100 if filters.budget else None, "creator_id": creator_id,
            "after_id": cursor[2] if cursor else None, "after_rank": cursor[0] if cursor else None,
            "after_km": cursor[1] if cursor else None, "limit": PAGE_SIZE + 1,
        },
    ).fetchall()


def saved_creators(connection, business_id):
    return connection.execute(
        """
        SELECT p.user_id, p.display_name, p.locality, p.avatar_url, p.is_demo, p.niches, p.languages,
            p.video_rate_paise / 100 AS video_rate, p.post_rate_paise / 100 AS post_rate
        FROM saved_creators s JOIN creator_profiles p ON p.user_id = s.creator_id
        WHERE s.business_id = %s AND p.published ORDER BY s.created_at DESC LIMIT 100
        """,
        (business_id,),
    ).fetchall()


def save_creator(connection, business_id, creator_id):
    connection.execute(
        """
        INSERT INTO saved_creators (business_id, creator_id)
        SELECT %s, user_id FROM creator_profiles WHERE user_id = %s AND published ON CONFLICT DO NOTHING
        """,
        (business_id, creator_id),
    )


def remove_saved_creator(connection, business_id, creator_id):
    connection.execute("DELETE FROM saved_creators WHERE business_id = %s AND creator_id = %s", (business_id, creator_id))


def demo_details(connection, user_id):
    return connection.execute(
        "SELECT * FROM demo_creator_details WHERE creator_id = %s", (user_id,)
    ).fetchone()

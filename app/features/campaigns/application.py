from app.db.connection import connect
from app.features.campaigns import infrastructure as store
from app.features.campaigns.domain import CampaignDraft, CampaignError, InviteTerms
from app.features.creators.domain import Search
from app.features.creators.infrastructure import nearby, work_samples
from app.features.notifications.infrastructure import add_notification


def create_draft(business_id, draft: CampaignDraft):
    with connect() as connection:
        return store.save_draft(connection, business_id, draft)


def list_campaigns(business_id):
    with connect() as connection:
        return store.list_campaigns(connection, business_id)


def _matches(connection, campaign, creator_id=None, posting="either", budget=None):
    matches = nearby(
        connection,
        Search(
            locality=campaign["locality"], shoot_date=campaign["shoot_date"],
            budget=budget or campaign["budget"], format=posting,
        ),
        cursor=None, creator_id=creator_id,
    )
    samples = work_samples(connection, [match["user_id"] for match in matches])
    for match in matches:
        match["portfolio"] = samples.get(match["user_id"], [])
    return matches


def campaign_details(campaign_id, business_id):
    with connect() as connection:
        campaign = store.load_campaign(connection, campaign_id, business_id)
        if campaign:
            invites = store.campaign_invites(connection, campaign_id)
            return campaign, _matches(connection, campaign), invites
    return None


def review_invite(campaign_id, creator_id, business_id):
    with connect() as connection:
        campaign = store.load_campaign(connection, campaign_id, business_id)
        if campaign:
            match = _matches(connection, campaign, creator_id=creator_id)
            if match:
                return campaign, match[0]
    return None


def invite(campaign_id, creator_id, business_id, terms: InviteTerms):
    with connect() as connection:
        campaign = store.load_campaign(connection, campaign_id, business_id, lock=True)
        if campaign is None:
            return None
        connection.execute("SELECT user_id FROM creator_profiles WHERE user_id = %s FOR SHARE", (creator_id,))
        if terms.payout > campaign["budget"]:
            raise CampaignError("Payout must fit your campaign budget.")
        if not _matches(connection, campaign, creator_id, terms.posting, terms.payout):
            raise CampaignError("This creator is unavailable for these terms. Check the date, format and rates.")
        result = store.create_invite(connection, campaign, creator_id, terms)
        if result is None:
            raise CampaignError("This creator already has an invite for this campaign.")
        add_notification(connection, creator_id, "You have a new campaign offer.", f"/offers/{result['id']}")
        return result["id"]


def offers(creator_id):
    with connect() as connection:
        return store.creator_offers(connection, creator_id)


def offer(offer_id, creator_id):
    with connect() as connection:
        return store.load_offer(connection, offer_id, creator_id)


def respond(offer_id, creator_id, status):
    if status not in ("interested", "declined"):
        raise CampaignError("Choose Interested or Decline.")
    with connect() as connection:
        result = store.respond(connection, offer_id, creator_id, status)
        if result is None:
            return False
        message = "A creator is interested." if status == "interested" else "A creator declined your invite."
        add_notification(connection, result["business_id"], message, f"/campaigns/{result['campaign_id']}")
        return True


def business_details(business_id):
    with connect() as connection:
        return store.load_business(connection, business_id)

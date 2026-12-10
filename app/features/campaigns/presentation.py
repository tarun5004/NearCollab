from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from pydantic import ValidationError

from app.features.bookings.application import rebook_defaults
from app.features.campaigns import application as campaigns
from app.features.campaigns.domain import GOALS, PAYMENT_CONDITION, CampaignDraft, CampaignError, InviteTerms
from app.features.identity.presentation import redirect, viewer
from app.localities import LOCALITIES
from app.web.security import CSRF_COOKIE, csrf_token, require_csrf, set_cookie
from app.web.views import templates

router = APIRouter()
CSRF = [Depends(require_csrf)]


def role_dependency(role):
    def user_with_role(request: Request):
        user = viewer(request)
        if user and user["role"] != role:
            raise HTTPException(403, "This action is unavailable for your account role.")
        return user
    return user_with_role


business_role = role_dependency("business")
creator_role = role_dependency("creator")


def page(request, screen, status=200, **context):
    token = csrf_token(request)
    response = templates.TemplateResponse(
        request, "campaigns.html",
        {"screen": screen, "csrf": token, "payment_condition": PAYMENT_CONDITION, **context},
        status_code=status, headers={"Cache-Control": "no-store"},
    )
    set_cookie(response, CSRF_COOKIE, token, 3600)
    return response


def new_campaign_page(request, draft=None, error="", status=200):
    return page(
        request, "new", status, goals=GOALS, localities=LOCALITIES,
        draft=draft or {}, error=error,
    )


def error_message(error):
    if isinstance(error, ValidationError):
        return error.errors(include_url=False, include_context=False, include_input=False)[0]["msg"].removeprefix("Value error, ")
    return str(error)


@router.get("/campaigns")
def campaign_list(request: Request, user=Depends(business_role)):
    if not user:
        return redirect("/sign-in")
    return page(request, "campaigns", campaigns=campaigns.list_campaigns(user["id"]))


@router.get("/campaigns/new")
def new_campaign(request: Request, rebook: UUID | None = None, user=Depends(business_role)):
    if not user:
        return redirect("/sign-in")
    draft = rebook_defaults(rebook, user["id"]) if rebook else None
    if rebook and draft is None:
        raise HTTPException(404, "Completed booking not found.")
    return new_campaign_page(request, draft)


@router.post("/campaigns/new", dependencies=CSRF)
def create_campaign(
    request: Request, business_name: Annotated[str, Form()], goal: Annotated[str, Form()],
    locality: Annotated[str, Form()], shoot_date: Annotated[date, Form()], budget: Annotated[int, Form()],
    user=Depends(business_role),
):
    if not user:
        return redirect("/sign-in")
    draft = dict(business_name=business_name, goal=goal, locality=locality, shoot_date=shoot_date, budget=budget)
    try:
        validated = CampaignDraft.model_validate(draft)
    except ValidationError as error:
        return new_campaign_page(request, draft, error_message(error), 400)
    campaign_id = campaigns.create_draft(user["id"], validated)
    return redirect(f"/campaigns/{campaign_id}")


@router.get("/campaigns/{campaign_id}")
def campaign_match(request: Request, campaign_id: UUID, user=Depends(business_role)):
    if not user:
        return redirect("/sign-in")
    result = campaigns.campaign_details(campaign_id, user["id"])
    if result is None:
        raise HTTPException(404, "Campaign not found.")
    campaign, matches, invites = result
    return page(request, "matches", campaign=campaign, matches=matches, invites=invites)


def review_page(request, campaign_id, creator_id, user, terms=None, error="", status=200):
    result = campaigns.review_invite(campaign_id, creator_id, user["id"])
    if result is None:
        raise HTTPException(404, "This creator is no longer an eligible match.")
    campaign, creator = result
    return page(
        request, "review", status, campaign=campaign, creator=creator,
        terms=terms or {}, error=error,
    )


@router.get("/campaigns/{campaign_id}/invite/{creator_id}")
def review_brief(request: Request, campaign_id: UUID, creator_id: UUID, user=Depends(business_role)):
    if not user:
        return redirect("/sign-in")
    return review_page(request, campaign_id, creator_id, user)


@router.post("/campaigns/{campaign_id}/invite/{creator_id}", dependencies=CSRF)
def send_invite(
    request: Request, campaign_id: UUID, creator_id: UUID,
    posting: Annotated[str, Form()], deliverables: Annotated[str, Form()], payout: Annotated[int, Form()],
    revisions: Annotated[int, Form()], usage_rights: Annotated[str, Form()], review_days: Annotated[int, Form()],
    user=Depends(business_role),
):
    if not user:
        return redirect("/sign-in")
    terms = dict(posting=posting, deliverables=deliverables, payout=payout, revisions=revisions, usage_rights=usage_rights, review_days=review_days)
    try:
        invite = campaigns.invite(campaign_id, creator_id, user["id"], InviteTerms.model_validate(terms))
    except (ValidationError, CampaignError) as error:
        return review_page(request, campaign_id, creator_id, user, terms, error_message(error), 400)
    if invite is None:
        raise HTTPException(404, "Campaign not found.")
    return redirect(f"/campaigns/{campaign_id}?invited=1")


@router.get("/offers")
def offer_list(request: Request, user=Depends(creator_role)):
    if not user:
        return redirect("/sign-in")
    return page(request, "offers", offers=campaigns.offers(user["id"]))


@router.get("/offers/{offer_id}")
def offer_details(request: Request, offer_id: UUID, user=Depends(creator_role)):
    if not user:
        return redirect("/sign-in")
    offer = campaigns.offer(offer_id, user["id"])
    if offer is None:
        raise HTTPException(404, "Offer not found.")
    return page(request, "offer", offer=offer)


@router.post("/offers/{offer_id}", dependencies=CSRF)
def respond_to_offer(
    request: Request, offer_id: UUID, status: Annotated[str, Form()], user=Depends(creator_role),
):
    if not user:
        return redirect("/sign-in")
    try:
        campaigns.respond(offer_id, user["id"], status)
    except CampaignError as error:
        raise HTTPException(422, str(error)) from error
    return redirect(f"/offers/{offer_id}")

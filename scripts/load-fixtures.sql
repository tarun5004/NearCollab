-- Run with a freshly migrated disposable database.
CREATE TABLE load_pairs AS
SELECT n, gen_random_uuid() AS owner, gen_random_uuid() AS creator,
       gen_random_uuid() AS campaign, gen_random_uuid() AS invite, gen_random_uuid() AS booking,
       gen_random_uuid()::text AS owner_token, gen_random_uuid()::text AS creator_token
FROM generate_series(1, 1000) n;

INSERT INTO users (id, email, role)
SELECT owner, 'load-owner-' || n || '@example.test', 'business' FROM load_pairs
UNION ALL SELECT creator, 'load-creator-' || n || '@example.test', 'creator' FROM load_pairs;
INSERT INTO user_sessions
SELECT encode(sha256(owner_token::bytea), 'hex'), owner, now() + interval '12 hours' FROM load_pairs
UNION ALL SELECT encode(sha256(creator_token::bytea), 'hex'), creator, now() + interval '12 hours' FROM load_pairs;
INSERT INTO business_profiles (user_id, business_name)
SELECT owner, 'Load shop ' || n FROM load_pairs;
INSERT INTO creator_profiles
(user_id, display_name, locality, service_center, travel_km, niches, languages,
 video_rate_paise, post_rate_paise, available_from, available_until, published)
SELECT creator, 'Load creator ' || n, 'Noida', ST_SetSRID(ST_MakePoint(77.38 + (n % 20) * .003, 28.55 + (n % 20) * .003), 4326),
       30, 'Product demo', 'Hindi, English', 200000 + n, 250000 + n, current_date, current_date + 180, true
FROM load_pairs;
INSERT INTO campaigns (id, business_id, goal, locality, shoot_date, budget_paise)
SELECT campaign, owner, 'Product demo', 'Noida', current_date + 10, 350000 FROM load_pairs;
INSERT INTO campaign_invites
(id, campaign_id, creator_id, posting, deliverables, payout_paise, revisions, usage_rights, review_days, status, expires_at)
SELECT invite, campaign, creator, 'post', 'One video', 300000, 1, 'Organic only', 3, 'interested', now() + interval '72 hours'
FROM load_pairs;
INSERT INTO bookings (id, campaign_id, invite_id, business_id, creator_id, status, slot_expires_at, confirmed_at)
SELECT booking, campaign, invite, owner, creator, 'confirmed', now() + interval '2 hours', now() FROM load_pairs;
INSERT INTO terms_snapshots
SELECT booking, 'Load project ' || n, 'Load shop ' || n, 'Load creator ' || n, 'Noida', current_date + 10,
       'Asia/Kolkata', 'post', 'One video', 300000, 0, 1, 'Organic only', 3, 'Sandbox test', 'Sandbox test', 'pilot-v1'
FROM load_pairs;
INSERT INTO payment_orders (booking_id, provider_order_id, amount_paise, status)
SELECT booking, 'load-pay-' || n, 300000, 'captured' FROM load_pairs;
INSERT INTO messages (booking_id, author_id, body)
SELECT booking, owner, 'Synthetic reference update ' || m FROM load_pairs CROSS JOIN generate_series(1, 3) m;
INSERT INTO notifications (recipient_id, message, href)
SELECT creator, 'Synthetic new booking', '/bookings/' || booking FROM load_pairs;
ANALYZE;

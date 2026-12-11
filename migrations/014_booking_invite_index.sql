CREATE INDEX bookings_confirmed_by_invite
ON bookings (invite_id, created_at DESC)
WHERE confirmed_at IS NOT NULL;

ALTER TABLE messages ADD COLUMN request_id uuid;
ALTER TABLE messages ADD CONSTRAINT messages_once_per_author UNIQUE (booking_id, author_id, request_id);

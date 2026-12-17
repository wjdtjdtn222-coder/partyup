CREATE TABLE IF NOT EXISTS game_accounts (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 game TEXT NOT NULL CHECK(game IN ('lol','pubg','valorant')),
 game_nickname TEXT NOT NULL,
 tagline TEXT,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id,game),
 CHECK((game='pubg' AND tagline IS NULL) OR (game!='pubg' AND tagline IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS party_messages (
 id INTEGER PRIMARY KEY,
 party_id INTEGER NOT NULL REFERENCES parties(id),
 user_id INTEGER REFERENCES users(id),
 message_type TEXT NOT NULL CHECK(message_type IN ('USER','SYSTEM')),
 content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 300),
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK((message_type='SYSTEM' AND user_id IS NULL) OR
       (message_type='USER' AND user_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS chat_history ON party_messages(party_id,id);
CREATE INDEX IF NOT EXISTS chat_sender ON party_messages(party_id,user_id,id);

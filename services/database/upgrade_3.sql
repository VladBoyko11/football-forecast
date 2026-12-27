ALTER TABLE lineups ADD COLUMN coach TEXT;
ALTER TABLE lineups ADD COLUMN shape TEXT;
ALTER TABLE match_players ADD COLUMN name TEXT;
CREATE TABLE team_texts(
 team_id TEXT NOT NULL REFERENCES teams,kind TEXT NOT NULL CHECK(kind IN ('profile','coach','morale')),
 updated TEXT NOT NULL,content TEXT NOT NULL,PRIMARY KEY(team_id,kind,updated)
);
CREATE TABLE coaches(team_id TEXT PRIMARY KEY REFERENCES teams,coach_id TEXT NOT NULL,name TEXT NOT NULL,joined TEXT NOT NULL,born TEXT NOT NULL);
CREATE TABLE standings(
 season INTEGER,team_id TEXT REFERENCES teams,part TEXT CHECK(part IN ('overall','home','away')),position INTEGER,played INTEGER,
 won INTEGER,drawn INTEGER,lost INTEGER,goals_for INTEGER,goals_against INTEGER,points INTEGER,PRIMARY KEY(season,team_id,part)
);
CREATE TABLE season_stats(season INTEGER,team_id TEXT REFERENCES teams,stats TEXT NOT NULL,PRIMARY KEY(season,team_id));
CREATE TABLE fantasy_players(
 code TEXT PRIMARY KEY,id INTEGER UNIQUE,team_code TEXT NOT NULL,web_name TEXT NOT NULL,first_name TEXT,second_name TEXT,element_type INTEGER,
 status TEXT,news TEXT,news_added TEXT,chance_of_playing_next_round INTEGER,form REAL,minutes INTEGER,goals_scored INTEGER,assists INTEGER,
 expected_goals REAL,expected_assists REAL,yellow_cards INTEGER,bps INTEGER
);
CREATE INDEX fantasy_team ON fantasy_players(team_code);
CREATE TABLE player_matches(player_id TEXT REFERENCES players,kickoff TEXT,minutes INTEGER,bps INTEGER,PRIMARY KEY(player_id,kickoff));
CREATE TABLE tactics(
 slug TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ('formation','style')),title TEXT NOT NULL,recognised_by TEXT NOT NULL,summary TEXT NOT NULL,
 strengths TEXT NOT NULL,weaknesses TEXT NOT NULL,matchups TEXT NOT NULL,advice TEXT NOT NULL
);
INSERT INTO team_texts SELECT team_id,kind,updated,content FROM context_history;
INSERT OR IGNORE INTO team_texts SELECT team_id,'coach',coalesce(json_extract(coach,'$.updated'),date('now')),coach FROM team_context;
INSERT OR IGNORE INTO team_texts SELECT team_id,'morale',coalesce(json_extract(morale,'$.updated'),date('now')),morale FROM team_context;
INSERT INTO team_texts SELECT team_id,'profile',coalesce(json_extract(morale,'$.updated'),date('now')),profile FROM team_context;
DROP TABLE context_history;
DROP TABLE team_context;
DELETE FROM sync_state;
PRAGMA user_version=3;
